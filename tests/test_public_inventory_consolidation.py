import json
import time
import unittest
from unittest.mock import patch

import httpx

from kx_manager.services.public_inventory import audit_public_inventory,plan_aliases,PublicInventoryError
from kx_manager.services.backup_receipt import require_verified_backup
from kx_manager.ui.agent_execution_client import _AgentHttpExecutionClient,_agent_response_from_ssh_result,_response_payload
from kx_agent.runtime.healthchecks import classify_http_route_response,HealthStatus

UNIVERSES=[{"key":"fakeplant","status":"active","visibility":"public"},
           {"key":"hidden","status":"active","visibility":"private"}]
WORLDS=[{"key":"fp-espace-discussion","universe_key":"fakeplant","status":"active","visibility":"public","current_release":{"id":12}},
        {"key":"other","universe_key":"fakeplant","status":"active","visibility":"public","current_release":{"id":13}},
        {"key":"secret","universe_key":"hidden","status":"active","visibility":"private","current_release":{"id":3}}]

def mock_fetch(url, *, redirect=False):
    if url=="https://konnaxion.com/api/control/universes/":
        body=UNIVERSES
    elif url=="https://konnaxion.com/api/control/worlds/":
        body=WORLDS
    elif "/api/control/universes/" in url:
        body=UNIVERSES[0]
    elif "/runtime/" in url:
        w=url.split("/")[-3]
        body={"architecture_lock":"KX-UNIVERSES-1","universe":{"key":"fakeplant"},"world":{"key":w},"release":{"id":12 if w=="fp-espace-discussion" else 13}}
    else:
        return "text/html",b"<html>shell</html>"
    return "application/json",json.dumps(body).encode()

def receipt():
    doc=dict(instance_id="konnaxion-prod",backup_class="pre_update",backup_id="konnaxion-prod_20261224_120000_pre_update",backup_status="verified")
    return {"ok":True,"data":{**doc,"verified":True,"verification":{**doc,"accepted":True,"status":"PASS","verified_at":"2026-12-24T12:01:00Z"}}}

class Inventory(unittest.TestCase):
    def test_public_worlds_and_incident(self):
        report=audit_public_inventory(fetch=mock_fetch)
        self.assertTrue(report["ok"],report)
        self.assertEqual(report["active_world_count"],2)
        self.assertEqual(len(report["checks"]),5)
        self.assertFalse(any("hidden" in r["url"] for r in report["checks"]))
        self.assertTrue(any(r["kind"]=="frontend-incident" for r in report["checks"]))

    def test_wrong_release(self):
        def fetch(url,**kw):
            if "/runtime/" in url:
                return "application/json",b'{"architecture_lock":"KX-UNIVERSES-1","universe":{"key":"fakeplant"},"world":{"key":"other"},"release":{"id":99}}'
            return mock_fetch(url,**kw)
        self.assertFalse(audit_public_inventory(fetch=fetch)["ok"])

    def test_missing_release_and_private(self):
        worlds=[{**WORLDS[0],"current_release":None}, WORLDS[2]]
        self.assertFalse(audit_public_inventory(fetch=mock_fetch,universes=UNIVERSES,worlds=worlds)["ok"])

    def test_pagination_refused(self):
        with self.assertRaises(PublicInventoryError):
            audit_public_inventory(fetch=mock_fetch,universes={"results":UNIVERSES,"next":"page 2"})

    def test_alias_plan_preserves_existing(self):
        result=plan_aliases(UNIVERSES,["existing.konnaxion.com"])
        self.assertEqual(result["missing_aliases"],["fakeplant.konnaxion.com"])
        self.assertEqual(result["preserved_aliases"],["existing.konnaxion.com"])

class BackupAndTransport(unittest.TestCase):
    def test_receipt_requires_native_verified_data(self):
        result=receipt()
        self.assertEqual(require_verified_backup(result,"konnaxion-prod","pre_update"), result["data"]["backup_id"])
        for wrong in ({"ok":True},{"ok":False}, {"ok":True,"data":{**result["data"],"verified":False}}):
            with self.assertRaises(RuntimeError):
                require_verified_backup(wrong,"konnaxion-prod","pre_update")
        result["data"]["verification"]["backup_id"]="other"
        with self.assertRaises(RuntimeError):
            require_verified_backup(result,"konnaxion-prod","pre_update")

    def test_lost_backup_response_not_replayed(self):
        seen=[]
        class Client(_AgentHttpExecutionClient):
            def _ssh_privileged(self,*a,**kw):
                seen.append(1)
                return {"ok":False,"returncode":255,"stderr":"connection reset"}
        result=Client("http://127.0.0.1:8765/v1",{"droplet_host":"test.invalid"})._post("/instances/backup",{"instance_id":"konnaxion-prod"})
        self.assertEqual(seen,[1])
        self.assertTrue(result["operation_state_uncertain"])
        self.assertFalse(result["ok"])

    def test_http_and_ssh_failure_cannot_be_overridden(self):
        self.assertFalse(_response_payload(httpx.Response(500,json={"ok":True}))["ok"])
        self.assertFalse(_agent_response_from_ssh_result({"ok":False,"stdout":'{"ok": true}',"returncode":22},method="POST",path="/instances/backup",agent_health_url="test")["ok"])

    def test_health_wrong_service(self):
        args=dict(route_path="/admin/",expected_service="django-api",url="https://konnaxion.com/admin/",status_code=404,
                  headers={"content-type":"text/html"},allow_application_client_error=True)
        got=classify_http_route_response(time.monotonic(),body_sample='<html class="koa-facet-workspace"><link href="/_next/static/css/a.css">',**args)
        self.assertEqual(got.status,HealthStatus.FAIL)
        got=classify_http_route_response(time.monotonic(),body_sample='<!-- FILE: backend/konnaxion/templates/404.html -->',**args)
        self.assertEqual(got.status,HealthStatus.PASS)

if __name__=="__main__":
    unittest.main()
