"""Regression tests for the exact Compose 2.26.1 parser rejection."""
import json
import subprocess
import unittest
from unittest.mock import patch

from kx_agent.runtime import migrations as m

BASE = ["docker", "compose", "-p", "fixture", "-f", "compose.yml"]
IMAGE = "sha256:" + "a" * 64
OK = m.DATABASE_AUTH_OK + "\n"
UNKNOWN = "unknown flag: --pull\n"


def result(code=0, stdout="", stderr=""):
    return subprocess.CompletedProcess([], code, stdout, stderr)


def config(**overrides):
    service = dict(image=IMAGE, pull_policy="never")
    service.update(overrides)
    return result(stdout=json.dumps({"services": {"django-api": service}}))


class ComposeAuthCompatTest(unittest.TestCase):
    def fixture(self, replies):
        return patch.object(m.subprocess, "run", side_effect=replies)

    def test_supported_compose_preserves_original_cli_flag(self):
        with self.fixture([result(stdout=OK)]) as run:
            self.assertEqual(m._database_auth_probe(BASE,120).stdout, OK)
        self.assertEqual(run.call_count,1)
        self.assertIn("--pull",run.call_args.args[0])

    def test_compose_226_fallback_verified_local_image(self):
        with self.fixture([
            result(16,stderr=UNKNOWN), config(),
            result(stdout=IMAGE+"\n"), result(stdout=OK),
        ]) as run:
            self.assertEqual(m._database_auth_probe(BASE,120).stdout, OK)
        calls=[call.args[0] for call in run.call_args_list]
        self.assertEqual(calls[1],BASE+["config","--format","json"])
        self.assertEqual(calls[2],["docker","image","inspect","--format","{{.Id}}",IMAGE])
        self.assertEqual(calls[3],BASE+["run","--rm","--no-deps","-T","django-api","python","-c",m.DATABASE_AUTH_PROBE])
        for call in run.call_args_list:
            self.assertEqual(call.kwargs["timeout"],120)
            self.assertTrue(call.kwargs["capture_output"])
            self.assertFalse(call.kwargs["check"])

    def test_fallback_refuses_unproved_policy(self):
        for reply in (
            config(pull_policy="always"), config(pull_policy=None),
            config(pull_policy="missing"), config(image="django:latest"),
            config(build={"context":"."}), result(1,stderr="SECRET"),
            result(stdout="invalid JSON"), result(stdout='{"services":{"django-api":null}}'),
        ):
            with self.subTest(reply=reply), self.fixture([result(16,stderr=UNKNOWN),reply]) as run:
                with self.assertRaisesRegex(m.MigrationError,"pull_policy=never") as exc:
                    m._database_auth_probe(BASE,120)
                self.assertNotIn("SECRET",str(exc.exception))
                self.assertEqual(run.call_count,2)

    def test_fallback_refuses_missing_or_changed_local_image(self):
        for reply in (result(1),result(stdout="sha256:"+"b"*64)):
            with self.subTest(reply=reply), self.fixture([result(16,stderr=UNKNOWN),config(),reply]) as run:
                with self.assertRaisesRegex(m.MigrationError,"local immutable image"):
                    m._database_auth_probe(BASE,120)
                self.assertEqual(run.call_count,3)

    def test_no_retry_for_real_or_ambiguous_error(self):
        for message in ("password authentication failed","unknown flag: --other","application says unknown flag: --pull"):
            with self.subTest(message=message), self.fixture([result(1,stderr=message)]) as run:
                self.assertEqual(m._database_auth_probe(BASE,120).returncode,1)
                self.assertEqual(run.call_count,1)

    def test_failed_fallback_is_not_retried(self):
        with self.fixture([result(16,stderr=UNKNOWN),config(),result(stdout=IMAGE),result(1)]) as run:
            self.assertEqual(m._database_auth_probe(BASE,120).returncode,1)
            self.assertEqual(run.call_count,4)

    def test_timeout_never_retries(self):
        with self.fixture([subprocess.TimeoutExpired("compose",120)]) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                m._database_auth_probe(BASE,120)
            self.assertEqual(run.call_count,1)
