"""Source-build input guard. Not a release qualification or admission check."""
from __future__ import annotations
import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Mapping

class BuildInputError(ValueError):
    """Required source-build input is absent or unsafe."""

def _require(ok: bool, message: str) -> None:
    if not ok:
        raise BuildInputError(message)

def scoped_image_tags(canonical: Mapping[str, str], app_version: str, capsule_id: str) -> dict[str, str]:
    """One fresh tag per build; aliases are kept consistent across manifest/export."""
    _require(bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", app_version)), "Invalid app version for build tags")
    _require(bool(capsule_id.strip()), "Missing capsule identity")
    token = hashlib.sha256(capsule_id.encode()).hexdigest()[:12] + "-" + uuid.uuid4().hex
    tags = {key: value.format(app_version=app_version) for key, value in canonical.items()}
    frontend = f"konnaxion/frontend-next:{app_version}-build-{token}"
    backend = f"konnaxion/django-api:{app_version}-build-{token}"
    tags["frontend-next"] = frontend
    for key in ("django-api", "celeryworker", "celerybeat", "flower"):
        tags[key] = backend
    return tags

def require_frontend_lock(root: Path) -> dict[str, str]:
    """Read exact local inputs; do not print/copy credentials or lock contents."""
    paths = [root / "package.json", root / "pnpm-lock.yaml"]
    for path in paths:
        _require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()) and path.stat().st_size <= 32*1024*1024, f"Missing or unsafe frontend input: {path.name}")
    package_raw, lock_raw = (p.read_bytes() for p in paths)
    try:
        package = json.loads(package_raw)
    except (ValueError, TypeError) as exc:
        raise BuildInputError("Invalid frontend package.json") from exc
    _require(isinstance(package, dict), "Invalid frontend manifest")
    version = str(package.get("packageManager", ""))
    # Accept an exact version, optionally with the Corepack integrity suffix.
    m = re.fullmatch(r"pnpm@(\d+\.\d+\.\d+)(?:\+sha(?:224|256|384|512)\.[a-fA-F0-9]+)?", version)
    _require(m is not None, "packageManager must identify an exact pnpm version")
    _require(bool(re.search(rb"(?m)^lockfileVersion\s*:", lock_raw)) and bool(re.search(rb"(?m)^importers\s*:", lock_raw)) and bool(re.search(rb"(?m)^packages\s*:", lock_raw)), "Incomplete pnpm lock")
    # Avoid false positives on package names like js-tokens. Actual credential
    # markers block the build; this is not a comprehensive secret scanner.
    _require(not re.search(rb"(?im)(https?://[^/\s'\"]+@|-----BEGIN [A-Z ]*PRIVATE KEY-----|^\s*(?:_authToken|_password|access_token|api_key)\s*[:=]|[?&](?:token|signature|sig|auth)=[^\s'\"]+)", lock_raw), "Potential embedded credential in pnpm lock; owner review required")
    return {
        "package_manager": version,
        "pnpm_version": m.group(1),
        "package_json_sha256": hashlib.sha256(package_raw).hexdigest(),
        "pnpm_lock_sha256": hashlib.sha256(lock_raw).hexdigest(),
    }


def require_worlds_lock(host_source: Path, staged_backend: Path) -> dict[str, str | int]:
    """Verify the staged owner distribution using the Host's existing tree lock."""
    import tomllib

    lock_path = host_source / "WORLD_ENGINE.lock.json"
    pyproject = staged_backend / "pyproject.toml"
    package = staged_backend / "konnaxion" / "worlds"
    _require(lock_path.is_file() and not lock_path.is_symlink() and pyproject.is_file() and package.is_dir(), "Missing Host Worlds lock or staged owner distribution")
    lock = json.loads(lock_path.read_bytes())
    meta = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]
    _require(lock.get("distribution") == meta.get("name") == "konnaxion-worlds" and lock.get("version") == meta.get("version"), "Staged Worlds version differs from Host lock")
    files = [pyproject]
    for p in package.rglob("*"):
        _require(not p.is_symlink() and p.resolve().is_relative_to(staged_backend.resolve()), "Linked staged Worlds path")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            files.append(p)
    h = hashlib.sha256()
    for p in sorted(files, key=lambda v: v.relative_to(staged_backend).as_posix()):
        h.update(p.relative_to(staged_backend).as_posix().encode("utf-8"))
        h.update(b"\0")
        h.update(hashlib.sha256(p.read_bytes()).digest())
        h.update(b"\n")
    _require(h.hexdigest() == lock.get("tree_sha256"), "Staged Worlds source differs from Host tree lock")
    return {"version": lock["version"], "tree_sha256": h.hexdigest(), "files": len(files)}
