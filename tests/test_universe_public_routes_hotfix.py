"""Offline regression tests; no VPS, network or credentials."""
import os
import unittest
from unittest.mock import patch

import httpx

from kx_manager.services.universe_public_routes import (
    PRODUCTION_DOMAIN, PRODUCTION_INSTANCE, PRODUCTION_UNIVERSE_ALIASES,
    active_public_keys, probe_public_routes, require_public_routes,
)
from kx_manager.ui.agent_execution_client import _public_host_aliases_from_payload


CATALOG = [
    {"key": "fakeplant", "visibility": "public", "status": "active"},
    {"key": "konvergence-koali", "visibility": "public", "status": "active"},
    {"key": "internal", "visibility": "private", "status": "active"},
    {"key": "old", "visibility": "public", "status": "maintenance"},
]


class PublicRoutesTests(unittest.TestCase):
    def test_production_defaults_are_used_only_without_operator_aliases(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                _public_host_aliases_from_payload({"instance_id": PRODUCTION_INSTANCE}, PRODUCTION_DOMAIN),
                [*PRODUCTION_UNIVERSE_ALIASES, "www.konnaxion.com"],
            )
            self.assertEqual(
                _public_host_aliases_from_payload({"instance_id": "demo"}, PRODUCTION_DOMAIN),
                ["www.konnaxion.com"],
            )
            self.assertEqual(
                _public_host_aliases_from_payload({"instance_id": PRODUCTION_INSTANCE, "host_aliases": ["only.example.net"]}, PRODUCTION_DOMAIN),
                ["only.example.net", "fakeplant.konnaxion.com", "konvergence-koali.konnaxion.com", "www.konnaxion.com"],
            )

    def test_explicit_environment_retained_but_incident_hosts_added(self):
        with patch.dict(os.environ, {"KX_DROPLET_HOST_ALIASES": "old.example.net"}, clear=True):
            self.assertEqual(
                _public_host_aliases_from_payload({"instance_id": PRODUCTION_INSTANCE}, PRODUCTION_DOMAIN),
                ["old.example.net", "fakeplant.konnaxion.com", "konvergence-koali.konnaxion.com", "www.konnaxion.com"],
            )

    def test_active_public_only(self):
        self.assertEqual(active_public_keys(CATALOG), ["fakeplant", "konvergence-koali"])
        with self.assertRaises(RuntimeError):
            active_public_keys([{"key": "evil.example", "status": "active", "visibility": "public"}])
        with self.assertRaises(RuntimeError):
            active_public_keys([{"key": "fakeplant"}])

    @staticmethod
    def fake_http(request):
        key = request.url.host.split(".")[0]
        if request.url.path.startswith("/api/control"):
            return httpx.Response(200, json={"key": key, "visibility": "public"})
        if request.url.path.endswith("/runtime/"):
            parts = request.url.path.split("/")
            return httpx.Response(200, json={"universe": {"key": parts[3]}, "world": {"key": parts[5]}})
        return httpx.Response(200, headers={"Content-Type": "text/html"}, text="<html>ok</html>")

    def test_success_and_incident_paths(self):
        with httpx.Client(transport=httpx.MockTransport(self.fake_http)) as client:
            self.assertEqual(len(require_public_routes(PRODUCTION_DOMAIN, CATALOG, get=client.get)), 4)
            checks = probe_public_routes(PRODUCTION_DOMAIN, CATALOG, get=client.get, include_incident_worlds=True)
            self.assertEqual(len(checks), 8)
            self.assertTrue(all(row["ok"] for row in checks))

    def test_tls_failure_blocks_success(self):
        def broken(request):
            if request.url.host == "fakeplant.konnaxion.com":
                raise httpx.ConnectError("certificate failure")
            return self.fake_http(request)
        with httpx.Client(transport=httpx.MockTransport(broken)) as client:
            with self.assertRaisesRegex(RuntimeError, "fakeplant.konnaxion.com"):
                require_public_routes(PRODUCTION_DOMAIN, CATALOG, get=client.get)

    def test_wrong_identity_blocks_success(self):
        def wrong(request):
            return httpx.Response(200, json={"key": "wrong", "visibility": "public"})
        with httpx.Client(transport=httpx.MockTransport(wrong)) as client:
            with self.assertRaisesRegex(RuntimeError, "Unexpected Universe identity"):
                require_public_routes(PRODUCTION_DOMAIN, CATALOG, get=client.get)

    def test_redirect_outside_universe_never_followed(self):
        seen = []
        def redirect(request):
            seen.append(request.url.host)
            return httpx.Response(307, headers={"Location": "https://example.org/"})
        with httpx.Client(transport=httpx.MockTransport(redirect)) as client:
            with self.assertRaises(RuntimeError):
                require_public_routes(PRODUCTION_DOMAIN, CATALOG, get=client.get)
        self.assertNotIn("example.org", seen)

    def test_job_does_not_declare_complete_on_broken_public_route(self):
        from kx_manager.services import operation_jobs as jobs
        from kx_manager.ui import agent_execution_client as aec

        class FakeAgent:
            def __init__(self, **kw): pass
            def check_droplet_agent(self, **kw): return {"ok": True}
            def _post(self, path, payload):
                if path == "/instances/backup":
                    doc = dict(instance_id=PRODUCTION_INSTANCE, backup_class="pre_update",
                               backup_id="konnaxion-prod_20261224_120000_pre_update", backup_status="verified")
                    return {"ok": True, "data": {**doc, "verified":True,
                            "verification":{**doc,"accepted":True,"status":"PASS","verified_at":"2026-12-24T12:01:00Z"}}}
                return {"ok": True}

        phases = []
        def fail_route(request):
            if request.url.host == PRODUCTION_DOMAIN:
                return httpx.Response(200, json=CATALOG)
            if request.url.host == "fakeplant.konnaxion.com":
                raise httpx.ConnectError("TLS")
            return self.fake_http(request)
        def fetch(url, *, redirect=False):
            if url == "https://konnaxion.com/api/control/worlds/":
                return "application/json", b"[]"
            if "fakeplant.konnaxion.com" in url:
                raise OSError("TLS")
            if "/api/control/universes/" in url:
                return "application/json", b'{"key":"konvergence-koali","visibility":"public","status":"active"}'
            return "text/html",b"<html>ok</html>"
        from kx_manager.services import public_inventory
        original_audit = public_inventory.audit_public_inventory
        with httpx.Client(transport=httpx.MockTransport(fail_route)) as client, \
             patch.object(public_inventory, "audit_public_inventory", side_effect=lambda **kw:original_audit(fetch=fetch,**kw)), \
             patch.object(aec, "_AgentHttpExecutionClient", FakeAgent), \
             patch.object(jobs, "_publish_packaged_universes", return_value={"ok": True, "universe_count": 7}), \
             patch.object(jobs, "append_job_log"), \
             patch("httpx.get", client.get), patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "fakeplant.konnaxion.com"):
                jobs._run_publish_packaged_universes("test", {"instance_id": PRODUCTION_INSTANCE, "domain": PRODUCTION_DOMAIN},
                                                     lambda phase, percentage, message: phases.append(phase))
        self.assertNotIn("complete", phases)

    def test_same_origin_frontend_redirect_allowed(self):
        def redirect(request):
            if request.url.path == "/":
                return httpx.Response(307, headers={"Location": "/landing"})
            return self.fake_http(request)
        with httpx.Client(transport=httpx.MockTransport(redirect)) as client:
            self.assertEqual(len(require_public_routes(PRODUCTION_DOMAIN, CATALOG, get=client.get)), 4)


if __name__ == "__main__":
    unittest.main()
