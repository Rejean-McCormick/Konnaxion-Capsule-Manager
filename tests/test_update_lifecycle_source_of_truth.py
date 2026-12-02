from pathlib import Path
from types import SimpleNamespace
import subprocess

import pytest

from kx_agent import actions
from kx_agent.backups import executor
from kx_agent.instances import secrets
from kx_agent.runtime import compose, migrations
from kx_agent.security import evidence
from kx_shared import paths, konnaxion_constants as constants
from kx_shared.errors import AgentError, SecurityGateBlockingError
from test_runtime_postgres_credential_reconcile_v18 import _prepare_env


@pytest.mark.parametrize('result', ['auth_error', 'missing_marker', 'timeout'])
def test_authentication_failure_never_changes_postgres_role(monkeypatch, tmp_path, result):
    secret = 'valid-source-but-not-accepted-123456789'
    _prepare_env(monkeypatch, tmp_path, postgres_secret=secret,
                 django_secret='stale-1', runtime_secret='stale-2')
    monkeypatch.setattr(migrations, 'build_migration_plan', lambda *a, **k: SimpleNamespace(
        project_name='kx', compose_file=Path('/tmp/docker-compose.runtime.yml')))
    calls = []
    def run(argv, **kwargs):
        calls.append(argv)
        assert 'psql' not in argv
        assert secret not in ' '.join(argv)
        if 'run' in argv:
            if result == 'timeout':
                raise subprocess.TimeoutExpired(argv, 120, output=secret)
            return SimpleNamespace(returncode=int(result == 'auth_error'), stdout=secret, stderr=secret)
        return SimpleNamespace(returncode=0, stdout='', stderr='')
    monkeypatch.setattr(migrations.subprocess, 'run', run)
    with pytest.raises(migrations.MigrationError) as error:
        migrations.reconcile_postgres_credentials('demo-001')
    assert secret not in str(error.value)
    assert any('run' in command for command in calls)
    assert not any('psql' in command for command in calls)


@pytest.fixture
def instance(tmp_path, monkeypatch):
    # Use the real canonical-path producer, not a pathlib.Path test double.
    monkeypatch.setattr(constants, 'KX_INSTANCES_DIR', constants.canonical_path(tmp_path))
    env = tmp_path / 'demo-001' / 'env'; env.mkdir(parents=True)
    state = tmp_path / 'demo-001' / 'state'; state.mkdir()
    assert isinstance(secrets.instance_env_dir('demo-001'), constants.CanonicalPath)
    assert Path(secrets.instance_env_dir('demo-001')) == env
    mirror = state / 'env'; mirror.mkdir()
    (mirror / 'postgres.env').write_bytes(b'OLD MIRROR\n')
    compose_file = state / 'docker-compose.runtime.yml'; compose_file.write_bytes(b'OLD COMPOSE\n')
    gate_file = state / 'security-gate.json'; gate_file.write_bytes(b'OLD GATE\n')
    traefik = state / 'traefik-dynamic.yml'; traefik.write_bytes(b'OLD TRAEFIK\n')
    (env / 'postgres.env').write_text('POSTGRES_PASSWORD=existing-password\n')
    (env / 'django.env').write_text('DJANGO_SECRET_KEY=existing-key\n')
    (env / 'kx.env').write_text('KX_HOST=example.test\nKX_HOST_ALIASES=alt.example.test\n')
    monkeypatch.setattr(paths, 'instance_compose_file', lambda _: compose_file)
    monkeypatch.setattr(paths, 'instance_security_gate_file', lambda _: gate_file)
    monkeypatch.setattr(compose, 'traefik_dynamic_file', lambda _: traefik)
    monkeypatch.setattr(compose, 'read_compose_file', lambda _: {'x-konnaxion': {
        'capsule_id':'old-release','network_profile':'public_vps','exposure_mode':'public'}})
    order = []
    def verify(capsule):
        assert capsule == 'new-release'; order.append('verify'); return True, True, {}
    monkeypatch.setattr(evidence, '_verify_capsule', verify)
    def backup(instance_id, backup_class, *, verify_after_create):
        assert compose_file.read_bytes() == b'OLD COMPOSE\n'
        assert instance_id == 'demo-001' and backup_class == 'pre_update' and verify_after_create
        order.append('backup')
        return SimpleNamespace(verified=True, to_dict=lambda: {'backup_id':'verified-id','verified':True})
    monkeypatch.setattr(executor, 'create_verified_instance_backup', backup)
    def render(req):
        assert req.params['overwrite_env_files'] is False
        assert req.params['host'] == 'example.test' and req.params['network_profile'] == 'public_vps'
        assert req.params['host_aliases'] == ['alt.example.test']
        order.append('render'); compose_file.write_bytes(b'NEW COMPOSE\n')
        (env / 'runtime.env').write_text('new')
        (mirror / 'postgres.env').write_bytes(b'NEW MIRROR\n')
        (mirror / 'runtime.env').write_text('new')
        return actions.ActionResult.succeeded(req)
    monkeypatch.setattr(actions, 'handle_instance_create', render)
    def gate(req):
        order.append('gate'); gate_file.write_bytes(b'NEW GATE\n')
        return actions.ActionResult.succeeded(req, data={'security_status':'PASS','security_evidence_file':str(gate_file)})
    monkeypatch.setattr(actions, 'handle_security_check', gate)
    def start(req):
        order.append('start')
        assert req.require_security_gate and req.params['run_readiness_checks']
        assert req.params['force_recreate_after_image_load'] and not req.params['repair_fresh_schema_drift']
        return actions.ActionResult.succeeded(req, data={'database_authentication':{'django-api':True,'celeryworker':True,'celerybeat':True}})
    monkeypatch.setattr(actions, 'handle_instance_start', start)
    return SimpleNamespace(order=order, compose_file=compose_file, gate_file=gate_file, env=env, mirror=mirror)


def request(**kwargs):
    return actions.ActionRequest(action='instance.update', params={'instance_id':'demo-001','capsule_path':'new-release.kxcap',**kwargs})


def test_update_backs_up_before_render_and_starts_with_readiness(instance):
    outcome = actions.handle_instance_update(request())
    assert instance.order == ['verify','backup','render','gate','start']
    assert outcome.data['update_phase'] == 'completed'
    assert outcome.data['pre_update_backup']['backup_id'] == 'verified-id'


def test_manager_prepare_only_does_not_start(instance):
    outcome = actions.handle_instance_update(request(prepare_only=True))
    assert instance.order == ['verify','backup','render','gate']
    assert outcome.data['update_phase'] == 'prepared'


def test_unverified_capsule_does_not_backup_or_render(instance, monkeypatch):
    monkeypatch.setattr(evidence, '_verify_capsule', lambda _: (False, True, {}))
    with pytest.raises(SecurityGateBlockingError): actions.handle_instance_update(request())
    assert not instance.order


def test_unverified_backup_blocks_render(instance, monkeypatch):
    monkeypatch.setattr(executor, 'create_verified_instance_backup', lambda *a, **k: SimpleNamespace(verified=False))
    with pytest.raises(AgentError): actions.handle_instance_update(request())
    assert instance.order == ['verify']
    assert instance.compose_file.read_bytes() == b'OLD COMPOSE\n'


@pytest.mark.parametrize('params', [{'create_pre_update_backup':False},{'overwrite_env_files':True},{'run_security_gate':False}])
def test_update_cannot_bypass_protection(instance, params):
    with pytest.raises((AgentError, SecurityGateBlockingError)): actions.handle_instance_update(request(**params))
    assert not instance.order


def test_gate_failure_restores_previous_control_files(instance, monkeypatch):
    def failed_gate(req):
        instance.gate_file.write_bytes(b'BLOCKED GATE\n')
        return actions.ActionResult.succeeded(req, data={'security_status':'SKIPPED'})
    monkeypatch.setattr(actions, 'handle_security_check', failed_gate)
    outcome = actions.handle_instance_update(request())
    assert outcome.status == actions.ActionStatus.BLOCKED
    assert outcome.data['configuration_restored']
    assert instance.compose_file.read_bytes() == b'OLD COMPOSE\n'
    assert instance.gate_file.read_bytes() == b'OLD GATE\n'
    assert not (instance.env / 'runtime.env').exists()
    assert (instance.mirror / 'postgres.env').read_bytes() == b'OLD MIRROR\n'
    assert not (instance.mirror / 'runtime.env').exists()
    assert 'start' not in instance.order


def test_failed_start_retains_backup_and_does_not_claim_success(instance, monkeypatch):
    monkeypatch.setattr(actions, 'handle_instance_start', lambda req: actions.ActionResult(
        action=req.action, status=actions.ActionStatus.FAILED, request_id=req.request_id))
    outcome = actions.handle_instance_update(request())
    assert outcome.status == actions.ActionStatus.FAILED
    assert outcome.data['update_phase'] == 'recovery_required'
    assert outcome.data['pre_update_backup']['verified']
    assert instance.compose_file.read_bytes() == b'NEW COMPOSE\n'


def test_dry_run_never_writes(instance):
    req = actions.ActionRequest(action='instance.update',params=request().params,dry_run=True)
    outcome = actions.handle_instance_update(req)
    assert outcome.data['update_phase'] == 'planned' and not instance.order


@pytest.mark.parametrize('failing_service', [None, 'celerybeat'])
def test_start_qualifies_database_from_each_live_service(monkeypatch, failing_service):
    from kx_agent.runtime import docker, healthchecks
    from kx_agent.security import release_admission

    monkeypatch.setattr(actions, 'handle_security_check', lambda req: actions.ActionResult.succeeded(
        req, data={'security_status':'PASS','security_evidence_file':'gate.json'}))
    monkeypatch.setattr(actions, '_load_capsule_image_archives_for_instance', lambda *a, **k: {'ok':True,'loaded_count':0})
    monkeypatch.setattr(release_admission, 'enforce_for_start', lambda *a: None)
    monkeypatch.setattr(migrations, 'run_django_migrations', lambda *a, **k: SimpleNamespace(ok=True, schema_integrity={'ok':True}))
    monkeypatch.setattr(secrets, 'read_instance_env_files', lambda _: {'KX_HOST':'example.test','KX_NETWORK_PROFILE':'local_only'})
    monkeypatch.setattr(healthchecks, 'wait_until_healthy', lambda *a, **k: SimpleNamespace(
        status=healthchecks.HealthStatus.PASS, failure_count=0, to_dict=lambda: {'status':'PASS'}))
    observed = []
    class Runtime:
        config = SimpleNamespace(compose_file=Path('/tmp/docker-compose.runtime.yml'), project_name='kx')
        def validate_available(self): pass
        def up(self, **kwargs): return SimpleNamespace(ok=True, returncode=0)
        def exec(self, service, argv):
            observed.append(service)
            assert argv == ['python','-c',migrations.DATABASE_AUTH_PROBE]
            return SimpleNamespace(ok=service != failing_service,
                stdout=migrations.DATABASE_AUTH_OK if service != failing_service else 'invalid')
    monkeypatch.setattr(docker, 'runtime_for_instance', lambda _: Runtime())
    outcome = actions.handle_instance_start(actions.ActionRequest(
        action='instance.start',params={'instance_id':'demo-001','run_readiness_checks':True}))
    assert observed == ['django-api','celeryworker','celerybeat']
    assert outcome.status == (actions.ActionStatus.FAILED if failing_service else actions.ActionStatus.SUCCEEDED)
    assert outcome.data['database_authentication']['celerybeat'] is (failing_service is None)


def test_staged_manager_update_wire_contract():
    from kx_agent.api import InstanceUpdateRequest
    from kx_manager.ui.agent_execution_client import _AgentHttpExecutionClient
    class Client(_AgentHttpExecutionClient):
        def _post(self, path, payload):
            assert path == '/instances/update'
            return InstanceUpdateRequest.model_validate(payload)
    client = Client(base_url='http://127.0.0.1:21132/v1')
    result = client.update_instance(instance_id='demo-001', capsule_path='new-release.kxcap')
    assert result.prepare_only is True and result.create_pre_update_backup is True
    assert InstanceUpdateRequest(instance_id='demo-001', capsule_path='new-release.kxcap').prepare_only is False


def test_same_release_cannot_replace_recovery_identity(instance):
    req = actions.ActionRequest(action='instance.update', params={'instance_id':'demo-001','capsule_path':'old-release.kxcap'})
    with pytest.raises(AgentError, match='distinct capsule'): actions.handle_instance_update(req)
    assert not instance.order


def test_update_timeout_covers_backup_and_migration(monkeypatch):
    from kx_manager.client import agent_request_timeout_seconds
    from kx_manager.ui.agent_execution_client import _agent_request_timeout_seconds
    monkeypatch.delenv('KX_MANAGER_UPDATE_AGENT_TIMEOUT_SECONDS', raising=False)
    assert agent_request_timeout_seconds('POST','/instances/update',base_timeout_seconds=30) == 7200
    assert _agent_request_timeout_seconds('POST','/instances/update',base_timeout_seconds=30) == 7200


def test_ssh_update_not_replayed_after_lost_response(monkeypatch):
    from kx_manager.ui.agent_execution_client import _AgentHttpExecutionClient
    seen = []
    class Client(_AgentHttpExecutionClient):
        def _ssh_privileged(self, *args, **kwargs):
            seen.append(1)
            return {'ok':False,'returncode':255,'stderr':'connection reset'}
    client = Client(base_url='http://127.0.0.1:8765/v1',droplet_payload={'droplet_host':'example.test'})
    monkeypatch.setenv('KX_MANAGER_SSH_AGENT_ATTEMPTS','3')
    result = client._ssh_agent_request('POST','/instances/update',payload={'instance_id':'demo-001'})
    assert seen == [1] and not result['ok']


@pytest.mark.parametrize('location', ['env', 'mirror'])
def test_update_refuses_symlink_before_backup(instance, tmp_path, location):
    target = tmp_path / 'outside.env'
    target.write_bytes(b'unchanged\n')
    link = getattr(instance, location) / 'runtime.env'
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip('Creating symlinks requires platform support or permissions')
    with pytest.raises(AgentError, match='Unsafe update control-file path'):
        actions.handle_instance_update(request())
    assert instance.order == ['verify']
    assert target.read_bytes() == b'unchanged\n'
    assert link.is_symlink()


@pytest.mark.parametrize('location', ['env', 'mirror'])
def test_update_refuses_directory_before_backup(instance, location):
    (getattr(instance, location) / 'runtime.env').mkdir()
    with pytest.raises(AgentError, match='Unsafe update control-file path'):
        actions.handle_instance_update(request())
    assert instance.order == ['verify']
