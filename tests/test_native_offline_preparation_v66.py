"""V6.6A: native workflow regressions only; no network, Docker or VPS."""
import hashlib
import subprocess
import tarfile
from pathlib import Path

import pytest


REQUIRED = (
    'kx_agent/actions.py', 'kx_agent/runtime/compose.py',
    'kx_agent/security/release_admission.py', 'kx_agent/security/preactivation.py',
    'kx_shared/offline_images.py', 'kx_manager/services/operation_jobs.py',
    'kx_builder/package.py', 'kx_cli/main.py', 'pyproject.toml', 'uv.lock',
)


def _git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True)


def _repo(root):
    _git(root, 'init', '-b', 'main')
    _git(root, 'config', 'user.name', 'V6 test')
    _git(root, 'config', 'user.email', 'v6-test@example.invalid')
    for name in REQUIRED:
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('test\n', encoding='utf8')
    (root / '.gitignore').write_text('.env\n.venv/\n', encoding='utf8')
    _git(root, 'add', '.')
    _git(root, 'commit', '-m', 'test source')
    (root / '.env').write_text('NOT_FOR_ARCHIVE=dummy', encoding='utf8')
    (root / '.venv').mkdir()
    (root / '.venv' / 'dummy').write_text('ignored', encoding='utf8')


def test_native_refresh_archive_only_committed_main(tmp_path, monkeypatch):
    from kx_manager.ui import droplet_bootstrap as boot
    _repo(tmp_path)
    monkeypatch.setattr(boot, '_project_root', lambda: tmp_path)
    archive = boot._make_manager_bootstrap_archive()
    try:
        with tarfile.open(archive) as tar:
            files = [m for m in tar if m.isfile()]
            assert {m.name for m in files} == set(REQUIRED) | {'.gitignore'}
            assert len(set(m.name for m in files)) == len(files)
            assert all(m.mode == 0o644 for m in files)
    finally:
        archive.unlink()
    (tmp_path / REQUIRED[0]).write_text('uncommitted\n', encoding='utf8')
    with pytest.raises(RuntimeError, match='clean committed main'):
        boot._make_manager_bootstrap_archive()


def test_native_refresh_rejects_tracked_key(tmp_path, monkeypatch):
    from kx_manager.ui import droplet_bootstrap as boot
    _repo(tmp_path)
    (tmp_path / 'private.pem').write_text('dummy', encoding='utf8')
    _git(tmp_path, 'add', 'private.pem')
    _git(tmp_path, 'commit', '-m', 'bad tracked key fixture')
    monkeypatch.setattr(boot, '_project_root', lambda: tmp_path)
    with pytest.raises(RuntimeError, match='Unsafe tracked Agent archive member'):
        boot._make_manager_bootstrap_archive()


def test_existing_capsule_selection_never_builds_or_generates_key(tmp_path, monkeypatch):
    from kx_manager.services import release
    from kx_builder import verify
    cid = 'konnaxion-v14-release-2026.12.20-offline-test'
    capsule = tmp_path / (cid + '.kxcap')
    capsule.write_bytes(b'fixture-not-a-real-capsule')
    digest = hashlib.sha256(capsule.read_bytes()).hexdigest()
    key = tmp_path / 'signing' / release.RELEASE_PUBLIC_KEY_NAME
    key.parent.mkdir()
    key.write_bytes(b'fixture-not-a-real-key')
    def fail(*a, **kw):
        pytest.fail('must not build or generate keys')
    monkeypatch.setattr(release, 'ensure_release_signing_keys', fail)
    monkeypatch.setattr(release.builder, 'build_capsule', fail)
    monkeypatch.setattr(release, 'load_public_key_pem', lambda path: object())
    monkeypatch.setattr(release, 'public_key_fingerprint_sha256', lambda obj: 'fixture')
    def strict_verify(path, **kwargs):
        assert path == capsule and kwargs['strict'] is True
        assert kwargs['require_signature_verifier'] is True
        assert kwargs['public_key'] == key.read_bytes()
        return {'ok': True, 'capsule_id': cid, 'capsule_version': 'fixture', 'manifest': {'channel': 'release'}}
    monkeypatch.setattr(verify, 'verify_capsule_file', strict_verify)
    payload = {'local_runtime_root': str(tmp_path), 'capsule_file': str(capsule), 'release_candidate_sha256': digest}
    result = release.prepare_signed_release(payload)
    assert result['capsule_sha256'] == digest
    assert result['build']['skipped'] is True
    assert result['signing_keys_created'] is False
    capsule.write_bytes(b'changed')
    with pytest.raises(RuntimeError, match='SHA-256'):
        release.prepare_signed_release(payload)


def test_native_prepare_request_forbids_start_and_copy(tmp_path):
    from kx_manager.services.deploy import DropletDeployRequest, _validate_droplet_request, DeployValidationError
    key = tmp_path / 'id_ed25519'; key.write_text('fixture')
    req = DropletDeployRequest(droplet_host='example.invalid', droplet_user='kx-admin', ssh_key_path=key,
                              domain='example.invalid', confirmed=True, update_existing=True,
                              release_prepare_only=True, release_candidate_sha256='a' * 64,
                              copy_capsule=False, start=True)
    with pytest.raises(DeployValidationError, match='Offline preparation'):
        _validate_droplet_request(req)
    req.start = False; req.copy_capsule = True
    with pytest.raises(DeployValidationError, match='Offline preparation'):
        _validate_droplet_request(req)
    req.copy_capsule = False
    _validate_droplet_request(req)


def test_native_prepare_job_never_refreshes_or_publishes(tmp_path, monkeypatch):
    from kx_manager.services import operation_jobs as jobs, release, deploy, release_v67
    monkeypatch.setattr(release_v67, "check_control_plane", lambda *a: {"image_reference_mode": "capsule-image-id-v1", "capsule_id": "candidate"})
    from kx_manager.ui import agent_execution_client as execution
    capsule = tmp_path / 'candidate.kxcap'; capsule.write_bytes(b'candidate')
    digest = hashlib.sha256(capsule.read_bytes()).hexdigest()
    prepared = {'capsule_id': 'candidate', 'capsule_version': 'fixture', 'capsule_file': str(capsule),
                'public_key_file': 'public.pem', 'capsule_sha256': digest}
    monkeypatch.setattr(release, 'prepare_signed_release', lambda data: prepared)
    monkeypatch.setattr(jobs, '_update_job', lambda *a, **kw: {})
    monkeypatch.setattr(jobs, 'append_job_log', lambda *a, **kw: None)
    def fail(*a, **kw):
        pytest.fail('preparation must not refresh, rotate trust or publish Universes')
    monkeypatch.setattr(jobs, '_refresh_healthy_agent_code', fail)
    monkeypatch.setattr(jobs, '_sync_trusted_release_public_key', fail)
    monkeypatch.setattr(jobs, '_publish_packaged_universes', fail)
    class Client:
        def __init__(self, *a, **kw): pass
        def check_droplet_agent(self, **kw): return {'ok': True}
        def _post(self, path, payload):
            assert path == '/instances/status'
            return {'ok': True, 'data': {'services': [{'name': 'django', 'state': 'running'}]}}
    monkeypatch.setattr(execution, '_AgentHttpExecutionClient', Client)
    monkeypatch.setattr(execution, '_remote_agent_base_url', lambda data: 'http://fixture.invalid')
    from kx_manager import defaults
    monkeypatch.setattr(defaults, 'droplet_environment_overrides', lambda: {})
    def native_deploy(req):
        assert req.release_prepare_only and not req.start and not req.copy_capsule and not req.build
        assert req.verify and req.run_security_gate
        assert req.release_candidate_sha256 == digest
        return deploy.DeployResult(ok=True, action='deploy_droplet', instance_id='test', message='fixture',
            data={'release_state':'prepared-not-admitted', 'offline_preparation': {'capsule_sha256':digest},
                  'pre_update_backup':{'verified':True}})
    monkeypatch.setattr(deploy, 'deploy_droplet', native_deploy)
    result = jobs._run_one_click_release('fixture', {'instance_id':'test', 'droplet_name':'fixture-vps', 'droplet_host':'example.invalid',
        'droplet_user':'kx-admin', 'domain':'example.invalid', 'capsule_file':str(capsule),
        'release_candidate_sha256':digest, 'release_prepare_only':True}, lambda *a, **kw: None)
    assert result.get('ok') is True, result.get('message')
    assert result['release_state'] == 'prepared-not-admitted'
    assert result['activated'] is False and result['production_qualification'] is False


def test_agent_rejects_image_preparation_with_start_requested():
    from kx_agent import actions
    req = actions.ActionRequest(action='instance.update', params={'instance_id':'test',
        'capsule_id':'candidate', 'prepare_release_images':True, 'prepare_only':False})
    with pytest.raises(Exception, match='requires prepare_only'):
        actions.handle_instance_update(req)
