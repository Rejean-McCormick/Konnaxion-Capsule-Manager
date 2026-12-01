from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from kx_agent.instances import secrets
from kx_agent.runtime import compose

PASSWORD = 'canonical-password:@#%$-12345678901234567890'
STALE = 'stale-password-123456789012345678901234567890'


@pytest.fixture
def legacy(monkeypatch, tmp_path):
    root = tmp_path / 'demo-001'
    env = root / 'env'
    mirror = root / 'state' / 'env'
    monkeypatch.setattr(compose, 'INSTANCES_ROOT', tmp_path)
    monkeypatch.setattr(compose, 'assert_under_root', lambda p, *a, **k: Path(p))
    monkeypatch.setattr(compose, 'ensure_dir', lambda p: Path(p).mkdir(parents=True, exist_ok=True) or Path(p))
    monkeypatch.setattr(secrets, 'instance_env_dir', lambda _: env)
    stale_url = secrets.build_database_url(user='konnaxion', password=STALE, host='postgres', port=5432, database='konnaxion')
    secrets.write_env_file_atomic(env / 'postgres.env', {'POSTGRES_PASSWORD': PASSWORD, 'POSTGRES_USER': 'konnaxion', 'POSTGRES_DB': 'konnaxion', 'DATABASE_URL': stale_url})
    secrets.write_env_file_atomic(env / 'django.env', {'DJANGO_SECRET_KEY': 'k'*64, 'DATABASE_URL': stale_url, 'CUSTOM_SETTING': 'keep'})
    secrets.write_env_file_atomic(env / 'runtime.env', {'POSTGRES_PASSWORD': STALE, 'DATABASE_URL': stale_url})
    secrets.write_env_file_atomic(mirror / 'postgres.env', {'POSTGRES_PASSWORD': STALE})
    return env


def test_canonical_postgres_wins_over_runtime_and_mirror(legacy):
    values = secrets.read_existing_instance_env_values('demo-001', legacy)
    assert values['POSTGRES_PASSWORD'] == PASSWORD


def test_fallback_repairs_legacy_url_without_rotating_password(legacy):
    opts = compose.ComposeRenderOptions(instance_id='demo-001', host='konnaxion.local')
    assert compose._write_minimal_instance_env_files(opts)['ok']
    pg = secrets.read_env_file(legacy / 'postgres.env')
    dj = secrets.read_env_file(legacy / 'django.env')
    rt = secrets.read_env_file(legacy / 'runtime.env')
    assert pg['POSTGRES_PASSWORD'] == PASSWORD
    assert 'DATABASE_URL' not in pg
    assert unquote(urlsplit(dj['DATABASE_URL']).password) == PASSWORD
    assert rt['DATABASE_URL'] == dj['DATABASE_URL']
    assert rt['POSTGRES_PASSWORD'] == PASSWORD
    assert dj['CUSTOM_SETTING'] == 'keep'
    assert compose._write_minimal_instance_env_files(opts)['ok']
    assert secrets.read_env_file(legacy / 'postgres.env') == pg


def test_actual_files_not_aggregate_validated(legacy):
    result = compose.validate_instance_env_for_security_gate('demo-001')
    assert not result['ok']
    assert 'DATABASE_URL' in result['invalid_keys']


def test_healthcheck_has_sql_readiness():
    assert 'SELECT 1' in ' '.join(compose.django_socket_healthcheck()['test'])


def test_primary_writer_keeps_canonical_password_and_removes_legacy_url(legacy):
    policy = secrets.SecretGenerationPolicy(instance_id='demo-001', host='konnaxion.local', overwrite_existing=True)
    secrets.write_instance_secret_env_files(policy, env_dir=legacy)
    pg = secrets.read_env_file(legacy / 'postgres.env')
    dj = secrets.read_env_file(legacy / 'django.env')
    assert pg['POSTGRES_PASSWORD'] == PASSWORD
    assert 'DATABASE_URL' not in pg
    assert unquote(urlsplit(dj['DATABASE_URL']).password) == PASSWORD
    assert dj['CUSTOM_SETTING'] == 'keep'
    assert compose.validate_instance_env_for_security_gate('demo-001')['ok']


def test_missing_canonical_password_fails_without_writes(legacy):
    (legacy / 'postgres.env').unlink()
    before = {p.name: p.read_bytes() for p in legacy.iterdir()}
    opts = compose.ComposeRenderOptions(instance_id='demo-001', host='konnaxion.local')
    with pytest.raises(secrets.ValidationError):
        compose._write_minimal_instance_env_files(opts)
    assert {p.name: p.read_bytes() for p in legacy.iterdir()} == before


def test_healthcheck_executes_query_and_fails_on_auth_error(monkeypatch):
    import socket
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace

    monkeypatch.setattr(socket, 'create_connection', lambda *a: nullcontext())
    calls = []
    cursor = SimpleNamespace(execute=lambda query: calls.append(query), fetchone=lambda: (1,))
    monkeypatch.setitem(sys.modules, 'django', SimpleNamespace(setup=lambda: None))
    db = SimpleNamespace(connection=SimpleNamespace(cursor=lambda: nullcontext(cursor)))
    monkeypatch.setitem(sys.modules, 'django.db', db)
    probe = compose.django_socket_healthcheck()['test'][-1]
    exec(probe, {})
    assert calls == ['SELECT 1']
    def fail():
        raise RuntimeError('authentication failed')
    db.connection.cursor = fail
    with pytest.raises(SystemExit) as exc:
        exec(probe, {})
    assert exc.value.code == 1
