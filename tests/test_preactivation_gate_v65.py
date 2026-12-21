from datetime import datetime, timezone
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from kx_agent.security.preactivation import _payload, _protected, CHECKS

D = "sha256:" + "a"*64
I = "sha256:" + "b"*64


class ProducerContract(unittest.TestCase):
    def setUp(self):
        self.identity = {"capsule_digest": D, "capsule_digests": [D], "image_digests": [I]}
        self.checks = [{"check": c, "status": "PASS", "blocking": True} for c in sorted(CHECKS)]

    def build(self):
        return _payload("instance", "candidate", "config-digest", self.identity, self.checks,
                        now=datetime(2026, 1, 1, tzinfo=timezone.utc))

    def test_exact_scope(self):
        subject = self.build()["subject"]
        self.assertEqual(subject["release_identity"], self.identity)
        self.assertEqual(subject["stage"], "preactivation")
        self.assertEqual(subject["image_identity_kind"], "config-digest")

    def test_warn_blocked(self):
        self.checks[0]["status"] = "WARN"
        with self.assertRaises(RuntimeError):
            self.build()

    def test_missing_check_blocked(self):
        self.checks.pop()
        with self.assertRaises(RuntimeError):
            self.build()

    def test_duplicate_check_blocked(self):
        self.checks[-1] = self.checks[0]
        with self.assertRaises(RuntimeError):
            self.build()

    def test_image_digest_missing_blocked(self):
        self.identity["image_digests"] = []
        with self.assertRaises(RuntimeError):
            self.build()

    def test_manifest_mismatch_blocked(self):
        self.identity["capsule_digests"] = [I]
        with self.assertRaises(RuntimeError):
            self.build()

    def test_duplicate_ids_blocked(self):
        self.identity["image_digests"] = [I, I]
        with self.assertRaises(RuntimeError):
            self.build()

    def test_relative_protected_path_blocked(self):
        with self.assertRaises(RuntimeError):
            _protected("relative.pem")


if __name__ == "__main__":
    unittest.main()
