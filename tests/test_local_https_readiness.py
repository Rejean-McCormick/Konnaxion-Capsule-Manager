from pathlib import Path
from unittest.mock import Mock, MagicMock

import pytest
import yaml
from kx_agent.runtime import healthchecks as h, compose


@pytest.fixture
def local_config(tmp_path, monkeypatch):
    path = tmp_path / 'compose.yml'
    doc = {'x-konnaxion': {'network_profile': 'local_only', 'exposure_mode': 'private'},
           'services': {'traefik': {'ports': ['127.0.0.1:443:443']}, 'django-api': {}}}
    path.write_text(yaml.safe_dump(doc))
    monkeypatch.setattr(compose, 'assert_under_root', Path)
    return h.RuntimeHealthcheckConfig('demo-001', path, 'konnaxion.local', retries=0, local_loopback=True)


def test_local_profile_https_public_unchanged():
    assert h.readiness_transport('local_only') == {'scheme':'https','local_loopback':True}
    assert h.readiness_transport('public_vps') == {'scheme':'https','local_loopback':False}
    assert h.readiness_transport('private_tunnel') == {'scheme':'http','local_loopback':False}


def test_validate_local_without_dns(local_config, monkeypatch):
    monkeypatch.setattr(h.socket, 'getaddrinfo', Mock(side_effect=AssertionError('DNS used')))
    assert h.validate_local_https_route(local_config.compose_file, local_config.host) == 'konnaxion.local'


@pytest.mark.parametrize('ports', [[], ['443:443'], ['0.0.0.0:443:443'], ['127.0.0.1:80:80'], ['127.0.0.1:443:443','0.0.0.0:80:80']])
def test_reject_noncanonical_binding(local_config, ports):
    doc = yaml.safe_load(local_config.compose_file.read_text()); doc['services']['traefik']['ports'] = ports
    local_config.compose_file.write_text(yaml.safe_dump(doc))
    with pytest.raises(h.HealthcheckError, match='binding_mismatch'):
        h.validate_local_https_route(local_config.compose_file, local_config.host)


@pytest.mark.parametrize('host', ['https://konnaxion.local', 'konnaxion.local:443', 'host/path', 'a\r\nb', '', 'user@host'])
def test_reject_invalid_authority(local_config, host):
    with pytest.raises(h.HealthcheckError, match='hostname'):
        h.validate_local_https_route(local_config.compose_file, host)


def test_reject_public_metadata(local_config):
    doc = yaml.safe_load(local_config.compose_file.read_text()); doc['x-konnaxion']['exposure_mode']='public'
    local_config.compose_file.write_text(yaml.safe_dump(doc))
    with pytest.raises(h.HealthcheckError, match='profile_mismatch'):
        h.validate_local_https_route(local_config.compose_file, local_config.host)


def test_reject_other_published_service(local_config):
    doc = yaml.safe_load(local_config.compose_file.read_text()); doc['services']['django-api']['ports']=['5000:5000']
    local_config.compose_file.write_text(yaml.safe_dump(doc))
    with pytest.raises(h.HealthcheckError, match='binding_mismatch'):
        h.validate_local_https_route(local_config.compose_file, local_config.host)


def test_connection_preserves_sni_and_loopback(monkeypatch):
    raw = Mock(); wrapped = Mock(); connect = Mock(return_value=raw)
    monkeypatch.setattr(h.socket, 'create_connection', connect)
    conn = h._LoopbackHTTPSConnection('konnaxion.local', 443, timeout=4)
    context = Mock(); context.wrap_socket.return_value = wrapped; conn._context = context
    conn.connect()
    connect.assert_called_once_with(('127.0.0.1',443),4)
    context.wrap_socket.assert_called_once_with(raw,server_hostname='konnaxion.local')
    assert conn.sock is wrapped


@pytest.mark.parametrize('status,headers,path,expected', [
    (200,{},'/api/control/worlds/',h.HealthStatus.PASS),
    (302,{'Location':'https://external.example/'},'/',h.HealthStatus.FAIL),
    (302,{'Location':'/login/'},'/api/control/worlds/',h.HealthStatus.FAIL),
    (404,{'Content-Type':'text/plain'},'/api/',h.HealthStatus.FAIL),
    (500,{},'/api/',h.HealthStatus.FAIL),
])
def test_local_probe_response(local_config, monkeypatch, status, headers, path, expected):
    connection = MagicMock(); response=connection.getresponse.return_value.__enter__.return_value
    response.status=status; response.getheaders.return_value=list(headers.items()); response.read.return_value=b'404 page not found'
    factory=Mock(return_value=connection); monkeypatch.setattr(h,'_LoopbackHTTPSConnection',factory)
    monkeypatch.setattr(h,'urlopen',Mock(side_effect=AssertionError('ordinary network probe used')))
    result=h.check_http_route(local_config,path,'django-api',allow_application_client_error=path=='/api/')
    assert result.status==expected
    assert connection.request.call_args.kwargs['headers']['Host']=='konnaxion.local'
    connection.close.assert_called_once()


def test_public_probe_keeps_existing_urlopen(monkeypatch, tmp_path):
    config=h.RuntimeHealthcheckConfig('demo-001',tmp_path/'unused','public.example',verify_tls=True,retries=0)
    opener=MagicMock(); opener.return_value.__enter__.return_value.getcode.return_value=200
    opener.return_value.__enter__.return_value.headers={}
    monkeypatch.setattr(h,'urlopen',opener)
    assert h.check_http_route(config,'/','frontend-next').ok
    assert opener.call_args.args[0].full_url=='https://public.example/'
    assert opener.call_args.kwargs['context'] is None


def test_same_origin_redirect_followed(local_config, monkeypatch):
    first, second = MagicMock(), MagicMock()
    a=first.getresponse.return_value.__enter__.return_value
    a.status=302; a.getheaders.return_value=[('Location','/admin/login/')]
    b=second.getresponse.return_value.__enter__.return_value
    b.status=200; b.getheaders.return_value=[]
    factory=Mock(side_effect=[first,second]); monkeypatch.setattr(h,'_LoopbackHTTPSConnection',factory)
    result=h.check_http_route(local_config,'/admin/','django-api',allow_application_client_error=True)
    assert result.ok
    assert second.request.call_args.args==('GET','/admin/login/')
    assert all(call.args==('konnaxion.local',443) for call in factory.call_args_list)
    first.close.assert_called_once(); second.close.assert_called_once()


def test_redirect_loop_bounded(local_config, monkeypatch):
    conn=MagicMock(); response=conn.getresponse.return_value.__enter__.return_value
    response.status=302; response.getheaders.return_value=[('Location','/')]
    factory=Mock(return_value=conn); monkeypatch.setattr(h,'_LoopbackHTTPSConnection',factory)
    assert not h.check_http_route(local_config,'/','frontend-next').ok
    assert factory.call_count==4
