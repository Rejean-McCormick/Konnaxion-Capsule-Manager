"""Exercise real settings and admission, including a non-default runtime root."""
import os
from pathlib import Path
import subprocess
import sys

import pytest
from kx_agent import actions, config
from kx_agent.security import release_admission
from test_update_lifecycle_source_of_truth import instance, request


def test_real_settings_and_admission_in_fresh_process(tmp_path):
    root = tmp_path / 'custom runtime'
    env = {k: v for k, v in os.environ.items() if not k.startswith('KX_')}
    env['KX_ROOT'] = str(root)
    env['KX_RUNTIME_ROOT'] = str(root)
    script = '''
from pathlib import Path
from kx_agent.config import AgentConfig, get_agent_config
from kx_agent.security.release_admission import admission_required
from kx_shared.konnaxion_constants import KX_ROOT, CanonicalPath
assert isinstance(KX_ROOT, CanonicalPath)
c = get_agent_config()
for name, suffix in [('KX_BACKUP_ROOT', 'backups'), ('KX_AGENT_DIR', 'agent'),
                     ('KX_CAPSULES_DIR', 'capsules'), ('KX_INSTANCES_DIR', 'instances')]:
    value = getattr(c, name)
    assert isinstance(value, Path), name
    assert value == Path(KX_ROOT) / suffix, name
for name in ('instance_root','instance_env_dir','instance_state_dir','compose_file','backup_root'):
    assert isinstance(getattr(c, name), Path), name
assert admission_required('demo-001') is False
assert AgentConfig(KX_BACKUP_ROOT=str(Path(KX_ROOT) / 'override')).KX_BACKUP_ROOT == Path(KX_ROOT) / 'override'
print('CONFIG_AND_ADMISSION_OK')
'''
    completed = subprocess.run([sys.executable, '-c', script], env=env, capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stderr
    assert 'CONFIG_AND_ADMISSION_OK' in completed.stdout
    assert not root.exists()


@pytest.mark.parametrize('mode,profile,required', [('', 'local_only', False), ('enforce','local_only',True), ('','public_vps',True), ('','public_temporary',True)])
def test_real_config_preserves_admission_policy(monkeypatch, mode, profile, required):
    monkeypatch.setenv('KX_RELEASE_ACTIVATION_MODE', mode)
    monkeypatch.setenv('KX_NETWORK_PROFILE', 'local_only')
    monkeypatch.setenv('KX_EXPOSURE_MODE', 'private')
    monkeypatch.setenv('KX_PUBLIC_MODE_ENABLED', 'false')
    monkeypatch.setattr('kx_agent.instances.secrets.read_instance_env_files',lambda _: {'KX_NETWORK_PROFILE':profile})
    config.get_agent_config.cache_clear()
    try:
        assert release_admission.admission_required('demo-001') is required
    finally:
        config.get_agent_config.cache_clear()


def test_config_failure_before_backup_or_render(instance, monkeypatch):
    secret = 'not-for-api-output'
    def broken():
        raise ValueError(secret)
    monkeypatch.setattr(config, 'get_agent_config', broken)
    outcome = actions.handle_instance_update(request())
    assert outcome.data['update_phase'] == 'preflight_failed'
    assert outcome.data['failure']['stage'] == 'agent_config'
    assert outcome.data['failure']['exception_type'] == 'ValueError'
    assert secret not in str(outcome.data)
    assert instance.order == []
    assert instance.compose_file.read_bytes() == b'OLD COMPOSE\n'


@pytest.mark.parametrize('message,stage', [('Instance start failed while loading capsule images.', 'image_load'), ('Instance start failed while recreating containers.', 'compose_down'), ('Instance start failed during database migrations.', 'migrations'), ('Instance started but application readiness checks failed: detail-secret.', 'readiness'), ('Instance started but application database authentication failed.', 'database_authentication')])
def test_failed_start_reports_safe_stage_and_retains_backup(instance, monkeypatch, message, stage):
    monkeypatch.setattr(actions, 'handle_instance_start', lambda req: actions.ActionResult(
        action=req.action, status=actions.ActionStatus.FAILED, request_id=req.request_id,
        message=message, data={'stdout':'detail-secret'}, error={'detail':'detail-secret'}))
    outcome = actions.handle_instance_update(request())
    assert outcome.data['update_phase'] == 'recovery_required'
    assert outcome.data['failure']['stage'] == stage
    assert outcome.data['pre_update_backup']['verified']
    assert 'detail-secret' not in str(outcome.data)


def test_exception_reports_type_not_secret(instance, monkeypatch):
    def broken(req):
        raise RuntimeError('postgres://user:secret-password@postgres/db')
    monkeypatch.setattr(actions, 'handle_instance_start', broken)
    outcome = actions.handle_instance_update(request())
    assert outcome.data['update_phase'] == 'recovery_required'
    assert outcome.data['failure']['exception_type'] == 'RuntimeError'
    assert 'secret-password' not in str(outcome.data)
