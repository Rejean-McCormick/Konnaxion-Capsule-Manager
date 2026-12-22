import unittest
from kx_agent.security.policy_v69 import STANDARD, REINFORCED, validate_policy_profile, transition
from kx_agent.security.service_context_v69 import service_prefix


class PolicyV69(unittest.TestCase):
    def setUp(self):
        self.old={"policy_version":"konnaxion-security-policy-v68","capsule_id":"fixture",
                  "trusted_public_keys":["authority.pem"],"require_reinforced_checks":False}
        self.new=dict(self.old,policy_version=STANDARD,qualification_profile=STANDARD)

    def test_exact_transition(self):
        transition(self.old,self.new)
        validate_policy_profile(self.new)
        validate_policy_profile(self.old)

    def test_trust_and_candidate_cannot_change(self):
        for field,value in (("capsule_id","other"),("trusted_public_keys",["other.pem"])):
            with self.subTest(field=field),self.assertRaises(ValueError):
                transition(self.old,dict(self.new,**{field:value}))

    def test_profile_mismatch_and_downgrade(self):
        for doc in (dict(self.new,qualification_profile=REINFORCED),
                    dict(self.new,require_reinforced_checks=True),
                    dict(self.old,qualification_profile=STANDARD),
                    dict(self.new,policy_version="konnaxion-security-policy-v69-unknown")):
            with self.assertRaises(ValueError): validate_policy_profile(doc)
        with self.assertRaises(ValueError):
            transition(dict(self.old,require_reinforced_checks=True),self.new)

    def test_reinforced_transition(self):
        transition(self.old,dict(self.new,policy_version=REINFORCED,
                    qualification_profile=REINFORCED,require_reinforced_checks=True))


class ServiceContextV69(unittest.TestCase):
    props={"User":"kx-agent","Group":"kx-agent","SupplementaryGroups":"docker","MainPID":"123"}
    status="Uid:\t988 988 988 988\nGid:\t990 990 990 990\nGroups:\t103 990\n"

    def test_real_service_groups(self):
        self.assertEqual(service_prefix(self.props,self.status,988,990,103,0,103,0o660),
                         ["runuser","-u","kx-agent","-g","kx-agent","-G","docker","--"])

    def test_do_not_invent_docker_membership(self):
        for status in (self.status.replace("103 990","990"),self.status.replace("103 990","0 103 990")):
            with self.assertRaises(ValueError):
                service_prefix(self.props,status,988,990,103,0,103,0o660)

    def test_reject_other_identity_or_socket_permissions(self):
        with self.assertRaises(ValueError):
            service_prefix(self.props,self.status,988,990,103,0,103,0o666)
        with self.assertRaises(ValueError):
            service_prefix(dict(self.props,User="root"),self.status,988,990,103,0,103,0o660)
