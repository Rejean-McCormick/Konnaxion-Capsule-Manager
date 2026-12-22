import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace

from kx_agent.backups import qualification_v610 as q


class RecoveryPermitTests(unittest.TestCase):
    def setUp(self):
        self.args = ("konnaxion-prod", "kxqual-0123456789abcdef",
                     "konnaxion-prod_20261222_143938_pre_update",
                     "konnaxion-v14-release-2026.12.20-offline-1825166f", "a"*64, "b"*64)
        self.subject = q.permit_subject(*self.args)
        self.now = datetime.now(timezone.utc)
        self.doc = {**self.subject, "issued_at": self.now.isoformat(),
                    "expires_at": (self.now+timedelta(minutes=30)).isoformat(), "nonce": "c"*32}

    def test_live_permit_exact_subject(self):
        self.assertEqual(len(q.validate_permit(self.doc, self.subject, now=self.now)),64)

    def test_no_production_target(self):
        with self.assertRaises(RuntimeError):
            q.permit_subject(self.args[0], self.args[0], *self.args[2:])

    def test_no_other_source(self):
        with self.assertRaises(RuntimeError):
            q.permit_subject("other", *self.args[1:])

    def test_wrong_purpose_subject_or_nonce_rejected(self):
        for field, value in (("purpose","activate"),("target","kxqual-1111111111111111"),
                             ("source","other"),("archive_sha256","d"*64),("manifest_sha256","d"*64),
                             ("capsule_id","other"),("backup_id","other"),("nonce","short"),
                             ("schema","invalid")):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                q.validate_permit({**self.doc,field:value},self.subject,now=self.now)

    def test_no_extra_permission(self):
        with self.assertRaises(RuntimeError):
            q.validate_permit({**self.doc,"skip_pep":True},self.subject,now=self.now)

    def test_expiry_and_future_and_long_lifetime_rejected(self):
        for start,end in ((-120,-1),(1,120),(0,3601),(0,0)):
            with self.subTest(start=start,end=end), self.assertRaises(RuntimeError):
                q.validate_permit({**self.doc,"issued_at":(self.now+timedelta(seconds=start)).isoformat(),
                     "expires_at":(self.now+timedelta(seconds=end)).isoformat()},self.subject,now=self.now)

    def test_failure_report_no_secret(self):
        try: raise PermissionError(13, "secret text", "/private/secret.pem")
        except PermissionError as exc:
            report=q.failure_detail(exc,"authorize")
        self.assertEqual(report["errno"],13)
        self.assertEqual(report["failure_type"],"PermissionError")
        self.assertNotIn("secret text",json.dumps(report))
        self.assertNotIn("/private/secret.pem",json.dumps(report))
        self.assertIn("trace",report)

    def test_permit_digest_changes_when_reissued(self):
        self.assertNotEqual(q.validate_permit(self.doc,self.subject,now=self.now),
                            q.validate_permit({**self.doc,"nonce":"d"*32},self.subject,now=self.now))

    def test_context_rechecks_permit_and_target_policy(self):
        from kx_agent.security import release_admission as adm
        with TemporaryDirectory() as d:
            root=Path(d)
            manifest=root/"backup-manifest.json";manifest.write_bytes(b"manifest")
            import hashlib
            ctx=q.Qualification(self.args[3],self.args[4],hashlib.sha256(b"manifest").hexdigest(),
                    root,{},self.args[1],self.args[2],"e"*64)
            with patch.object(q,"load_permit",return_value="e"*64), \
                 patch.object(adm,"_existing_image_policy",return_value=None), \
                 patch.object(adm,"admission_required",return_value=True) as admission:
                q.check_qualification(ctx,*self.args[:3])
                admission.assert_called_once_with("konnaxion-prod")
            with patch.object(q,"load_permit",return_value="f"*64):
                with self.assertRaises(RuntimeError):q.check_qualification(ctx,*self.args[:3])
            with patch.object(q,"load_permit",return_value="e"*64), \
                 patch.object(adm,"_existing_image_policy",return_value={}):
                with self.assertRaises(RuntimeError):q.check_qualification(ctx,*self.args[:3])

    def test_context_does_not_allow_other_backup(self):
        with self.assertRaises(RuntimeError):
            q.check_qualification(q.Qualification(self.args[3],self.args[4],self.args[5],Path("."),{},
                    self.args[1],self.args[2],"e"*64),self.args[0],self.args[1],"other")
