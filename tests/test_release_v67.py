"""V6.7 contract regression tests; no network or production operations."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kx_manager.services import release_v67
from kx_manager.ui.agent_execution_client import _AgentHttpExecutionClient

JOB = "12345678-1234-1234-1234-123456789abc"
CID = "konnaxion-v14-release-2026.12.20-offline-1825166f"
TARGET = {"instance_id": "prod", "droplet_host": "example.invalid", "domain": "example.invalid",
          "remote_kx_root": "/opt/konnaxion", "remote_capsule_dir": "/opt/konnaxion/capsules"}


class TestNativeRelease(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.key = self.root / "public.pem"
        self.key.write_bytes(b"test only")
        self.policy = {"instance_id": "prod", "policy_version": "v1", "capsule_id": CID,
                       "image_reference_mode": "capsule-image-id-v1",
                       "capsule_public_key_sha256": hashlib.sha256(self.key.read_bytes()).hexdigest()}
        self.client = SimpleNamespace(
            _get=lambda path: {"ok": True, "release_contract": "native-v67"},
            _post=lambda path, data: {"ok": True, "data": self.policy},
        )

    def test_native_preflight_and_mismatch(self):
        self.assertEqual(release_v67.check_control_plane(self.client, TARGET, self.key), self.policy)
        self.policy["capsule_public_key_sha256"] = "wrong"
        with self.assertRaisesRegex(RuntimeError, "trusted capsule key differs"):
            release_v67.check_control_plane(self.client, TARGET, self.key)

    def test_no_registry_fallback(self):
        self.policy["image_reference_mode"] = "registry-digest-v1"
        with self.assertRaisesRegex(RuntimeError, "offline image policy"):
            release_v67.check_control_plane(self.client, TARGET, self.key)

    def test_no_old_agent_or_missing_policy_fallback(self):
        self.client._post = lambda *_: {"ok": False}
        with self.assertRaisesRegex(RuntimeError, "policy not ready"):
            release_v67.check_control_plane(self.client, TARGET, self.key)
        self.client._get = lambda *_: {"ok": True}
        with self.assertRaisesRegex(RuntimeError, "Agent incompatible"):
            release_v67.check_control_plane(self.client, TARGET, self.key)

    def test_prepared_receipt_exact_target_and_backup(self):
        result = {"release_state": "prepared-not-admitted", "activated": False, "production_qualification": False,
                  "capsule_sha256": "a" * 64, "capsule_file": "candidate.kxcap", "instance_id": "prod",
                  "backup": {"verified": True}}
        job = {"status": "succeeded", "payload": TARGET, "result": result}
        lookup = lambda *a, **kw: job
        self.assertEqual(release_v67.prepared_resume(JOB, TARGET, lookup), result)
        with self.assertRaisesRegex(RuntimeError, "target differs"):
            release_v67.prepared_resume(JOB, {**TARGET, "domain": "wrong.invalid"}, lookup)
        result["backup"]["verified"] = False
        with self.assertRaisesRegex(RuntimeError, "valid native preparation"):
            release_v67.prepared_resume(JOB, TARGET, lookup)
        with self.assertRaisesRegex(RuntimeError, "Invalid native"):
            release_v67.prepared_resume("../unsafe", TARGET, lookup)

    def test_start_claim_never_replayed(self):
        release_v67.claim_resume(self.root, JOB, "first")
        with self.assertRaisesRegex(RuntimeError, "already attempted"):
            release_v67.claim_resume(self.root, JOB, "second")
        self.assertEqual((self.root / (JOB + ".activation-claim")).read_text(), "first\n")

    def test_pinned_remote_reuse_no_transfer(self):
        client = _AgentHttpExecutionClient("http://example.invalid")
        capsule = self.root / (CID + ".kxcap")
        capsule.write_bytes(b"test candidate")
        payload = {**TARGET, "capsule_file": str(capsule),
                   "expected_sha256": hashlib.sha256(capsule.read_bytes()).hexdigest()}
        with patch.object(_AgentHttpExecutionClient, "_ssh_privileged", return_value={"ok": True, "stdout": "KX_REUSE"}), \
             patch("kx_manager.ui.agent_execution_client._run_argv", side_effect=AssertionError("unexpected transfer")):
            self.assertTrue(client._copy_pinned_capsule(payload)["reused"])
        with patch.object(_AgentHttpExecutionClient, "_ssh_privileged", return_value={"ok": False, "message": "collision"}):
            self.assertFalse(client._copy_pinned_capsule(payload)["ok"])
        capsule.write_bytes(b"changed")
        with patch.object(_AgentHttpExecutionClient, "_ssh_privileged", side_effect=AssertionError("unexpected SSH")):
            self.assertFalse(client._copy_pinned_capsule(payload)["ok"])

    def test_atomic_import_never_overwrites(self):
        from kx_agent.capsules import importer
        src, dst = self.root / "src", self.root / "dst"
        src.write_bytes(b"original")
        with patch.object(importer, "assert_under_root", side_effect=lambda p: p), patch.object(importer, "ensure_dir", side_effect=lambda p: p.mkdir(exist_ok=True)):
            importer.atomic_copy_file(src, dst)
            src.write_bytes(b"replacement")
            with self.assertRaises(importer.CapsuleAlreadyExistsError):
                importer.atomic_copy_file(src, dst)
        self.assertEqual(dst.read_bytes(), b"original")

    def test_prepared_image_reuse_requires_exact_local_id(self):
        from kx_agent.security import release_admission as admission
        image = "sha256:" + "a" * 64
        runtime = SimpleNamespace(image_inspect=lambda ref: SimpleNamespace(image_id=ref))
        with patch.object(admission, "offline_render_image_map", return_value={"frontend": image}):
            result = admission.reuse_prepared_images("prod", CID, runtime)
            self.assertTrue(result["reused"])
            self.assertEqual(result["loaded_count"], 0)
            runtime.image_inspect = lambda ref: SimpleNamespace(image_id="wrong")
            with self.assertRaisesRegex(Exception, "image identity differs"):
                admission.reuse_prepared_images("prod", CID, runtime)

    def test_running_identity_not_just_http_health(self):
        from kx_agent.security import release_admission as admission
        expected = "sha256:" + "a" * 64
        compose = {"x-konnaxion": {"capsule_id": CID}}
        runtime = SimpleNamespace(config=SimpleNamespace(compose_file=self.root / "compose.yml"),
            ps=lambda: [SimpleNamespace(service="frontend", state="running", container_id="a" * 12)],
            _run=lambda *a, **kw: SimpleNamespace(ok=True, stdout=expected))
        with patch.object(admission, "offline_render_image_map", return_value={"frontend": expected}), \
             patch("kx_agent.runtime.compose.read_compose_file", return_value=compose):
            self.assertTrue(admission.running_release("prod", CID, runtime)["verified"])
            runtime._run = lambda *a, **kw: SimpleNamespace(ok=True, stdout="sha256:" + "b" * 64)
            with self.assertRaisesRegex(Exception, "image differs"):
                admission.running_release("prod", CID, runtime)

    def test_new_candidate_stops_before_remote_mutation(self):
        from kx_manager.services import operation_jobs as jobs, release, deploy
        from kx_manager.ui import agent_execution_client as execution
        candidate = self.root / (CID + ".kxcap")
        candidate.write_bytes(b"fixture")
        digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
        fake = SimpleNamespace(check_droplet_agent=lambda **kw: {"ok": True},
                               _get=self.client._get, _post=self.client._post)
        with patch("kx_manager.defaults.droplet_environment_overrides", return_value={}), \
             patch.object(execution, "_AgentHttpExecutionClient", return_value=fake), \
             patch.object(jobs, "append_job_log"), patch.object(jobs, "_update_job"), \
             patch.object(release, "release_signing_paths", return_value=(self.root / "private.pem", self.key)), \
             patch.object(release, "prepare_signed_release", return_value={"capsule_id": CID,
                 "capsule_file": str(candidate), "capsule_version": "fixture", "public_key_file": str(self.key),
                 "capsule_sha256": digest}), \
             patch.object(deploy, "deploy_droplet", side_effect=AssertionError("unexpected deploy")):
            result = jobs._run_one_click_release(JOB, {**TARGET, "droplet_name": "fixture",
                "reinforced_checks": True}, lambda *a: None)
        self.assertEqual(result["release_state"], "awaiting-policy")
        self.assertFalse(result["activated"])
        self.assertTrue(result["reinforced_checks"])

    def test_resume_admission_denial_does_not_consume_claim(self):
        from kx_manager.services import operation_jobs as jobs, release, deploy
        from kx_manager.ui import agent_execution_client as execution
        candidate = self.root / (CID + ".kxcap")
        candidate.write_bytes(b"fixture")
        digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
        receipt = {"release_state": "prepared-not-admitted", "activated": False, "production_qualification": False,
                   "instance_id": "prod", "capsule_file": str(candidate), "capsule_sha256": digest,
                   "backup": {"verified": True}, "reinforced_checks": True}
        def post(path, data):
            if path == "/instances/release-preflight": return {"ok": True, "data": self.policy}
            if path == "/instances/status": return {"ok": True, "data": {"services": [{"name": "frontend"}]}}
            if path == "/instances/release-admission-check":
                self.assertTrue(data["reinforced_checks"])
                return {"ok": False, "message": "proof missing"}
            raise AssertionError(path)
        fake = SimpleNamespace(check_droplet_agent=lambda **kw: {"ok": True}, _get=self.client._get, _post=post)
        with patch("kx_manager.defaults.droplet_environment_overrides", return_value={}), \
             patch.object(execution, "_AgentHttpExecutionClient", return_value=fake), \
             patch.object(jobs, "get_operation_job", return_value={"status": "succeeded", "payload": TARGET, "result": receipt}), \
             patch.object(jobs, "append_job_log"), patch.object(jobs, "_update_job"), \
             patch.object(jobs, "operation_job_dir", return_value=self.root), \
             patch.object(release, "release_signing_paths", return_value=(self.root / "private.pem", self.key)), \
             patch.object(release, "prepare_signed_release", return_value={"capsule_id": CID,
                 "capsule_file": str(candidate), "capsule_version": "fixture", "public_key_file": str(self.key),
                 "capsule_sha256": digest}), \
             patch.object(deploy, "start_droplet_instance", side_effect=AssertionError("unexpected start")), \
             patch.object(deploy, "deploy_droplet", side_effect=AssertionError("unexpected update")):
            with self.assertRaisesRegex(RuntimeError, "admission not ready"):
                jobs._run_one_click_release("resume-fixture", {**TARGET, "droplet_name": "fixture",
                    "release_resume_job_id": JOB}, lambda *a: None)
        self.assertFalse((self.root / (JOB + ".activation-claim")).exists())

    def test_refresh_plan_is_stage_first_relocatable_and_agent_only(self):
        from kx_manager.services.agent_refresh_v67 import refresh_command
        script = refresh_command("/opt/konnaxion", "fixture", "/tmp/m", "/tmp/d", "a" * 64, "b" * 64)
        self.assertIn("uv venv --relocatable", script)
        self.assertIn("uv sync --locked --no-dev --no-editable", script)
        self.assertLess(script.index("relocation-probe"), script.index("systemctl stop konnaxion-agent"))
        self.assertIn("chmod 0600", script)
        self.assertIn("trap rollback ERR", script)
        self.assertNotIn("docker compose", script)
        self.assertNotIn("docker pull", script)


if __name__ == "__main__":
    unittest.main()
