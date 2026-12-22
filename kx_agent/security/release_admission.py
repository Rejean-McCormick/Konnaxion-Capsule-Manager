"""Agent-owned, fail-closed ReleaseSet admission for the Linux/Docker VPS profile.

Trust boundary: a signed ReleaseSet selects what must be measured, but never
supplies the measurement. The Agent hashes actual files and inspects immutable
Docker images before calling KonnaxionDiag's strict Ed25519 PEP. No remote calls
or database writes occur in this module.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any

from kx_shared.errors import SecurityGateBlockingError

_HEX = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IMMUTABLE_IMAGE = re.compile(r"[^\s@]+@sha256:[0-9a-f]{64}\Z")
_INSTANCE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}\Z")
_COMPONENTS = ("runtime_pack", "policy_bundle", "infra_manifest", "sbom", "provenance")
_POLICY_DIR = Path("/etc/konnaxion/release-admission")


def _deny(message: str) -> None:
    raise SecurityGateBlockingError("Release admission denied: " + message, {"reason": "release_admission_denied"})


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _hash_json(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_json_bytes(value)).hexdigest()


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 4 * 1024 * 1024:
        _deny("required JSON file is missing, linked or oversized")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _deny("required JSON file cannot be decoded")
    if not isinstance(value, dict):
        _deny("required JSON document is not an object")
    return value


def _in_root(root: Path, raw: str) -> Path:
    """Resolve selection inside a trusted deployment root; reject linked paths."""
    if not isinstance(raw, str) or not raw or Path(raw).is_absolute():
        _deny("an admission component path is not relative")
    candidate = root / raw
    try:
        relative = candidate.relative_to(root)
    except ValueError:
        _deny("admission path is outside deployment root")
    if ".." in relative.parts or "." in relative.parts:
        _deny("admission component contains traversal")
    here = root
    for part in relative.parts:
        here = here / part
        if here.is_symlink():
            _deny("symlink in admission component")
    resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(root.resolve(strict=True)) or not resolved.is_file():
        _deny("component does not exist inside deployment root")
    return resolved


def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=20,
                                check=False, shell=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        _deny("could not independently measure source Git identity")
    if result.returncode:
        _deny("could not independently measure source Git identity")
    return result.stdout.strip()


def _trusted_policy_file(instance_id: str) -> Path:
    if not _INSTANCE.fullmatch(instance_id):
        _deny("invalid instance identifier")
    return _POLICY_DIR / (instance_id + ".json")


def _policy(instance_id: str) -> dict[str, Any]:
    path = _trusted_policy_file(instance_id)
    if os.name != "nt":
        # The admission configuration is an Agent/host responsibility, never
        # writable by application containers or callers.
        for protected in (path.parent, path):
            if not protected.exists() or protected.is_symlink():
                _deny("Agent-owned release admission policy is missing or linked")
            st = protected.stat()
            if st.st_mode & 0o022:
                _deny("Agent-owned admission policy is group/other writable")
            if st.st_uid not in {0, os.geteuid()}:
                _deny("Agent-owned admission policy has an untrusted owner")
    doc = _read_json(path)
    if doc.get("schema") != "koa.agent.release-admission.v1" or doc.get("instance_id") != instance_id:
        _deny("Agent-owned admission policy or instance binding is invalid")
    if not str(doc.get("policy_version") or "").strip():
        _deny("expected release policy version missing")
    from kx_agent.security.policy_v69 import DEVELOPMENT, validate_policy_profile
    if doc.get("policy_version") == DEVELOPMENT and os.name != "nt":
        if any(p.stat().st_uid != 0 for p in (path.parent, path)):
            _deny("development approval requires root-owned policy and directory")
    try:
        validate_policy_profile(doc)
    except ValueError as exc:
        _deny(str(exc))
    return doc


def _trusted_path(root: Path, rel: Any) -> Path:
    if not isinstance(rel, str):
        _deny("invalid admission document path")
    return _in_root(root, rel)


def _measure_components(root: Path, release_set: dict[str, Any]) -> dict[str, str]:
    selection = release_set.get("component_files")
    if not isinstance(selection, dict):
        _deny("signed component file inventory is missing")
    measurements: dict[str, str] = {}
    for name in _COMPONENTS:
        rows = selection.get(name)
        if not isinstance(rows, list) or not rows:
            _deny("missing required component file selection: " + name)
        actual = []
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("path"), str):
                _deny("malformed component selection")
            actual.append({"path": row["path"], "digest": _hash_file(_in_root(root, row["path"]))})
        actual.sort(key=lambda value: value["path"])
        if actual != rows:  # reject tampering, duplicate/unsorted rows, drift
            _deny("component bytes differ from signed inventory: " + name)
        measurements[name] = _hash_json(actual)
    return measurements


def _measure_images(runtime: Any) -> list[str]:
    # Config is rendered by Docker Compose, not taken from Manager-supplied JSON.
    result = runtime._compose_args(["config", "--format", "json"])
    if not result.ok:
        _deny("Docker Compose config cannot be rendered as JSON")
    try:
        services = json.loads(result.stdout)["services"]
    except (ValueError, TypeError, KeyError):
        _deny("invalid Docker Compose service inventory")
    if not isinstance(services, dict) or not services:
        _deny("Docker Compose services are missing")
    image_ids: set[str] = set()
    for name, entry in sorted(services.items()):
        if not isinstance(entry, dict) or "build" in entry:
            _deny("build operations are forbidden in an admitted Compose deployment")
        image_ref = entry.get("image")
        if not isinstance(image_ref, str) or not _IMMUTABLE_IMAGE.fullmatch(image_ref):
            _deny("a Compose image is not pinned by an immutable registry digest")
        info = runtime.image_inspect(image_ref)
        if not isinstance(info.image_id, str) or not _HEX.fullmatch(info.image_id):
            _deny("Docker image does not have a valid immutable image ID")
        if image_ref not in info.repo_digests:
            _deny("Docker image does not match the pinned registry digest")
        image_ids.add(info.image_id)
    return sorted(image_ids)




def _offline_root(policy):
    root = Path(str(policy.get("deployment_root") or ""))

    if not root.is_absolute() or not root.is_dir() or root.is_symlink():
        _deny("Invalid offline deployment root")

    return root.resolve(strict=True)


def _offline_inventory(root, policy, release_set, capsule_id):
    import yaml
    from kx_shared.paths import capsule_extract_dir

    if (
        not isinstance(capsule_id, str)
        or capsule_id != policy.get("capsule_id")
    ):
        _deny("Offline capsule differs from Agent policy")

    imported = Path(capsule_extract_dir(capsule_id))

    if not imported.is_dir() or imported.is_symlink():
        _deny("Imported offline capsule missing or linked")

    relative = policy.get("capsule_images")

    staged_metadata = _trusted_path(root, relative)
    staged_manifest = _trusted_path(
        root, policy.get("capsule_manifest")
    )

    metadata = _in_root(imported, "images.yaml")
    manifest = _in_root(imported, "manifest.yaml")

    metadata_digest = _hash_file(metadata)

    if (
        _hash_file(staged_metadata) != metadata_digest
        or _hash_file(staged_manifest) != _hash_file(manifest)
    ):
        _deny("Imported capsule differs from qualified artifacts")

    components = release_set.get("component_files")

    rows = (
        components.get("runtime_pack")
        if isinstance(components, dict) else None
    )

    if not isinstance(rows, list) or not any(
        isinstance(row, dict)
        and row.get("path") == relative
        and row.get("digest") == metadata_digest
        for row in rows
    ):
        _deny("Offline images metadata not bound to signed runtime pack")

    try:
        if metadata.stat().st_size > 4 * 1024 * 1024:
            _deny("Oversized offline image metadata")

        doc = yaml.safe_load(
            metadata.read_text(encoding="utf-8")
        )

    except (OSError, ValueError, yaml.YAMLError):
        _deny("Invalid offline image metadata")

    if (
        not isinstance(doc, dict)
        or doc.get("schema_version") != "kx-images/v1"
    ):
        _deny("Invalid offline image metadata schema")

    entries = doc.get("images")

    if not isinstance(entries, list) or not entries:
        _deny("Missing offline image inventory")

    return metadata, entries


def _offline_image_ref(policy, row):
    kind = policy.get("image_identity_kind")
    image_id = row.get("image_id")
    config_id = row.get("image_config_digest")

    if (
        not isinstance(image_id, str)
        or not _HEX.fullmatch(image_id)
        or not isinstance(config_id, str)
        or not _HEX.fullmatch(config_id)
    ):
        _deny("Offline image identity metadata missing or invalid")

    if kind == "docker-id":
        return image_id

    if kind == "config-digest":
        return config_id

    _deny("Agent must select explicit offline image identity kind")


def _existing_image_policy(instance_id):
    path = _trusted_policy_file(instance_id)

    if not path.exists() and not path.is_symlink():
        return None

    return _policy(instance_id)


def offline_render_image_map(instance_id, capsule_id):
    """Render candidate references; never authorize activation."""

    policy = _existing_image_policy(instance_id)

    if policy is None:
        return None

    mode = policy.get(
        "image_reference_mode", "registry-digest-v1"
    )

    if mode == "registry-digest-v1":
        return None

    if mode != "capsule-image-id-v1":
        _deny("Unsupported Agent-owned image reference mode")

    root = _offline_root(policy)

    release_set = _read_json(
        _trusted_path(root, policy.get("release_set"))
    )

    _, entries = _offline_inventory(
        root, policy, release_set, capsule_id
    )

    result = {}

    for row in entries:
        service = row.get("service") if isinstance(row, dict) else None

        if (
            not isinstance(service, str)
            or not service
            or service in result
        ):
            _deny("Duplicate or invalid offline service")

        result[service] = _offline_image_ref(policy, row)

    return result


def verify_offline_loaded_capsule(instance_id, image_load):
    policy = _existing_image_policy(instance_id)

    if (
        policy is None
        or policy.get("image_reference_mode") != "capsule-image-id-v1"
    ):
        return

    if (
        image_load.get("capsule_id") != policy.get("capsule_id")
        or image_load.get("skipped")
        or type(image_load.get("loaded_count")) is not int
        or image_load["loaded_count"] <= 0
    ):
        _deny("Loaded capsule differs from Agent-selected offline release")


def _measure_offline_images(root, policy, release_set, runtime):
    from kx_shared.offline_images import docker_archive_image_id
    from kx_agent.runtime.compose import read_compose_file

    compose = read_compose_file(
        Path(runtime.config.compose_file)
    )

    extension = (
        compose.get("x-konnaxion")
        if isinstance(compose, dict) else None
    )

    capsule_id = (
        extension.get("capsule_id")
        if isinstance(extension, dict) else None
    )

    metadata, entries = _offline_inventory(
        root, policy, release_set, capsule_id
    )

    expected = {}

    for row in entries:
        if not isinstance(row, dict):
            _deny("Invalid image inventory entry")

        service = row.get("service")
        tag = row.get("image")
        image_id = row.get("image_id")
        rel = row.get("archive_path")

        if (
            not isinstance(service, str)
            or not service
            or service in expected
            or not isinstance(tag, str)
            or not tag
            or not isinstance(image_id, str)
            or not _HEX.fullmatch(image_id)
            or not isinstance(rel, str)
            or not rel.startswith("images/")
            or rel != "images/" + str(row.get("archive", ""))
        ):
            _deny("Incomplete or unsafe offline image entry")

        archive = _in_root(metadata.parent, rel)

        if (
            type(row.get("size_bytes")) is not int
            or archive.stat().st_size != row["size_bytes"]
            or _hash_file(archive) !=
               "sha256:" + str(row.get("sha256", ""))
        ):
            _deny("Offline image archive checksum mismatch")

        try:
            actual = docker_archive_image_id(archive, tag, image_id)
            config_id = docker_archive_image_id(archive, tag)
            if config_id != row.get("image_config_digest"):
                _deny("Offline image config digest mismatch")
        except Exception:
            _deny("Cannot measure offline archive identity")

        if actual != image_id:
            _deny("Archive identity differs from signed metadata")

        expected[service] = _offline_image_ref(policy, row)

    rendered = runtime._compose_args(
        ["config", "--format", "json"]
    )

    if not rendered.ok:
        _deny("Cannot render effective Docker Compose")

    try:
        services = json.loads(rendered.stdout)["services"]
    except (ValueError, TypeError, KeyError):
        _deny("Invalid Docker Compose inventory")

    if not isinstance(services, dict) or set(services) != set(expected):
        _deny("Compose services differ from signed inventory")

    for service, image_id in expected.items():
        entry = services[service]

        if (
            not isinstance(entry, dict)
            or "build" in entry
            or entry.get("image") != image_id
            or entry.get("pull_policy") != "never"
        ):
            _deny("Offline Compose requires image ID and pull_policy=never")

        try:
            info = runtime.image_inspect(image_id)
        except Exception:
            _deny("Required offline image not loaded")

        if info.image_id != image_id:
            _deny("Loaded image differs from signed archive")

    return sorted(set(expected.values()))


def _measure_release_images(root, policy, release_set, runtime):
    mode = policy.get(
        "image_reference_mode", "registry-digest-v1"
    )

    if mode == "registry-digest-v1":
        return _measure_images(runtime)

    if mode == "capsule-image-id-v1":
        return _measure_offline_images(
            root, policy, release_set, runtime
        )

    _deny("Unsupported Agent-owned image reference mode")


def _measure_identity(root: Path, policy: dict[str, Any], release_set: dict[str, Any], runtime: Any) -> dict[str, Any]:
    signed_identity = release_set.get("identity")
    if not isinstance(signed_identity, dict) or set(signed_identity) != {
        "schema", "source_commit_sha", "source_tree_digest", "capsule_digest", "capsule_digests",
        "image_digests", "runtime_pack_digest", "policy_bundle_digest", "infra_manifest_digest",
        "sbom_digest", "provenance_digest",
    }:
        _deny("ReleaseSet identity schema is unsupported by the Agent")
    source_root = _in_root(root, str(policy.get("source_marker") or "")).parent
    if _git(source_root, "status", "--porcelain=v1", "--untracked-files=all"):
        _deny("Git source tree is not clean")
    source_commit = _git(source_root, "rev-parse", "HEAD")
    source_tree = _git(source_root, "rev-parse", "HEAD^{tree}")
    if not re.fullmatch(r"[a-f0-9]{40,64}", source_commit) or not re.fullmatch(r"[a-f0-9]{40,64}", source_tree):
        _deny("Git source identity is malformed")
    manifest = _trusted_path(root, policy.get("capsule_manifest"))
    capsule_digest = _hash_file(manifest)
    components = _measure_components(root, release_set)
    return {
        "schema": "konnaxiondiag.release-set.identity.v1",
        "source_commit_sha": source_commit,
        "source_tree_digest": "git-sha1:" + source_tree,
        "capsule_digest": capsule_digest,
        "capsule_digests": [capsule_digest],
        "image_digests": _measure_release_images(root, policy, release_set, runtime),
        **{name + "_digest": components[name] for name in _COMPONENTS},
    }


def check_activation(instance_id: str, runtime: Any, *, reinforced: bool = False) -> dict[str, Any]:
    """Measure and verify the exact VPS release; raises on every uncertainty.

    Called after image loading and before down/migrations/up. Nothing from an
    HTTP request may select the policy, paths, keys, digest or PEP verdict.
    """
    policy = _policy(instance_id)
    deployment_root = Path(str(policy.get("deployment_root") or ""))
    if not deployment_root.is_absolute() or not deployment_root.is_dir() or deployment_root.is_symlink():
        _deny("trusted deployment root missing or invalid")
    root = deployment_root.resolve(strict=True)
    release_set = _read_json(_trusted_path(root, policy.get("release_set")))
    verdict = _read_json(_trusted_path(root, policy.get("verdict")))
    signature = _read_json(_trusted_path(root, policy.get("signature")))
    measured_identity = _measure_identity(root, policy, release_set, runtime)
    signed_identity = release_set.get("identity")
    if measured_identity != signed_identity:
        _deny("measured deployment identity differs from ReleaseSet")
    measured_digest = _hash_json(measured_identity)
    if measured_digest != release_set.get("release_set_digest"):
        _deny("measured ReleaseSet digest differs from signed release")
    from kx_agent.security.policy_v69 import validate_development_subject
    try:
        validate_development_subject(policy, measured_digest)
    except ValueError as exc:
        _deny(str(exc))
    keys = policy.get("trusted_public_keys")
    if not isinstance(keys, list) or not keys:
        _deny("no Agent-trusted release authority keys configured")
    trusted = []
    for raw in keys:
        key = Path(str(raw))
        if not key.is_absolute() or not key.is_file() or key.is_symlink():
            _deny("trusted release authority key missing or invalid")
        if os.name != "nt" and (key.stat().st_mode & 0o022):
            _deny("release authority key writable by untrusted actors")
        trusted.append(key)
    try:
        from assurance.pep import verify_activation_admission
    except ImportError:
        _deny("KonnaxionDiag 4.2.5 strict PEP is unavailable on this Agent")
    try:
        passed, detail = verify_activation_admission(
            verdict, signature,
            trusted_public_keys=trusted, active_release_set=release_set,
            measured_release_set_digest=measured_digest,
            expected_policy_version=policy["policy_version"],
        )
    except Exception:
        _deny("KonnaxionDiag strict verification failed unexpectedly")
    if not passed:
        _deny("KonnaxionDiag denied the measured release")
    if reinforced or policy.get("require_reinforced_checks") is True:
        try:
            from assurance.reinforced import verify_reinforced_authorization
            fresh, reason = verify_reinforced_authorization(verdict)
        except Exception:
            _deny("reinforced qualification verifier unavailable")
        if not fresh:
            _deny(reason)
    return {"admitted": True, "release_set_digest": measured_digest,
            "policy_version": policy["policy_version"], "image_count": len(measured_identity["image_digests"])}


def admission_required(instance_id: str) -> bool:
    """Require strict admission for public VPS or Agent-owned enforced profile."""
    from kx_agent.config import get_agent_config
    from kx_agent.instances.secrets import read_instance_env_files

    config = get_agent_config()
    # Agent operator can enforce it on every instance independently of the
    # caller-supplied network profile. Never accept a request-side skip flag.
    mode = os.environ.get("KX_RELEASE_ACTIVATION_MODE", "").strip().lower()
    if mode not in {"", "enforce"}:
        _deny("unsupported Agent-owned admission mode; expected enforce or unset")
    policy = _existing_image_policy(instance_id)
    if policy is not None and policy.get("image_reference_mode") == "capsule-image-id-v1":
        return True
    if mode == "enforce" or config.is_public_mode:
        return True
    env = read_instance_env_files(instance_id)
    return (str(env.get("KX_NETWORK_PROFILE") or "").strip().lower()
            in {"public_vps", "public_temporary"} or
            str(env.get("KX_PUBLIC_MODE_ENABLED") or "").strip().lower() in {"true", "1"})


def reinforced_required(instance_id: str, requested: bool) -> bool:
    """An operator may strengthen, but never weaken the Agent policy."""
    policy = _existing_image_policy(instance_id)
    if policy is not None and policy.get("require_reinforced_checks", False) not in (True, False):
        _deny("invalid reinforced-checks policy")
    return requested or bool(policy and policy.get("require_reinforced_checks") is True)


def validate_prepared_resume(instance_id: str, capsule_id: str, archive_sha256: str) -> None:
    """Check prepared archive and effective candidate before re-entering start."""
    from kx_shared.paths import capsule_file, instance_compose_file
    from kx_agent.runtime.compose import read_compose_file
    if not re.fullmatch(r"[0-9a-f]{64}", archive_sha256):
        _deny("resume requires exact archive SHA-256")
    policy = _policy(instance_id)
    if policy.get("image_reference_mode") != "capsule-image-id-v1" or policy.get("capsule_id") != capsule_id:
        _deny("resume candidate differs from provisioned offline policy")
    archive = Path(capsule_file(capsule_id))
    if archive.is_symlink() or not archive.is_file() or _hash_file(archive) != "sha256:" + archive_sha256:
        _deny("resume archive missing or changed")
    compose = read_compose_file(Path(instance_compose_file(instance_id)))
    if (compose.get("x-konnaxion") or {}).get("capsule_id") != capsule_id:
        _deny("resume does not match prepared Compose")
    if not offline_render_image_map(instance_id, capsule_id):
        _deny("resume candidate inventory missing")


def reuse_prepared_images(instance_id: str, capsule_id: str, runtime: Any) -> dict[str, Any]:
    """Re-use exact immutable loaded IDs; final PEP still independently measures them."""
    expected = offline_render_image_map(instance_id, capsule_id)
    if not expected:
        _deny("resume requires a protected offline image inventory")
    for image in set(expected.values()):
        try:
            info = runtime.image_inspect(image)
        except Exception:
            _deny("prepared image no longer loaded; re-prepare explicitly")
        if info.image_id != image:
            _deny("prepared image identity differs")
    return {"ok": True, "capsule_id": capsule_id, "loaded_count": 0,
            "verified_image_count": len(expected), "reused": True, "skipped": False}


def running_release(instance_id: str, capsule_id: str, runtime: Any) -> dict[str, Any]:
    """Confirm each running service's actual container image matches the offline policy."""
    expected = offline_render_image_map(instance_id, capsule_id)
    if not expected:
        _deny("running release identity requires offline policy")
    from kx_agent.runtime.compose import read_compose_file
    compose = read_compose_file(Path(runtime.config.compose_file))
    if (compose.get("x-konnaxion") or {}).get("capsule_id") != capsule_id:
        _deny("running Compose selects another capsule")
    services = {}
    for service in runtime.ps():
        if (service.service not in expected or service.service in services or
                str(service.state).lower() != "running" or
                not re.fullmatch(r"[a-f0-9]{12,64}", service.container_id or "")):
            _deny("running service inventory differs from offline policy")
        probe = runtime._run(["docker", "container", "inspect", "--format", "{{.Image}}", service.container_id], timeout=30)
        if not probe.ok or probe.stdout.strip() != expected[service.service]:
            _deny("running container image differs from admitted identity")
        services[service.service] = expected[service.service]
    if services != expected:
        _deny("running service inventory incomplete")
    return {"capsule_id": capsule_id, "service_count": len(services), "verified": True}


def release_preflight(instance_id: str) -> dict[str, Any]:
    """Read protected policy, never create trust, sign evidence or admit."""
    policy = _policy(instance_id)
    from kx_agent.security.evidence import _public_key_file
    key = _public_key_file()
    if not key.is_file() or key.is_symlink():
        _deny("capsule public key missing or linked")
    return {"instance_id": instance_id,
            "capsule_public_key_sha256": _hash_file(key).removeprefix("sha256:"),
            "policy_version": policy["policy_version"],
            "capsule_id": policy.get("capsule_id"),
            "image_reference_mode": policy.get("image_reference_mode", "registry-digest-v1"),
            "reinforced_required": reinforced_required(instance_id, False)}


def enforce_for_start(instance_id: str, runtime: Any, *, reinforced: bool = False) -> dict[str, Any] | None:
    if not admission_required(instance_id):
        return None
    return check_activation(instance_id, runtime, reinforced=True) if reinforced else check_activation(instance_id, runtime)
