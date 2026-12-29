"""Local regression cases; no real Docker or downloads."""
import hashlib,json,os,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import shutil
from kx_builder import package as native
from kx_builder import locked_inputs as l

def sha(b):return hashlib.sha256(b).hexdigest()
def manifest(root):
    records={}
    for rel in [*(f'wheels/demo{i}.whl' for i in range(83)),*(f'debs/demo{i}.deb' for i in range(14)),'backend-runtime-requirements.lock']:
        p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(rel.encode());records[rel]={'bytes':p.stat().st_size,'sha256':l.sha(p)}
    d='sha256:'+'a'*64;e='sha256:'+'b'*64
    m={'format':'kx.p006-locked-native-inputs/0.1','files':records,'os_inventory_after_sha256':'a'*64,'bases':{'python':{'id':d,'repo_digest':'python@'+d},'node':{'id':e,'repo_digest':'node@'+e}},'external_images':{k:d for k in ('postgres:16','redis:7','traefik:v3.1','nginx:stable')}}
    (root/'manifest.json').write_text(json.dumps(m));return m,l.sha(root/'manifest.json')
class Cases(unittest.TestCase):
    def test_opt_in_and_incomplete(self):
        with patch.dict(os.environ,{'KX_LOCKED_BUILD_INPUTS':'','KX_LOCKED_BUILD_INPUTS_SHA256':''}):
            self.assertIsNone(l.load_locked_inputs())
        with patch.dict(os.environ,{'KX_LOCKED_BUILD_INPUTS':'bad','KX_LOCKED_BUILD_INPUTS_SHA256':''}):
            with self.assertRaises(l.LockedInputError):l.load_locked_inputs()
    def test_lock_bytes_and_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);m,h=manifest(root)
            with patch.dict(os.environ,{'KX_LOCKED_BUILD_INPUTS':d,'KX_LOCKED_BUILD_INPUTS_SHA256':h}):
                self.assertEqual(l.load_locked_inputs()[1],m)
                (root/'wheels/demo0.whl').write_text('drift')
                with self.assertRaises(l.LockedInputError):l.load_locked_inputs()
    def test_extra_package_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);_,h=manifest(root);(root/'debs/extra.deb').touch()
            with patch.dict(os.environ,{'KX_LOCKED_BUILD_INPUTS':d,'KX_LOCKED_BUILD_INPUTS_SHA256':h}):
                with self.assertRaises(l.LockedInputError):l.load_locked_inputs()
    def test_backend_recipe(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);inputs=root/'inputs';inputs.mkdir();m,h=manifest(inputs)
            context=root/'backend';context.mkdir();src=context/'Dockerfile'
            raw=b'FROM python:latest\nCOPY --chown=django:django ./compose/production/django/entrypoint /entrypoint\nCOPY --chown=django:django . ${APP_HOME}\n'
            src.write_bytes(raw);m['host_pins']={'backend/compose/production/django/Dockerfile':sha(raw)}
            new,path=l.stage_backend(context,src,inputs,m,h,root);s=path.read_text()
            self.assertIn('dpkg --unpack /locked/debs/*.deb',s);self.assertIn('--require-hashes',s)
            self.assertIn('COPY --chown=django:django app/ ${APP_HOME}',s)
            self.assertNotIn('apt-get update',s);self.assertNotIn('pip wheel',s)
            self.assertEqual(len(list((new/'locked/wheels').iterdir())),83)
    def test_frontend_recipe(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'pnpm-lock.yaml').write_text('tarball: https://registry.npmjs.org/demo/-/demo.tgz\n')
            m={'bases':{'node':{'repo_digest':'node@sha256:'+'1'*64}}};s=l.stage_frontend(root,{'pnpm_version':'10.20.0'},m,'a'*64).read_text()
            self.assertIn('pnpm fetch --frozen-lockfile --ignore-scripts',s);self.assertIn('RUN --network=none pnpm install --offline --frozen-lockfile',s);self.assertIn('RUN --network=none pnpm build',s)
            self.assertLess(s.index('pnpm fetch'),s.index('COPY . .'))
    def test_frontend_private_or_insecure_ref_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'pnpm-lock.yaml').write_text('tarball: https://example.invalid/file.tgz\n')
            with self.assertRaises(l.LockedInputError):l.stage_frontend(root,{'pnpm_version':'10.20.0'},{},'a'*64)
    def test_playwright_deprecation_documentation_allowed(self):
        raw="""lockfileVersion: '9.0'
packages:
  playwright@1.0.0:
    resolution: {integrity: sha512-abc}
    deprecated: See https://playwright.dev/docs/intro
  demo@1.0.0:
    homepage: https://playwright.dev/docs/test
    resolution: {tarball: 'https://registry.npmjs.org/demo/-/demo.tgz'}
"""
        l.validate_frontend_lock_urls(raw)
    def test_playwright_tarball_and_alias_refused(self):
        for raw in (
            "packages:\n  demo@1:\n    resolution: {tarball: 'https://playwright.dev/download.tgz'}\n",
            "packages:\n  demo@1:\n    deprecated: &link https://playwright.dev/docs\n    resolution: {tarball: *link}\n",
            "importers:\n  .:\n    dependencies:\n      demo: {version: 'https://playwright.dev/download.tgz'}\n",
        ):
            with self.assertRaises(l.LockedInputError):l.validate_frontend_lock_urls(raw)
    def test_doc_scope_and_credentials_refused(self):
        for raw in (
            "packages:\n  demo@1:\n    deprecated: https://example.invalid/docs\n",
            "packages:\n  demo@1:\n    deprecated: https://user@playwright.dev/docs\n",
            "packages:\n  demo@1:\n    deprecated: https://playwright.dev/docs?token=fictional\n",
            "packages:\n  demo@1:\n    resolution: {homepage: 'https://playwright.dev/docs'}\n",
            "# https://playwright.dev/docs\npackages: {}\n",
        ):
            with self.assertRaises(l.LockedInputError):l.validate_frontend_lock_urls(raw)
    def test_duplicate_yaml_key_refused(self):
        raw="packages:\n  demo@1:\n    deprecated: https://playwright.dev/docs\n    deprecated: other\n"
        with self.assertRaises(l.LockedInputError):l.validate_frontend_lock_urls(raw)
    def test_worlds_and_source_drift(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'lock').write_text('x');m={'worlds_tree_sha256':'a'*64,'host_pins':{'lock':l.sha(root/'lock')}}
            l.check_source_inputs(root,{'tree_sha256':'a'*64,'version':'0.3.7'},m)
            with self.assertRaises(l.LockedInputError):l.check_source_inputs(root,{'tree_sha256':'b'*64,'version':'0.3.7'},m)
    def test_native_export_uses_locked_routes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);host=root/'host';front=host/'frontend';front.mkdir(parents=True)
            (front/'package.json').write_text('{"packageManager":"pnpm@10.20.0"}')
            (front/'pnpm-lock.yaml').write_text("lockfileVersion: '9.0'\nimporters:\n  .: {}\npackages:\n  demo@1: {}\n")
            (front/'env.mjs').touch()
            backend=host/'backend';dockerfile=backend/'compose/production/django/Dockerfile';dockerfile.parent.mkdir(parents=True);dockerfile.write_text('FROM scratch')
            (backend/'requirements').mkdir();(backend/'requirements/production.txt').touch()
            inputs=root/'inputs';inputs.mkdir();manifest(root=inputs)
            m=json.loads((inputs/'manifest.json').read_text())
            m['external_images']={k:'sha256:'+'a'*64 for k in m['external_images']}
            for v in m['bases'].values():v['id']='sha256:'+'a'*64
            fakeid='sha256:'+'c'*64;stage=root/'stage';stage.mkdir()
            tags=native.scoped_image_tags(native.CANONICAL_IMAGE_TAGS,'v14','test')
            def save(*,image,archive):archive.parent.mkdir(parents=True,exist_ok=True);archive.write_bytes(b'fictional')
            with patch.object(native,'load_locked_inputs',return_value=(inputs,m,'a'*64)),patch.object(native,'check_source_inputs'),patch.object(native,'stage_backend',side_effect=lambda c,df,*a:(c,df)),patch.object(native,'stage_frontend',side_effect=lambda c,*a:c/'Dockerfile.capsule'),patch.object(native,'_docker_image_exists',return_value=False),patch.object(native,'_copy_source_tree_for_docker_context',side_effect=shutil.copytree),patch.object(native,'_stage_worlds_distribution_dependency',return_value=root/'vendor'),patch.object(native,'require_worlds_lock',return_value={'version':'0.3.7','tree_sha256':'1'*64}),patch.object(native,'_validate_backend_context'),patch.object(native,'_docker_build_image') as build,patch.object(native,'_docker_pull_image') as pull,patch.object(native,'_docker_save_image',side_effect=save),patch.object(native,'_run_docker_command',side_effect=lambda args,**kw:SimpleNamespace(stdout=fakeid if '--platform' in args else 'sha256:'+'a'*64)),patch('kx_shared.offline_images.docker_archive_image_id',return_value=fakeid):
                result=native._export_runtime_image_archives(host,stage,capsule_id='test',image_tags=tags,frontend_lock=native.require_frontend_lock(front))
                self.assertEqual(len(result),8)
                self.assertEqual([x.kwargs['locked_network'] for x in build.call_args_list],['none','default'])
                pull.assert_not_called()
                self.assertTrue(json.loads((stage/'metadata/locked-build-inputs.json').read_text())['backend_offline_inputs_used'])
    def resume_fixture(self, root):
        tags=native.scoped_image_tags(native.CANONICAL_IMAGE_TAGS,'v14','fictional')
        pins={ref:{'general_id':'sha256:'+format(i+1,'064x'),'amd64_id':'sha256:'+format(i+20,'064x')} for i,ref in enumerate(sorted(set(tags.values())))}
        return {'format':'kx.p006-resume-image-export/0.1','image_tags':tags,'images':pins,'locked_manifest_sha256':'a'*64}
    def test_resume_plan_hash_and_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);plan=self.resume_fixture(root);f=root/'plan.json';f.write_text(json.dumps(plan))
            with patch.dict(os.environ,{'KX_LOCKED_BUILD_INPUTS':d,'KX_LOCKED_BUILD_INPUTS_SHA256':'a'*64,'KX_LOCKED_RESUME_PLAN':str(f),'KX_LOCKED_RESUME_PLAN_SHA256':l.sha(f)}):
                self.assertEqual(l.load_resume_plan()[0],plan)
                f.write_text('modified')
                with self.assertRaises(l.LockedInputError):l.load_resume_plan()
    def test_resume_wrong_alias_and_manifest_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);plan=self.resume_fixture(root);f=root/'plan.json'
            for wrong in ('alias','manifest'):
                bad=json.loads(json.dumps(plan))
                if wrong=='alias':bad['image_tags']['flower']=bad['image_tags']['frontend-next']
                else:bad['locked_manifest_sha256']='b'*64
                f.write_text(json.dumps(bad))
                with patch.dict(os.environ,{'KX_LOCKED_BUILD_INPUTS':d,'KX_LOCKED_BUILD_INPUTS_SHA256':'a'*64,'KX_LOCKED_RESUME_PLAN':str(f),'KX_LOCKED_RESUME_PLAN_SHA256':l.sha(f)}):
                    with self.assertRaises(l.LockedInputError):l.load_resume_plan()
    def test_resume_identity_label_and_platform_refused(self):
        plan=self.resume_fixture(None);ref=plan['image_tags']['django-api'];pin=plan['images'][ref]
        for wrong in ('none','general','platform','architecture','label'):
            obj={'Id':pin['amd64_id'],'Architecture':'amd64','Os':'linux','Config':{'Labels':{'org.konnaxion.p006.locked-inputs':'a'*64}}}
            general=pin['general_id']
            if wrong=='general':general='sha256:'+'f'*64
            if wrong=='platform':obj['Id']='sha256:'+'f'*64
            if wrong=='architecture':obj['Architecture']='arm64'
            if wrong=='label':obj['Config']['Labels']={}
            with patch.object(native,'_run_docker_command',side_effect=lambda args,**kw:SimpleNamespace(stdout=json.dumps(obj) if '--platform' in args else general)):
                if wrong=='none':self.assertEqual(native._inspect_resume_identity(ref,pin,'a'*64),pin['amd64_id'])
                else:
                    with self.assertRaises(native.PackageError):native._inspect_resume_identity(ref,pin,'a'*64)
    def test_resume_exports_actual_pinned_platform_without_build_or_pull(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);host=root/'host';front=host/'frontend';front.mkdir(parents=True)
            (front/'package.json').write_text('{"packageManager":"pnpm@10.20.0"}')
            (front/'pnpm-lock.yaml').write_text("lockfileVersion: '9.0'\nimporters:\n  .: {}\npackages:\n  demo@1: {}\n")
            (front/'env.mjs').touch()
            backend=host/'backend';df=backend/'compose/production/django/Dockerfile';df.parent.mkdir(parents=True);df.write_text('FROM scratch')
            inputs=root/'inputs';inputs.mkdir();m,h=manifest(inputs)
            plan=self.resume_fixture(root);tags=plan['image_tags'];pins=plan['images']
            m['external_images']={k:pins[k]['general_id'] for k in m['external_images']}
            def inspect(args,**kw):
                ref=args[-3]
                if ref not in pins:return SimpleNamespace(stdout=next(v['id'] for v in m['bases'].values() if v['repo_digest']==ref))
                pin=pins[ref]
                if '--platform' not in args:return SimpleNamespace(stdout=pin['general_id'])
                if args[-1]=='{{json .}}':
                    return SimpleNamespace(stdout=json.dumps({'Id':pin['amd64_id'],'Os':'linux','Architecture':'amd64','Config':{'Labels':{'org.konnaxion.p006.locked-inputs':'a'*64}}}))
                return SimpleNamespace(stdout=pin['amd64_id'])
            def save(*,image,archive):archive.parent.mkdir(parents=True,exist_ok=True);archive.write_bytes(image.encode())
            def archive_id(archive,image,*args):
                self.assertEqual(archive.read_bytes(),image.encode())
                return pins[image]['amd64_id']
            stage=root/'stage';stage.mkdir()
            with patch.object(native,'load_locked_inputs',return_value=(inputs,m,'a'*64)),patch.object(native,'load_resume_plan',return_value=(plan,'b'*64)),patch.object(native,'check_source_inputs') as check,patch.object(native,'stage_backend') as sb,patch.object(native,'stage_frontend') as sf,patch.object(native,'_docker_image_exists',return_value=True),patch.object(native,'_copy_source_tree_for_docker_context',side_effect=shutil.copytree),patch.object(native,'_stage_worlds_distribution_dependency',return_value=root/'vendor'),patch.object(native,'require_worlds_lock',return_value={'version':'0.3.7','tree_sha256':'1'*64}),patch.object(native,'_validate_backend_context'),patch.object(native,'_docker_build_image') as build,patch.object(native,'_docker_pull_image') as pull,patch.object(native,'_docker_save_image',side_effect=save),patch.object(native,'_run_docker_command',side_effect=inspect),patch('kx_shared.offline_images.docker_archive_image_id',side_effect=archive_id):
                result=native._export_runtime_image_archives(host,stage,capsule_id='fictional',image_tags=tags,frontend_lock=native.require_frontend_lock(front))
                self.assertEqual(len(result),8)
                self.assertTrue(all(x['image_id']==pins[x['image']]['amd64_id'] for x in result))
                build.assert_not_called();pull.assert_not_called();sb.assert_not_called();sf.assert_not_called();check.assert_called_once()
                meta=json.loads((stage/'metadata/locked-build-inputs.json').read_text())
                self.assertTrue(meta['images_reused']);self.assertFalse(meta['backend_offline_inputs_used'])
                self.assertEqual(meta['resume_plan_sha256'],'b'*64)
    def make_auth_template(self, root, raw):
        backend=root/'backend';f=backend/native._P006_AUTH_TEMPLATE_REL;f.parent.mkdir(parents=True)
        f.write_bytes(raw);(backend/'manage.py').touch()
        df=backend/'compose/production/django/Dockerfile';df.parent.mkdir(parents=True);df.write_text('FROM scratch')
        return backend,f
    def test_exact_reviewed_template_is_copied_only_in_backend(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);backend,f=self.make_auth_template(root,b'<!-- FILE: backend/konnaxion/templates/account/base_manage_password.html -->\r\n{% extends "account/base_manage.html" %}\r\n\r\n{% block main %}\r\n  <div class="card">\r\n    <div class="card-body">\r\n      {% block content %}\r\n      {% endblock content %}\r\n    </div>\r\n  </div>\r\n{% endblock main %}\r\n\r\n')
            (f.parent/'other_password.html').write_text('fictional')
            native._copy_source_tree_for_docker_context(backend,root/'dest')
            self.assertEqual((root/'dest'/native._P006_AUTH_TEMPLATE_REL).read_bytes(),f.read_bytes())
            self.assertFalse((root/'dest'/f.parent.relative_to(backend)/'other_password.html').exists())
            self.assertTrue(native._filename_is_forbidden(f))
            front=root/'frontend';shutil.copytree(backend,front)
            native._copy_source_tree_for_docker_context(front,root/'front-dest')
            self.assertFalse((root/'front-dest'/native._P006_AUTH_TEMPLATE_REL).exists())
    def test_changed_template_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);backend,_=self.make_auth_template(root,b'changed fictional template')
            with self.assertRaisesRegex(native.PackageError,'changed'):native._copy_source_tree_for_docker_context(backend,root/'dest')
    def test_mixed_resume_requires_exact_backend_proof(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);old=self.resume_fixture(root);p=root/'old.json';p.write_text(json.dumps(old))
            new=json.loads(json.dumps(old));new['format']='kx.p006-resume-image-export/0.2'
            oldtag=old['image_tags']['django-api'];tag='konnaxion/django-api:v14-build-'+'c'*12+'-'+'d'*32
            for k in ('django-api','celeryworker','celerybeat','flower'):new['image_tags'][k]=tag
            del new['images'][oldtag];new['images'][tag]={'general_id':'sha256:'+'d'*64,'amd64_id':'sha256:'+'e'*64}
            proof={'format':'orkestra.p006-locked-backend-template-measurement/0.1','status':'all_selected_bytes_match','image':tag,'identity':new['images'][tag],'locked_manifest_sha256':'a'*64,'host_files':419,'worlds_files':66,'runtime_distributions':83,'cleanup_verified':True,'template_sha256':native._P006_AUTH_TEMPLATE_SHA256}
            q=root/'proof.json';q.write_text(json.dumps(proof));new['repair']={'prior_plan_sha256':l.sha(p),'measurement_sha256':l.sha(q)}
            f=root/'resume.json';f.write_text(json.dumps(new))
            env={'KX_LOCKED_BUILD_INPUTS':d,'KX_LOCKED_BUILD_INPUTS_SHA256':'a'*64,'KX_LOCKED_RESUME_PLAN':str(f),'KX_LOCKED_RESUME_PLAN_SHA256':l.sha(f),'KX_LOCKED_REPAIR_PRIOR_PLAN':str(p),'KX_LOCKED_REPAIR_MEASUREMENT':str(q)}
            with patch.dict(os.environ,env):
                self.assertEqual(l.load_resume_plan()[0],new)
                q.write_text('drift')
                with self.assertRaises(l.LockedInputError):l.load_resume_plan()
    def test_linked_reviewed_template_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);backend,f=self.make_auth_template(root,b'different')
            other=root/'external';other.write_bytes(b'fictional');f.unlink()
            try:f.symlink_to(other)
            except OSError:self.skipTest('Symlinks unavailable on this workstation')
            with self.assertRaises(native.PackageError):native._copy_source_tree_for_docker_context(backend,root/'dest')
if __name__=='__main__':unittest.main()
