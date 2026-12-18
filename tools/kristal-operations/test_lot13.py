"""Linux preflight: actual reviewed KCM backup/archive routines with a fake dump transport.
The PostgreSQL data path is only qualified by native_worker.py on a Docker host."""
import json,os,sys,unittest,uuid,shutil,tarfile,io
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import tempfile
import zstandard as zstd
from codec import *
from native_worker import validated_set,tar_inventory

HERE=Path(__file__).resolve().parent
class Tests(unittest.TestCase):
    def setUp(self):
        self.root=Path(os.environ.get('LOT13_TEST_ROOT',str(HERE)))/('test-run-'+uuid.uuid4().hex);self.root.mkdir()
    def tearDown(self):
        shutil.rmtree(self.root)
    def test_bad_tar(self):
        for name,kind in [('../oops',tarfile.REGTYPE),('/media/a',tarfile.REGTYPE),('media/link',tarfile.SYMTYPE),('media/a:stream',tarfile.REGTYPE)]:
            p=self.root/'bad.tar.zst'
            buf=io.BytesIO()
            with tarfile.open(fileobj=buf,mode='w') as t:
                m=tarfile.TarInfo(name);m.type=kind;t.addfile(m)
            p.write_bytes(zstd.ZstdCompressor().compress(buf.getvalue()))
            with self.assertRaises(ValueError):tar_inventory(p,'media')
    def test_duplicate_tar(self):
        p=self.root/'bad.tar.zst';buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode='w') as t:
            for _ in range(2):t.addfile(tarfile.TarInfo('media/a'))
        p.write_bytes(zstd.ZstdCompressor().compress(buf.getvalue()))
        with self.assertRaises(ValueError):tar_inventory(p,'media')
    def test_manifest_exact_members(self):
        with self.assertRaises(ValueError):make_manifest({'checkpoint_id':'x'},{'postgres.dump':b'x'}, {})
    def test_native_codec_vector(self):
        from integrate import node_env
        env=node_env()
        blobs={key:('synthetic:'+key).encode() for key in MEMBERS}
        blobs["backup-manifest.json"]=encode({"fixture":True})
        b={'checkpoint_id':uuid.uuid4().hex,'instance_id':'test','backup_id':'test_backup','backup_class':'manual','fixture_only':True}
        rebuilt,expected,imported,facts=build_roundtrip(self.root/'construction',HERE/'retained-tools',b,blobs,{'test':'non-postgres-vector'},env)
        self.assertEqual(rebuilt,blobs);self.assertEqual(facts['diag']['counts'],{'PASS':15})
        self.assertTrue(facts['security']['tamper_refused'])
        self.assertEqual(sha(readback(self.root,env)),facts['archive_sha256'])
        part=imported/'payload/postgres.dump';part.write_bytes(b'corrupt')
        with self.assertRaises(ValueError):decode(imported,expected)
    def test_owner_backup_restore_vector(self):
        owner=os.environ.get('LOT13_TEST_OWNER')
        if not owner:self.skipTest('owner source not provided for vector')
        # Actual KCM backup executor with only PostgreSQL transport mocked.
        os.environ['KX_ROOT']=str(self.root)
        os.environ['KX_MANAGER_ENV_FILE']=str(self.root/'no-env')
        sys.path.insert(0,owner)
        from kx_agent.backups import executor
        from kx_agent.backups.verify import verify_backup,BackupVerificationOptions
        from kx_agent.backups.restore import RestoreRunner,RestoreOperationSet,make_restore_new_plan,_restore_media_archive
        from kx_shared.paths import instance_media_dir,instance_env_dir,instance_logs_dir
        source='k13-0123456789abcdef-src';target='k13-0123456789abcdef-dst'
        put(instance_media_dir(source)/'a.bin',b'a');put(instance_media_dir(source)/'nested/b.bin',b'b')
        put(instance_env_dir(source)/'fixture.env',b'FIXTURE_SECRET=hidden-value\n')
        put(instance_logs_dir(source)/'fixture.txt',b'fixture log')
        class FakeTransport:
            def validate_available(self):pass
            def exec(self,service,args):return SimpleNamespace(ok=True,stdout='fixture_user' if args[1]=='POSTGRES_USER' else 'fixture_db')
            def exec_to_file(self,service,args,dest,**kw):dest.write_bytes(b'PGDMP not a real dump');return SimpleNamespace(ok=True)
        with patch.object(executor,'runtime_for_instance',return_value=FakeTransport()):
            r=executor.create_verified_instance_backup(source,'manual')
        self.assertTrue(r.verified)
        f=Path(r.backup_path);blobs,media=validated_set(f,source,r.backup_id)
        self.assertEqual(len(blobs),5);self.assertNotIn(b'hidden-value',blobs['backup-manifest.json'])
        from integrate import node_env
        env=node_env()
        binding={'checkpoint_id':uuid.uuid4().hex,'instance_id':source,'backup_id':r.backup_id,'backup_class':'manual','fixture_only':True}
        recovered,_,_,facts=build_roundtrip(self.root/'construction',HERE/'retained-tools',binding,blobs,{'test':'owner-set-with-fake-dump'},env)
        self.assertEqual(recovered,blobs);self.assertEqual(facts['diag']['counts'],{'PASS':15})
        self.assertTrue(facts['security']['persistent_readback'])
        v=lambda plan,arts:{'verified':verify_backup(source,'manual',r.backup_id,options=BackupVerificationOptions(allow_missing_logs=False)).accepted}
        plan=make_restore_new_plan(source_backup_id=r.backup_id,source_instance_id=source,new_instance_id=target,backup_dir=f)
        RestoreRunner(RestoreOperationSet(verify_backup_func=v)).preflight(plan)
        d=instance_media_dir(target);self.assertEqual(_restore_media_archive(f/'media.tar.zst',d)['files'],2)
        self.assertEqual({p.relative_to(d).as_posix():sha(p.read_bytes()) for p in d.rglob('*') if p.is_file()},media)
        # Tampering must fail owner verifier and independent exact checks.
        (f/'postgres.dump').write_bytes(b'PGDMP altered')
        self.assertFalse(v(plan,None)['verified'])
        with self.assertRaises(ValueError):validated_set(f,source,r.backup_id)
if __name__=='__main__':unittest.main(verbosity=2)
