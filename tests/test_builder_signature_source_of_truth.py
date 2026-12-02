"""Real Ed25519 regression tests, using small local archives and no Docker."""
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kx_builder import main, package
from kx_builder.signature import sign_capsule_root
from kx_builder.verify import verify_capsule_file
from test_capsule_verify import capsule_root, _write_tar_capsule

CAPSULE_ID = "konnaxion-v14-demo-2026.12.01"


@pytest.fixture
def signed(capsule_root, tmp_path):
    key = Ed25519PrivateKey.generate()
    private = tmp_path / 'private.pem'
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    public = tmp_path / 'public.pem'
    public.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    manifest = capsule_root / "manifest.yaml"
    manifest.write_text(manifest.read_text().replace("konnaxion-v14-demo-2026.04.30", CAPSULE_ID).replace("2026.04.30-demo.1", "2026.12.01-demo.2") + "created_at: 2026-04-30T00:00:00Z\n", encoding="utf-8")
    package._write_artifact_descriptor_file(capsule_root, capsule_root, app_version="v14")
    from kx_agent.capsules.checksums import write_checksums_file
    write_checksums_file(capsule_root)
    sign_capsule_root(capsule_root, key)
    archive = _write_tar_capsule(capsule_root, tmp_path / f'{CAPSULE_ID}.kxcap')
    return capsule_root, archive, private, public


def test_cli_strict_valid(signed):
    _, archive, _, public = signed
    result = main.verify_capsule(archive, strict=True, public_key_file=public, require_signature_verifier=True)
    assert result.ok, (result.errors, result.warnings)
    assert main.run(['capsule', 'verify', str(archive), '--strict', '--public-key-file', str(public), '--require-signature-verifier']) == 0


def test_missing_key_fails_closed(signed):
    _, archive, _, _ = signed
    result = verify_capsule_file(archive, strict=True)
    assert not result['ok']
    assert any(e['code'] == 'signature_verifier_missing' for e in result['errors'])


@pytest.mark.parametrize('kind', ['wrong_key', 'malformed_key', 'signature', 'manifest', 'checksums', 'placeholder'])
def test_invalid_signature_rejected(signed, kind):
    root, archive, _, public = signed
    if kind == 'wrong_key':
        public.write_bytes(Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    elif kind == 'malformed_key':
        public.write_bytes(b'not a key')
    elif kind == 'signature':
        p = root / 'signature.sig'
        envelope = json.loads(p.read_text())
        import base64
        sig = bytearray(base64.b64decode(envelope['signature_base64']))
        sig[0] ^= 1
        envelope['signature_base64'] = base64.b64encode(sig).decode()
        p.write_text(json.dumps(envelope))
    elif kind == 'placeholder':
        (root / 'signature.sig').write_text('placeholder')
    else:
        p = root / ('manifest.yaml' if kind == 'manifest' else 'checksums.txt')
        p.write_bytes(p.read_bytes() + b'\n')
    _write_tar_capsule(root, archive)
    result = verify_capsule_file(archive, strict=True, public_key=public.read_bytes())
    assert not result['ok']
    assert any(e['code'] == 'signature_invalid' for e in result['errors']), result['errors']


def test_packaged_verifier_checks_signature(signed):
    _, archive, _, public = signed
    assert package._verify_packaged_capsule(archive, public_key=public.read_bytes(), require_signature_verifier=True)['ok']
    assert not package._verify_packaged_capsule(archive, public_key=b'wrong', require_signature_verifier=True)['ok']


def test_required_build_cannot_skip_verification(signed, tmp_path):
    root, _, private, _ = signed
    with pytest.raises(package.PackageError, match='cannot be disabled'):
        package.build_package(source_dir=root, output=tmp_path / 'other.kxcap', capsule_id=CAPSULE_ID, capsule_version='2026.04.30-demo.1', profile='local_only', signing_key_file=private, require_real_signature=True, verify=False)


def test_signed_build_checks_explicit_public_key(signed, tmp_path, monkeypatch):
    root, archive, private, public = signed
    # Isolate the post-package contract from unrelated OCI fixture validation.
    from types import SimpleNamespace
    from datetime import datetime, UTC
    monkeypatch.setattr(package, 'validate_required_image_archives', lambda *_: [])
    monkeypatch.setattr(package, 'package_capsule', lambda *a, **kw: SimpleNamespace(capsule_file=archive, size_bytes=archive.stat().st_size, sha256='test', compression=SimpleNamespace(value='tar'), created_at=datetime.now(UTC)))
    args = dict(source_dir=root, output=tmp_path / 'other.kxcap', capsule_id=CAPSULE_ID, capsule_version='2026.04.30-demo.1', profile='local_only', signing_key_file=private, require_real_signature=True)
    assert package.build_package(**args, public_key_file=public)['ok']
    assert package.build_package(**args)['ok']
    public.write_bytes(Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    assert not package.build_package(**args, public_key_file=public)['ok']
