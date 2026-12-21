"""Measure a PREPARED offline candidate; never prepare, load, start or admit it.

Local operator CLI only. All paths and keys come from the Agent-owned policy.
The final PEP is unchanged and must still measure and authorize activation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import stat
import tempfile


PURPOSE = "konnaxiondiag-capsule-security-gate"
SCHEMA = "kx.offline-preactivation-gate.v1"
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
CHECKS = {
    "capsule_signature", "image_checksums", "manifest_schema",
    "secrets_present", "secrets_not_default", "firewall_enabled",
    "dangerous_ports_blocked", "postgres_not_public", "redis_not_public",
    "docker_socket_not_mounted", "no_privileged_containers", "no_host_network",
    "allowed_images_only", "admin_surface_private", "backup_configured",
}


def _protected(path, *, kind="file", private=False):
    """Reject linked/untrusted/writable-by-others ancestors and final object."""
    p = Path(path)
    if os.name != "posix" or not p.is_absolute() or ".." in p.parts:
        raise RuntimeError("Preactivation requires an absolute Linux trusted path")
    owners = {0, os.geteuid()}
    for entry in (p, *p.parents):
        info = entry.lstat()
        if stat.S_ISLNK(info.st_mode) or info.st_uid not in owners or info.st_mode & 0o022:
            raise RuntimeError("Unprotected preactivation path: " + str(entry))
        if entry != p and not stat.S_ISDIR(info.st_mode):
            raise RuntimeError("Non-directory trusted path parent")
    mode = p.lstat().st_mode
    if kind == "file" and not stat.S_ISREG(mode):
        raise RuntimeError("Expected trusted regular file")
    if kind == "directory" and not stat.S_ISDIR(mode):
        raise RuntimeError("Expected trusted directory")
    if private and mode & 0o077:
        raise RuntimeError("Private gate signing key is accessible to others")
    return p


def _payload(instance_id, capsule_id, kind, identity, checks, *, now=None):
    """Internal assembly of an already measured Gate; not a signing API."""
    if kind not in {"docker-id", "config-digest"}:
        raise RuntimeError("Unknown immutable identity kind")
    if (
        not DIGEST.fullmatch(str(identity.get("capsule_digest", "")))
        or identity.get("capsule_digests") != [identity["capsule_digest"]]
    ):
        raise RuntimeError("Missing measured manifest identity")
    images = identity.get("image_digests")
    if not isinstance(images, list) or not images or any(
        not isinstance(i, str) or not DIGEST.fullmatch(i) for i in images
    ) or sorted(set(images)) != images:
        raise RuntimeError("Missing or ambiguous measured image identities")
    if (
        len(checks) != len(CHECKS)
        or {r["check"] for r in checks} != CHECKS
        or any(r["status"] != "PASS" for r in checks)
    ):
        raise RuntimeError("Preactivation Gate requires every canonical check PASS")
    now = now or datetime.now(timezone.utc)
    return {
        "schema": SCHEMA,
        "status": "PASS",
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(minutes=15)).isoformat(),
        "subject": {
            "stage": "preactivation",
            "instance_id": instance_id,
            "capsule_id": capsule_id,
            "image_identity_kind": kind,
            "manifest_digest": identity["capsule_digest"],
            "image_digests": images,
            "release_identity": identity,
        },
        "results": checks,
    }


def _key_fingerprint(key):
    from cryptography.hazmat.primitives import serialization
    import hashlib
    return hashlib.sha256(key.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )).hexdigest()


def _signing_key(policy, capsule_public):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    key_path = _protected(policy["preactivation_signing_key_file"], private=True)
    key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise RuntimeError("Gate key must be Ed25519")
    gate_fp = _key_fingerprint(key.public_key())
    authorities = policy.get("trusted_public_keys")
    if not isinstance(authorities, list) or not authorities:
        raise RuntimeError("Release authority public keys must be provisioned separately")
    for path in [capsule_public, *authorities]:
        other = serialization.load_pem_public_key(_protected(path).read_bytes())
        if not isinstance(other, Ed25519PublicKey) or _key_fingerprint(other) == gate_fp:
            raise RuntimeError("Gate, capsule and release keys must be separate")
    return key_path


def _atomic_write(path, value):
    # Each pair member is atomic. A torn pair is rejected cryptographically by S09.
    if path.exists() or path.is_symlink():
        _protected(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".gate-", delete=False) as fp:
        tmp = Path(fp.name)
        try:
            json.dump(value, fp, ensure_ascii=False, sort_keys=True, indent=2)
            fp.write("\n")
            fp.flush()
            os.fsync(fp.fileno())
            os.fchmod(fp.fileno(), 0o640)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def produce(instance_id):
    from kx_agent.security import release_admission as adm, evidence, gate
    from kx_agent.runtime import compose
    from kx_agent.runtime.docker import runtime_for_instance
    from kx_shared.paths import validate_safe_id
    from kx_shared.konnaxion_constants import KX_ROOT
    from diagcore.signing import sign_evidence
    import yaml

    validate_safe_id(instance_id, field_name="instance_id")
    # Defense in depth; deployment must verify the ENTIRE Agent tree before execution.
    for module in (adm, evidence, gate, compose):
        _protected(Path(module.__file__).absolute())
    _protected(Path(__file__).absolute())
    _protected(adm._trusted_policy_file(instance_id))
    policy = adm._policy(instance_id)
    if policy.get("image_reference_mode") != "capsule-image-id-v1":
        raise RuntimeError("Preactivation is only for the explicit offline policy")
    cid = validate_safe_id(policy["capsule_id"], field_name="capsule_id")
    kind = policy["image_identity_kind"]
    root = adm._offline_root(policy)
    _protected(root, kind="directory")
    release_path = _protected(adm._trusted_path(root, policy["release_set"]))
    selected = adm._read_json(release_path)
    manifest_path = _protected(adm._trusted_path(root, policy["capsule_manifest"]))
    images_path = _protected(adm._trusted_path(root, policy["capsule_images"]))
    for rows in selected["component_files"].values():
        for row in rows:
            _protected(adm._in_root(root, row["path"]))
    capsule_public = _protected(policy["capsule_public_key_file"])
    if capsule_public != _protected(evidence._public_key_file()):
        raise RuntimeError("Agent capsule verifier key differs from policy")
    key_path = _signing_key(policy, capsule_public)
    output = _protected(Path(KX_ROOT) / "agent" / "preactivation" / instance_id / cid,
                        kind="directory")
    runtime = runtime_for_instance(instance_id)
    runtime.validate_available()
    # _measure_identity hashes actual source/components and inspects loaded image IDs.
    # It intentionally does not call the release authorization verifier.
    identity = adm._measure_identity(root, policy, selected, runtime)

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("capsule_id") != cid or any(
        not manifest.get(field) for field in gate.REQUIRED_MANIFEST_FIELDS
    ):
        raise RuntimeError("Measured candidate manifest invalid")
    metadata = yaml.safe_load(images_path.read_text(encoding="utf-8"))
    expected = {}
    for row in metadata["images"]:
        if row["service"] in expected:
            raise RuntimeError("Duplicate image service")
        expected[row["service"]] = adm._offline_image_ref(policy, row)
    raw_file = Path(runtime.config.compose_file)
    raw_compose = compose.read_compose_file(raw_file)
    draft_digest = adm._hash_file(release_path)
    raw_digest = adm._hash_file(raw_file)

    def effective():
        result = runtime._compose_args(["config", "--format", "json"])
        if not result.ok:
            raise RuntimeError("Effective Compose rendering failed")
        config = json.loads(result.stdout)
        services = config.get("services", {})
        if set(services) != set(expected) or any(
            not isinstance(spec, dict)
            or "build" in spec or spec.get("image") != expected[name]
            or spec.get("pull_policy") != "never"
            for name, spec in services.items()
        ):
            raise RuntimeError("Effective Compose differs from measured offline identities")
        return config

    if (raw_compose.get("x-konnaxion") or {}).get("capsule_id") != cid:
        raise RuntimeError("Prepared Compose does not select the policy candidate")
    config = effective()
    config_digest = adm._hash_json(config)
    inputs = compose.security_context_inputs(
        instance_id=instance_id, compose=config, compose_file=raw_file, capsule_id=cid)
    env = inputs["env"]
    if any(not env.get(k) for k in gate.REQUIRED_SECRET_KEYS):
        raise RuntimeError("Required prepared instance secrets missing")
    facts = evidence.collect_runtime_security_evidence(
        instance_id=instance_id, capsule_id=cid, compose=config, manifest=manifest, env=env)
    context = gate.context_from_compose(
        instance_id=instance_id, compose=config, manifest=manifest, env=env,
        capsule_signature_verified=facts.capsule_signature_verified,
        image_checksums_verified=facts.image_checksums_verified,
        firewall_enabled=facts.firewall_enabled, backup_configured=facts.backup_configured,
        admin_surface_private=facts.admin_surface_private, postgres_public=facts.postgres_public,
        redis_public=facts.redis_public, allowed_images=expected.values(),
        policy=gate.SecurityGatePolicy(),
    )
    report = gate.run_security_gate(context)
    checks = [{"check": r.check.value, "status": r.status.value, "blocking": bool(r.blocking)}
              for r in report.results]
    if (
        adm._measure_identity(root, policy, selected, runtime) != identity
        or adm._hash_file(release_path) != draft_digest
        or adm._hash_file(raw_file) != raw_digest
        or adm._hash_json(effective()) != config_digest
        or adm._policy(instance_id) != policy
    ):
        raise RuntimeError("Prepared subject changed during measurement")
    payload = _payload(instance_id, cid, kind, identity, checks)
    signature = sign_evidence(payload, key_path, purpose=PURPOSE)
    _atomic_write(output / "security-gate.json", payload)
    _atomic_write(output / "security-gate.sig", signature)
    return {"status": "measured-not-admitted", "capsule_id": cid,
            "evidence": str(output / "security-gate.json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance_id")
    args = parser.parse_args()
    print(json.dumps(produce(args.instance_id), indent=2))


if __name__ == "__main__":
    main()
