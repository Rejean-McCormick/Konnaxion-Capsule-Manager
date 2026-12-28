"""Regression tests for source-build identity and input checks, no Docker needed."""
from __future__ import annotations
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import kx_builder.package as p
from kx_builder.build_guard import BuildInputError, require_frontend_lock, require_worlds_lock, scoped_image_tags

def make_frontend(root: Path):
    root.mkdir(parents=True,exist_ok=True)
    (root/"package.json").write_text('{"packageManager":"pnpm@10.20.0"}',encoding="utf-8")
    (root/"pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\nimporters:\n  .: {}\npackages:\n  js-tokens@4.0.0: {}\n",encoding="utf-8")
    (root/"env.mjs").write_text("export default {};\n",encoding="utf-8")
def make_worlds(host: Path, vendor: Path):
    package=vendor/"konnaxion/worlds"
    package.mkdir(parents=True)
    (package/"apps.py").write_text("# fixture only\n",encoding="utf-8")
    (vendor/"pyproject.toml").write_text('[project]\nname="konnaxion-worlds"\nversion="0.3.7"\n',encoding="utf-8")
    h=hashlib.sha256()
    for f in sorted([vendor/"pyproject.toml",package/"apps.py"]):
        h.update(f.relative_to(vendor).as_posix().encode());h.update(b"\0");h.update(hashlib.sha256(f.read_bytes()).digest());h.update(b"\n")
    (host/"WORLD_ENGINE.lock.json").write_text(json.dumps({"distribution":"konnaxion-worlds","version":"0.3.7","tree_sha256":h.hexdigest()}),encoding="utf-8")
class TestSourceBuildGuard(unittest.TestCase):
    def test_unique_tags_and_aliases(self):
        a=scoped_image_tags(p.CANONICAL_IMAGE_TAGS,"v14","same")
        b=scoped_image_tags(p.CANONICAL_IMAGE_TAGS,"v14","same")
        self.assertNotEqual(a["django-api"],b["django-api"])
        self.assertNotEqual(a["frontend-next"],"konnaxion/frontend-next:v14")
        for key in ("celeryworker","celerybeat","flower"):self.assertEqual(a[key],a["django-api"])
        self.assertEqual(a["postgres"],"postgres:16")
        man=p._default_manifest_images(app_version="v14",image_tags=a)
        self.assertTrue(all(x["image"]==a[x["service"]] for x in man))
    def test_generated_frozen_install(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);make_frontend(root)
            d=p._write_frontend_capsule_dockerfile(root).read_text()
            self.assertIn("COPY package.json pnpm-lock.yaml ./",d)
            self.assertIn("pnpm install --frozen-lockfile",d)
            self.assertNotIn("--no-frozen-lockfile",d)
            self.assertIn("10.20.0",d)
    def test_lock_absence_and_drift(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);make_frontend(r)
            a=require_frontend_lock(r)
            (r/"pnpm-lock.yaml").write_text("lockfileVersion: 9\nimporters: {}\npackages: {}\n")
            self.assertNotEqual(require_frontend_lock(r),a)
            (r/"pnpm-lock.yaml").unlink()
            with self.assertRaises(BuildInputError):require_frontend_lock(r)
    def test_unpinned_package_manager(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);make_frontend(r)
            (r/"package.json").write_text('{"packageManager":"pnpm@latest"}')
            with self.assertRaises(BuildInputError):require_frontend_lock(r)
    def test_embedded_url_credentials(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);make_frontend(r)
            lock=r/"pnpm-lock.yaml"
            lock.write_bytes(lock.read_bytes()+b"  secret: {tarball: 'https://user:password@example.invalid/a'}\n")
            with self.assertRaises(BuildInputError):require_frontend_lock(r)
    def test_worlds_exact_and_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);host=root/"host";host.mkdir();vendor=root/"vendor"
            make_worlds(host,vendor)
            self.assertEqual(require_worlds_lock(host,vendor)["files"],2)
            (vendor/"konnaxion/worlds/apps.py").write_text("# changed\n")
            with self.assertRaises(BuildInputError):require_worlds_lock(host,vendor)
    def test_missing_frontend_blocks_before_docker(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"source/frontend").mkdir(parents=True);(root/"staging").mkdir()
            with patch.object(p,"_export_runtime_image_archives") as docker:
                with self.assertRaises(p.PackageError):
                    p._stage_capsule_from_source(root/"source",root/"staging",channel="local",capsule_id="test",capsule_version="1",profile="local_only",sign=False)
                docker.assert_not_called()
    def test_export_uses_same_tags_and_checks_before_build(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);host=root/"host";make_frontend(host/"frontend")
            backend=host/"backend";dockerfile=backend/"compose/production/django/Dockerfile";dockerfile.parent.mkdir(parents=True);dockerfile.write_text("FROM scratch\n")
            staging=root/"staging";staging.mkdir()
            vendor=root/"vendor";make_worlds(host,vendor)
            tags=scoped_image_tags(p.CANONICAL_IMAGE_TAGS,"v14","test")
            lock=require_frontend_lock(host/"frontend")
            import shutil
            def copy(src,dst):shutil.copytree(src,dst)
            def save(*,image,archive):
                archive.parent.mkdir(parents=True,exist_ok=True);archive.write_bytes(b"fictional test archive")
            fakeid="sha256:"+"a"*64
            with patch.object(p,"_docker_image_exists",return_value=False), patch.object(p,"_copy_source_tree_for_docker_context",side_effect=copy), patch.object(p,"_stage_worlds_distribution_dependency",return_value=vendor), patch.object(p,"_docker_build_image") as b, patch.object(p,"_docker_pull_image"), patch.object(p,"_docker_save_image",side_effect=save), patch.object(p,"_run_docker_command",return_value=SimpleNamespace(stdout=fakeid)), patch("kx_shared.offline_images.docker_archive_image_id",return_value=fakeid):
                entries=p._export_runtime_image_archives(host,staging,capsule_id="test",image_tags=tags,frontend_lock=lock)
                self.assertEqual([x.kwargs["image"] for x in b.call_args_list],[tags["django-api"],tags["frontend-next"]])
                self.assertEqual({x["service"]:x["image"] for x in entries},{x["service"]:tags[x["service"]] for x in entries})
                self.assertEqual(len(entries),8)
                self.assertTrue((staging/"metadata/worlds-source-lock.json").is_file())
    def test_existing_build_tag_refused(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);make_frontend(r/"host/frontend");(r/"host/backend").mkdir()
            tags=scoped_image_tags(p.CANONICAL_IMAGE_TAGS,"v14","test")
            with patch.object(p,"_docker_image_exists",return_value=True),patch.object(p,"_docker_build_image") as build:
                with self.assertRaises(p.PackageError):p._export_runtime_image_archives(r/"host",r/"staging",capsule_id="test",image_tags=tags,frontend_lock=require_frontend_lock(r/"host/frontend"))
                build.assert_not_called()
if __name__=="__main__":unittest.main(verbosity=2)
