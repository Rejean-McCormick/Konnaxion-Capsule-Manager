"""Read-only control-plane preflight and precise Manager-owned continuation.

All production admission remains enforced by the Agent. A Manager receipt is
only a record that preparation completed, not an authorization to start.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Mapping, Any, Callable

_HEX = re.compile(r"[0-9a-f]{64}\Z")
_JOB = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z")


def check_control_plane(client: Any, data: Mapping[str, Any], key: Path) -> dict[str, Any]:
    info = client._get("/agent/info")
    if not info.get("ok") or info.get("release_contract") != "native-v67":
        raise RuntimeError("Agent incompatible; update Agent separately (V6.7 native contract required).")
    probe = client._post("/instances/release-preflight", {"instance_id": data["instance_id"]})
    policy = probe.get("data")
    if not probe.get("ok") or not isinstance(policy, dict) or not policy.get("policy_version"):
        raise RuntimeError("Agent-owned admission policy not ready; no build or server mutation. " + str(probe.get("message") or ""))
    if policy.get("image_reference_mode") != "capsule-image-id-v1":
        raise RuntimeError("Native GO LIVE requires autonomous offline image policy; no registry deployment.")
    if policy.get("instance_id") != data["instance_id"]:
        raise RuntimeError("Agent instance policy mismatch")
    if key.is_symlink() or not key.is_file():
        raise RuntimeError("Existing release public key required; provision trust separately.")
    if hashlib.sha256(key.read_bytes()).hexdigest() != policy.get("capsule_public_key_sha256"):
        raise RuntimeError("Agent trusted capsule key differs; use explicit trust maintenance.")
    return policy


def prepared_resume(job_id: str, target: Mapping[str, Any], lookup: Callable[..., Any]) -> dict[str, Any]:
    if not _JOB.fullmatch(job_id):
        raise RuntimeError("Invalid native preparation job id")
    job = lookup(job_id, include_log=False) or {}
    result = job.get("result") or {}
    original = job.get("payload") or {}
    if (job.get("status") != "succeeded" or result.get("release_state") != "prepared-not-admitted"
            or result.get("activated") is not False or result.get("production_qualification") is not False
            or not _HEX.fullmatch(str(result.get("capsule_sha256") or ""))
            or not result.get("capsule_file") or (result.get("backup") or {}).get("verified") is not True):
        raise RuntimeError("No valid native preparation receipt")
    for field in ("instance_id", "droplet_host", "domain", "remote_kx_root", "remote_capsule_dir"):
        if not target.get(field) or str(target[field]) != str(original.get(field) or job.get(field) or ""):
            raise RuntimeError("Resume target differs from original preparation: " + field)
    if result.get("instance_id") != target["instance_id"]:
        raise RuntimeError("Resume instance differs from preparation result")
    return dict(result)


def claim_resume(directory: Path, preparation_id: str, job_id: str) -> None:
    """One persistent activation attempt after successful read-only preflight.

    On an uncertain start result, do not retry automatically: migrations may
    already have run. Reconcile actual instance state before any new attempt.
    """
    if not _JOB.fullmatch(preparation_id):
        raise RuntimeError("Invalid native preparation id")
    path = directory / (preparation_id + ".activation-claim")
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            f.write(job_id + "\n")
            f.flush()
            os.fsync(f.fileno())
    except FileExistsError as exc:
        raise RuntimeError("Activation was already attempted; reconcile real state, do not replay migrations.") from exc
