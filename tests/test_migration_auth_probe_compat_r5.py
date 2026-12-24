"""Offline compatibility checks for the Compose v2 authentication probe."""
import json
import subprocess
import unittest
from unittest.mock import patch
from kx_agent.runtime import migrations as m

BASE = ['docker','compose','-f','synthetic.yml']
IMAGE = 'sha256:' + 'a' * 64
SERVICE = m.DockerService.DJANGO_API.value

def result(code, stdout='', stderr=''):
    return subprocess.CompletedProcess([], code, stdout, stderr)

def config(image=IMAGE, policy='never', build=False):
    row = {'image': image, 'pull_policy': policy}
    if build:row['build']={}
    return result(0,json.dumps({'services':{SERVICE:row}}))

class OfflineComposeProbeTests(unittest.TestCase):
    def test_modern_compose_never_retries_success(self):
        with patch.object(m.subprocess,'run',return_value=result(0,m.DATABASE_AUTH_OK)) as run:
            self.assertEqual(m._database_auth_probe(BASE,15).returncode,0)
            run.assert_called_once()
            self.assertIn('--pull',run.call_args.args[0])
            self.assertIn('never',run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs['timeout'],15)

    def test_auth_failure_does_not_retry(self):
        for failure in ('authentication failed','service failed: unknown flag: --pull','unknown flag: --pull-policy'):
            with self.subTest(failure=failure), patch.object(m.subprocess,'run',return_value=result(1,stderr=failure)) as run:
                self.assertEqual(m._database_auth_probe(BASE,15).returncode,1)
                run.assert_called_once()

    def test_timeout_never_retries(self):
        with patch.object(m.subprocess,'run',side_effect=subprocess.TimeoutExpired(BASE,15)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):m._database_auth_probe(BASE,15)
            run.assert_called_once()

    def test_fallback_rejects_unproved_policy(self):
        for invalid in (config('mutable:latest'),config(policy='missing'),config(build=True),result(0,'{'),result(1)):
            with self.subTest(invalid=invalid.returncode), patch.object(m.subprocess,'run',side_effect=[result(1,stderr='unknown flag: --pull'),invalid]) as run:
                with self.assertRaises(m.MigrationError):m._database_auth_probe(BASE,15)
                self.assertEqual(run.call_count,2)

    def test_fallback_rejects_unproved_image(self):
        for inspected in (result(1),result(0,'sha256:'+'b'*64)):
            with self.subTest(code=inspected.returncode), patch.object(m.subprocess,'run',side_effect=[result(1,stderr='unknown flag: --pull'),config(),inspected]) as run:
                with self.assertRaises(m.MigrationError):m._database_auth_probe(BASE,15)
                self.assertEqual(run.call_count,3)

    def test_fallback_only_after_exact_local_immutable_image(self):
        with patch.object(m.subprocess,'run',side_effect=[result(1,stderr='unknown flag: --pull'),config(),result(0,IMAGE+'\n'),result(0,m.DATABASE_AUTH_OK)]) as run:
            self.assertEqual(m._database_auth_probe(BASE,15).returncode,0)
            calls=run.call_args_list
            self.assertEqual(len(calls),4)
            self.assertEqual(calls[1].args[0],BASE+['config','--format','json'])
            self.assertEqual(calls[2].args[0],['docker','image','inspect','--format','{{.Id}}',IMAGE])
            self.assertNotIn('--pull',calls[3].args[0])
            self.assertEqual(calls[3].args[0],BASE+['run','--rm','--no-deps','-T',SERVICE,'python','-c',m.DATABASE_AUTH_PROBE])

if __name__=='__main__':unittest.main()
