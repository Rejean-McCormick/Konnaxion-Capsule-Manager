"""Read-only native firewall probe regression tests."""
import subprocess
import unittest
from unittest.mock import patch

from kx_agent.security.evidence import _firewall_enabled


class FirewallEvidenceV68(unittest.TestCase):
    @staticmethod
    def result(code, out=""):
        return subprocess.CompletedProcess([], code, stdout=out, stderr="")

    @patch("kx_agent.security.evidence.subprocess.run")
    def test_privileged_read_only_fallback(self, run):
        run.side_effect=[self.result(1), FileNotFoundError(), self.result(0, "Status: active\n")]
        ok, evidence = _firewall_enabled()
        self.assertTrue(ok)
        self.assertEqual(evidence["backend"], "ufw-readonly-sudo")
        self.assertEqual(run.call_args.args[0], ["/usr/bin/sudo","-n","--","/usr/sbin/ufw","status"])
        self.assertEqual(run.call_args.kwargs["env"]["LC_ALL"],"C")

    @patch("kx_agent.security.evidence.subprocess.run")
    def test_inactive_never_passes(self, run):
        run.side_effect=[self.result(1), FileNotFoundError(), self.result(0, "Status: inactive\n")]
        self.assertFalse(_firewall_enabled()[0])

    @patch("kx_agent.security.evidence.subprocess.run")
    def test_partial_or_error_text_never_passes(self, run):
        run.side_effect=[self.result(1), FileNotFoundError(), self.result(0, "Not status: active\n")]
        self.assertFalse(_firewall_enabled()[0])

    @patch("kx_agent.security.evidence.subprocess.run")
    def test_all_probes_fail_closed(self, run):
        run.side_effect=FileNotFoundError()
        self.assertFalse(_firewall_enabled()[0])

    @patch("kx_agent.security.evidence.subprocess.run")
    def test_direct_ufw_does_not_need_sudo(self, run):
        run.return_value=self.result(0,"Status: active\n")
        self.assertTrue(_firewall_enabled()[0])
        self.assertEqual(run.call_count,1)
