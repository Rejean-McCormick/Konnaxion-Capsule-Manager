import unittest
from copy import deepcopy
from kx_agent.security.policy_v69 import (STANDARD,REINFORCED,DEVELOPMENT,DEFERRED,
                                          validate_policy_profile,validate_development_subject,transition)

class DevelopmentV611(unittest.TestCase):
    def setUp(self):
        self.old={"instance_id":"fixture","capsule_id":"fixture-capsule","trusted_public_keys":["key.pem"],
                  "policy_version":STANDARD,"qualification_profile":STANDARD,"require_reinforced_checks":False}
        self.subject="sha256:"+"a"*64
        self.approval={"schema":"kx.development-acceptance.v611","instance_id":"fixture","capsule_id":"fixture-capsule",
                       "release_set_digest":self.subject,"acknowledged_deferred_ids":DEFERRED,
                       "focused_http_sha256":"sha256:"+"b"*64,"explicit_owner_approval":True}
        self.new=dict(self.old,policy_version=DEVELOPMENT,qualification_profile=DEVELOPMENT,development_acceptance=self.approval)

    def test_exact_owner_transition_and_measurement(self):
        transition(self.old,self.new)
        validate_development_subject(self.new,self.subject)
        with self.assertRaises(ValueError): validate_development_subject(self.new,"sha256:"+"c"*64)

    def test_no_silent_or_reinforced_downgrade(self):
        for old in (dict(self.old,policy_version=REINFORCED,qualification_profile=REINFORCED,require_reinforced_checks=True),
                    dict(self.old,policy_version="konnaxion-security-policy-v68")):
            with self.assertRaises(ValueError): transition(old,self.new)
        v68=dict(self.old,policy_version="konnaxion-security-policy-v68")
        v68.pop("qualification_profile")
        transition(v68,self.new)
        with self.assertRaises(ValueError): transition(dict(v68,require_reinforced_checks=True),self.new)
        for key,value in (("explicit_owner_approval",False),("capsule_id","other"),("instance_id","other"),
                          ("acknowledged_deferred_ids",[]),("focused_http_sha256","bad")):
            new=deepcopy(self.new);new["development_acceptance"][key]=value
            with self.assertRaises(ValueError): transition(self.old,new)
        new=dict(self.new);new.pop("development_acceptance")
        with self.assertRaises(ValueError):validate_policy_profile(new)

    def test_never_replace_trust_or_identity(self):
        for key,value in (("trusted_public_keys",["different"]),("instance_id","else"),("capsule_id","else")):
            with self.assertRaises(ValueError): transition(self.old,dict(self.new,**{key:value}))
