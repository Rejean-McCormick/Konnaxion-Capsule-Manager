import subprocess
import unittest
from unittest.mock import patch
from kx_agent.security.host_guard_v681 import CHAIN, verify_pair, rules
from kx_agent.security.evidence import _firewall_enabled

def table(v6=False):
    return "\n".join(["-P INPUT ACCEPT","-P FORWARD DROP","-P OUTPUT ACCEPT",
        "-N DOCKER","-N "+CHAIN,"-A INPUT -j "+CHAIN,
        *["-A "+CHAIN+" "+" ".join(r) for r in rules(v6)]])

class HostGuardTests(unittest.TestCase):
    def test_exact_dual_stack(self):
        self.assertTrue(verify_pair(table(),table(True))[0])
    def test_docker_only_or_ipv6_missing(self):
        for bad in ("-P INPUT ACCEPT\n-P FORWARD DROP\n", ""):
            self.assertFalse(verify_pair(table(),bad)[0])
    def test_no_bypass_trailing_or_early_allow(self):
        for bad in (table()+"\n-A INPUT -j ACCEPT",
                    table().replace("-A "+CHAIN+" -j DROP","-A "+CHAIN+" -j ACCEPT"),
                    table().replace("-A INPUT -j "+CHAIN,"-A INPUT -j ACCEPT\n-A INPUT -j "+CHAIN)):
            self.assertFalse(verify_pair(bad,table(True))[0])
    def test_rule_canonicalization(self):
        self.assertTrue(verify_pair(table().replace("RELATED,ESTABLISHED","ESTABLISHED,RELATED"),
                                  table(True).replace("ipv6-icmp","icmpv6"))[0])
    @patch("kx_agent.security.evidence.subprocess.run")
    def test_native_readonly_exact(self,run):
        run.side_effect=[FileNotFoundError(),FileNotFoundError(),subprocess.CompletedProcess([],1,stdout="",stderr=""),
                         subprocess.CompletedProcess([],0,stdout=table(),stderr=""),
                         subprocess.CompletedProcess([],0,stdout=table(True),stderr="")]
        ok,evidence=_firewall_enabled()
        self.assertTrue(ok)
        self.assertTrue(evidence["ipv6"]["guard_complete"])
        self.assertEqual(run.call_args.args[0],["/usr/bin/sudo","-n","--","/usr/sbin/ip6tables","-w","5","-t","filter","-S"])
    @patch("kx_agent.security.evidence.subprocess.run")
    def test_partial_probe_denied(self,run):
        run.side_effect=[FileNotFoundError(),FileNotFoundError(),FileNotFoundError(),
                         subprocess.CompletedProcess([],0,stdout=table(),stderr=""),
                         subprocess.CompletedProcess([],1,stdout="",stderr="")]
        self.assertFalse(_firewall_enabled()[0])
