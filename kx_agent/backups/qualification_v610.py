"""Owner-invoked isolated recovery drill for prepared offline production releases.

No API action is added; production backup.test_restore remains blocked. This
module authorizes only a new private disposable test project, never production
start, restore or policy mutation.
"""
from __future__ import annotations

import json
import re
import os
import stat
import hashlib
import traceback
from datetime import datetime, timezone, timedelta
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

TARGET = re.compile(r"kxqual-[a-f0-9]{16}\Z")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}\Z")
REQUIRED_STEPS = {"create_target", "isolated_gate", "start_infrastructure",
                  "restore_database", "restore_media", "critical_data_before",
                  "migrations", "health", "django_check", "critical_data_verified",
                  "security_gate"}
SERVICES = {"traefik", "frontend-next", "django-api", "postgres", "redis",
            "celeryworker", "celerybeat", "media-nginx"}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def target_name(target):
    need(isinstance(target, str) and TARGET.fullmatch(target) is not None,
         "qualification requires a new kxqual-<16 hex> target")
    return target


PERMIT_DIR = Path("/run/konnaxion-recovery-v6101")
PERMIT_SCHEMA = "kx.recovery-permit.v6101"
MAX_PERMIT_SECONDS = 3600


def permit_subject(source, target, backup_id, capsule, archive_sha, manifest_sha):
    target_name(target)
    need(source == "konnaxion-prod" and target != source, "invalid permit source")
    need(re.fullmatch(r"konnaxion-prod_\d{8}_\d{6}_pre_update", backup_id), "invalid permit backup")
    need(re.fullmatch(r"konnaxion-v14-release-\d{4}\.\d{2}\.\d{2}-offline-[a-f0-9]{8}", capsule),
         "invalid permit capsule")
    need(all(re.fullmatch(r"[a-f0-9]{64}", x) for x in (archive_sha, manifest_sha)), "invalid permit digest")
    return {"schema": PERMIT_SCHEMA, "purpose": "isolated-recovery-only",
            "source": source, "target": target, "backup_id": backup_id,
            "capsule_id": capsule, "archive_sha256": archive_sha, "manifest_sha256": manifest_sha}


def validate_permit(doc, subject, *, now=None):
    now = now or datetime.now(timezone.utc)
    need(isinstance(doc, dict) and set(doc) == set(subject) | {"issued_at", "expires_at", "nonce"},
         "invalid recovery permit schema")
    need(all(doc[k] == v for k, v in subject.items()), "recovery permit subject mismatch")
    need(isinstance(doc["nonce"], str) and re.fullmatch(r"[a-f0-9]{32}", doc["nonce"]), "invalid permit nonce")
    start = datetime.fromisoformat(doc["issued_at"])
    end = datetime.fromisoformat(doc["expires_at"])
    need(start.tzinfo is not None and end.tzinfo is not None and start <= now < end
         and timedelta(0) < end-start <= timedelta(seconds=MAX_PERMIT_SECONDS), "recovery permit expired or invalid")
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_permit(subject):
    """Read only a root-owned, non-link, bounded grant; no environment override."""
    import grp
    gid = grp.getgrnam("kx-agent").gr_gid
    for directory in (Path("/"), Path("/run"), PERMIT_DIR):
        info = directory.lstat()
        need(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022,
             "untrusted permit directory")
    info = PERMIT_DIR.lstat()
    need(info.st_gid == gid and stat.S_IMODE(info.st_mode) == 0o750, "invalid permit directory ownership")
    fd = os.open(PERMIT_DIR / (target_name(subject["target"]) + ".json"),
                 os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        need(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_gid == gid
             and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o640
             and 0 < info.st_size <= 4096, "untrusted recovery permit")
        raw = stream.read(4097)
    need(len(raw) <= 4096, "oversized recovery permit")
    return validate_permit(json.loads(raw), subject)


def failure_detail(exc, phase):
    # Never return arbitrary exception messages, commands, trace locals or secrets.
    return {"failure_step": phase, "failure_type": type(exc).__name__,
            "errno": exc.errno if isinstance(exc, OSError) else None,
            "trace": [{"module": Path(f.filename).name, "line": f.lineno,
                       "function": f.name} for f in traceback.extract_tb(exc.__traceback__)][-12:]}


@dataclass(frozen=True)
class Qualification:
    capsule_id: str
    archive_sha256: str
    manifest_sha256: str
    backup_dir: Path
    images: dict[str, str]
    target: str
    backup_id: str
    permit_digest: str


def isolate_compose(compose, target, root, images):
    """Use native generated compose, reduce only lab exposure, prove confinement."""
    target_name(target)
    root = Path(root).resolve()
    need(root.name == target, "wrong target root")
    c = deepcopy(compose)
    need(c.get("name") == "konnaxion-" + target, "wrong project")
    identity = c.get("x-konnaxion") or {}
    need(identity.get("instance_id") == target and identity.get("network_profile") == "local_only"
         and identity.get("exposure_mode") == "private" and not identity.get("public_mode_enabled"),
         "not a private target")
    need(set(c.get("services", {})) == SERVICES and set(images) == SERVICES,
         "unexpected lab service inventory")
    networks = c.get("networks", {})
    need(isinstance(networks, dict) and bool(networks), "missing network inventory")
    for network in networks.values():
        need(not network.get("external") and network.get("driver") == "bridge"
             and str(network.get("name", "")).startswith("kx-" + target + "-"),
             "non-test or external network")
        network["internal"] = True
    for name, spec in c["services"].items():
        need(DIGEST.fullmatch(images[name]) and spec.get("image") == images[name]
             and spec.get("pull_policy") == "never", "lab image is not pinned")
        need(spec.get("container_name") == "kx-" + target + "-" + name,
             "container not confined to test namespace")
        need(not any(spec.get(key) for key in (
            "build", "ports", "privileged", "network_mode", "pid", "ipc",
            "cap_add", "devices", "volumes_from", "external_links", "extra_hosts",
            "links", "secrets", "configs", "env_file_external")), "unsafe lab service")
        need(set(spec.get("networks", [])) <= set(networks) and spec.get("networks"),
             "lab service uses unowned network")
        need("no-new-privileges:true" in spec.get("security_opt", []), "lab privilege guard absent")
        spec["restart"] = "no"
        # All host binds must be private to the fresh target; no named/shared data.
        for volume in spec.get("volumes", []):
            need(isinstance(volume, str), "unexpected volume format")
            # Parse Docker bind syntax without splitting a Windows drive letter in unit tests.
            body = volume.rsplit(":", 1)[0] if volume.endswith((":ro",":rw")) else volume
            source, separator, destination = body.rpartition(":")
            need(separator and destination.startswith("/"), "invalid bind syntax")
            src = Path(source)
            need(src.is_absolute() and src.resolve().is_relative_to(root)
                 and src.resolve() != root, "foreign host bind")
        for filename in spec.get("env_file", []):
            need(isinstance(filename, str) and
                 (root / "state" / filename).resolve().is_relative_to(root / "env"),
                 "foreign environment")
    return c


def validate_effective(runtime, target, root, images, spec):
    """Resolve Compose itself before any container can be created."""
    result = runtime._compose_args(["config", "--format", "json"])
    need(result.ok, "effective Compose validation failed")
    actual=json.loads(result.stdout)
    need(actual.get("name")=="konnaxion-"+target and set(actual.get("services",{}))==SERVICES,
         "effective project inventory changed")
    root=Path(root).resolve()
    nets=actual.get("networks",{})
    need(set(nets)==set(spec["networks"]), "effective network inventory changed")
    for key,net in nets.items():
        need(net.get("name")==spec["networks"][key]["name"] and net.get("internal") is True
             and not net.get("external"), "effective network not isolated")
    for svc,row in actual["services"].items():
        need(row.get("image")==images[svc] and row.get("pull_policy")=="never"
             and row.get("container_name")==spec["services"][svc]["container_name"]
             and not any(row.get(k) for k in ("ports","privileged","network_mode","pid","ipc","devices",
                                             "cap_add","build","volumes_from","external_links","extra_hosts"))
             and set(row.get("networks",{}))==set(spec["services"][svc]["networks"]),
             "effective service escaped lab spec")
        for mount in row.get("volumes",[]):
            need(isinstance(mount,dict) and mount.get("type")=="bind"
                 and Path(mount.get("source","")).is_absolute()
                 and Path(mount["source"]).resolve().is_relative_to(root)
                 and Path(mount["source"]).resolve()!=root, "effective foreign mount")

def snapshot_counts(runtime, user, db):
    # Only aggregate invariant checks; never send private rows, usernames or values.
    sql = ("SELECT (SELECT count(*) FROM public.worlds_world)::text || '|' || "
           "(SELECT count(*) FROM public.django_migrations)::text")
    p = runtime.exec("postgres", ["psql", "-U", user, "-d", db, "-Atqc", sql])
    need(p.ok, "critical data query failed")
    raw = (p.stdout or "").strip().split("|")
    need(len(raw) == 2 and all(v.isdigit() for v in raw), "invalid critical data counts")
    result = {"worlds": int(raw[0]), "migrations": int(raw[1])}
    need(result["migrations"] > 0, "restored Django schema is empty")
    return result


def compare_counts(before, after):
    need(before["worlds"] == after["worlds"] and after["migrations"] >= before["migrations"],
         "critical data changed unexpectedly during qualification")


def runtime_isolation(runtime, target, spec, images, *, complete=False):
    """Measure actual Docker instance names, exact image IDs and internal networks."""
    target_name(target)
    services = spec["services"]
    known_networks = {v["name"] for v in spec["networks"].values()}
    found = runtime.ps()
    seen = set()
    for item in found:
        svc = item.service
        need(svc in services and svc not in seen, "unexpected lab service")
        seen.add(svc)
        p = runtime._run(["docker", "container", "inspect", item.container_id], timeout=30)
        need(p.ok, "lab container inspect failed")
        data = json.loads(p.stdout)[0]
        host = data["HostConfig"]
        attached = set(data["NetworkSettings"]["Networks"])
        need(data["Name"] == "/" + services[svc]["container_name"]
             and data["Image"] == images[svc] and attached and attached <= known_networks
             and not host.get("PortBindings") and not host.get("Privileged")
             and host.get("NetworkMode") != "host", "actual lab container unsafe")
        for network in attached:
            n = runtime._run(["docker", "network", "inspect", network], timeout=30)
            need(n.ok and json.loads(n.stdout)[0].get("Internal") is True, "lab network not internal")
    need(seen == (SERVICES if complete else {"postgres", "redis"}), "lab services incomplete")
    return sorted(seen)


def authorize(source, target, backup_id, capsule, archive_sha, manifest_sha):
    """Actual protected source policy and immutable images; no target production policy."""
    from kx_agent.security import release_admission as adm
    from kx_agent.runtime.docker import runtime_for_instance
    from kx_shared.paths import backup_dir, instance_dir as instance_root
    from hashlib import file_digest
    need(source == "konnaxion-prod", "unexpected source")
    target_name(target)
    subject = permit_subject(source, target, backup_id, capsule, archive_sha, manifest_sha)
    permit_digest = load_permit(subject)
    need(not instance_root(target).exists() and not instance_root(target).is_symlink()
         and adm._existing_image_policy(target) is None, "target already exists or has policy")
    # Global public mode stays enforced for all normal actions, including this target.
    # Only this internal restore path consumes the exact, root-issued permit.
    need(adm.admission_required(source), "no protected production policy")
    need(re.fullmatch(r"[a-f0-9]{64}", archive_sha) and re.fullmatch(r"[a-f0-9]{64}", manifest_sha),
         "invalid expected digest")
    need(re.fullmatch(r"konnaxion-prod_\d{8}_\d{6}_pre_update", backup_id), "expected native pre-update backup")
    adm.validate_prepared_resume(source, capsule, archive_sha)
    runtime = runtime_for_instance(source)
    adm.reuse_prepared_images(source, capsule, runtime)
    images = adm.offline_render_image_map(source, capsule)
    need(set(images or {}) == SERVICES and all(DIGEST.fullmatch(x) for x in images.values()),
         "exact source image inventory required")
    root = backup_dir(source, "pre_update", backup_id)
    path = root / "backup-manifest.json"
    need(path.is_file() and not path.is_symlink(), "backup manifest absent or linked")
    with path.open("rb") as stream:
        need(file_digest(stream, "sha256").hexdigest() == manifest_sha, "backup manifest changed")
    return Qualification(capsule, archive_sha, manifest_sha, root, images, target, backup_id, permit_digest)


def check_qualification(context, source, target, backup_id):
    from kx_agent.security import release_admission as adm
    need(isinstance(context, Qualification) and context.target == target
         and context.backup_id == backup_id, "wrong private qualification context")
    subject = permit_subject(source, target, backup_id, context.capsule_id,
                             context.archive_sha256, context.manifest_sha256)
    need(load_permit(subject) == context.permit_digest, "recovery permit changed")
    need(adm._existing_image_policy(target) is None and adm.admission_required(source),
         "target/source policy changed")
    # Do not call admission_required(target): public Agent mode must remain true.
    with (context.backup_dir / "backup-manifest.json").open("rb") as stream:
        need(hashlib.file_digest(stream, "sha256").hexdigest() == context.manifest_sha256,
             "backup manifest changed after authorization")



def run_drill(source, target, backup_id, capsule, archive_sha, manifest_sha):
    from kx_agent.backups.restore import test_restore_backup
    try:
        context = authorize(source, target, backup_id, capsule, archive_sha, manifest_sha)
    except Exception as exc:
        return {"ok": False, **failure_detail(exc, "authorize")}
    # Private internal extension only. The public production restore API remains denied.
    try:
        out = test_restore_backup(instance_id=source, target_instance_id=target, backup_id=backup_id,
                                  backup_class="pre_update", backup_dir=context.backup_dir,
                                  _qualification=context)
    except Exception as exc:
        return {"ok": False, **failure_detail(exc, "native_restore_preflight")}
    # No raw command output/logs or database contents leave VPS.
    steps = [{"step": str(row.get("step")), "status": str(row.get("status"))}
             for row in out.get("steps", [])]
    passed = {row["step"] for row in steps if row["status"] == "PASS"}
    ok = (out.get("ok") is True and out.get("status") == "PASS"
          and REQUIRED_STEPS <= passed and out.get("stopped_after_test") is True)
    return {"schema": "kx.isolated-drill.v610", "ok": ok, "target": target,
            "capsule_id": capsule, "backup_id": backup_id,
            "manifest_sha256": manifest_sha, "steps": steps,
            "critical_counts_before": out.get("critical_counts_before"),
            "critical_counts_after": out.get("critical_counts_after"),
            "stopped": out.get("stopped_after_test") is True,
            "failure_step": None if ok else out.get("failure_step", "cleanup"),
            "failure_type": out.get("failure_type"), "errno": out.get("errno"),
            "trace": out.get("trace", [])}
