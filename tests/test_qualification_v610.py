import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from kx_agent.backups.qualification_v610 import isolate_compose, compare_counts, SERVICES, target_name

class QualificationV610(unittest.TestCase):
    def setUp(self):
        self.target="kxqual-0123456789abcdef"
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/self.target
        self.root.mkdir()
        self.images={k:"sha256:"+f"{i+1:064x}" for i,k in enumerate(sorted(SERVICES))}
        self.spec={"name":"konnaxion-"+self.target,"x-konnaxion":{"instance_id":self.target,
              "network_profile":"local_only","exposure_mode":"private","public_mode_enabled":False},
              "networks":{"private":{"name":"kx-"+self.target+"-private","driver":"bridge"}},
              "services":{k:{"container_name":"kx-"+self.target+"-"+k,"image":v,"pull_policy":"never",
                 "security_opt":["no-new-privileges:true"],"networks":["private"],"volumes":[str(self.root/"media")+":/media:ro"]} for k,v in self.images.items()}}
    def test_internal_no_pull(self):
        result=isolate_compose(self.spec,self.target,self.root,self.images)
        self.assertTrue(result["networks"]["private"]["internal"])
        self.assertTrue(all(s["restart"]=="no" for s in result["services"].values()))
        self.assertNotIn("internal",self.spec["networks"]["private"])
    def test_shared_mount_and_privileges_fail(self):
        for key,value in [("volumes",["/var/run/docker.sock:/socket"]),("privileged",True),
                          ("ports",["80:80"]),("network_mode","host"),("image","latest"),("pull_policy","always")]:
            spec=copy.deepcopy(self.spec);spec["services"]["traefik"][key]=value
            with self.subTest(key=key),self.assertRaises(RuntimeError):
                isolate_compose(spec,self.target,self.root,self.images)
    def test_external_network_denied(self):
        self.spec["networks"]["private"]["external"]=True
        with self.assertRaises(RuntimeError):isolate_compose(self.spec,self.target,self.root,self.images)
    def test_production_target_denied(self):
        for t in ["konnaxion-prod","../abc","kxqual-123"]:
            with self.assertRaises(RuntimeError):target_name(t)
    def test_data_invariant(self):
        compare_counts({"worlds":5,"migrations":8},{"worlds":5,"migrations":9})
        with self.assertRaises(RuntimeError):
            compare_counts({"worlds":5,"migrations":8},{"worlds":0,"migrations":9})

    def test_effective_compose_rejects_foreign_bind(self):
        import json
        from types import SimpleNamespace
        from kx_agent.backups.qualification_v610 import validate_effective
        spec=isolate_compose(self.spec,self.target,self.root,self.images)
        actual=copy.deepcopy(spec)
        for item in actual['services'].values():item['volumes']=[{'type':'bind','source':str(self.root/'media'),'target':'/media'}]
        class Runtime:
            def _compose_args(self,args):return SimpleNamespace(ok=True,stdout=json.dumps(actual))
        validate_effective(Runtime(),self.target,self.root,self.images,spec)
        actual['services']['traefik']['volumes'][0]['source']=str(self.root.parent)
        with self.assertRaises(RuntimeError):validate_effective(Runtime(),self.target,self.root,self.images,spec)
