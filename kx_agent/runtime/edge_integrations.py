"""Explicit operator-owned integration of the existing UCKK edge service.

Do not import or preserve arbitrary YAML from the generated Traefik file.
A fixed allowlist, enabled by a protected host-side file, survives the
Agent's deterministic runtime regeneration without giving API callers a
way to publish arbitrary backends.
"""

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import Any, Iterable

POLICY_DIR = Path("/etc/konnaxion/edge-integrations")
INSTANCE_ID = "konnaxion-prod"
POLICY_SCHEMA = "kx.edge-integrations.v1"
UCKK_DOMAINS = frozenset({"uckk.org", "ucc.uckk.org", "math.uckk.org"})
MAX_POLICY_BYTES = 2048


class EdgeIntegrationError(RuntimeError):
    """An explicitly configured integration is invalid or unsafe."""


def _require_protected(info: os.stat_result, *, directory: bool) -> None:
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if (
        not expected_type(info.st_mode)
        or info.st_uid != 0
        or info.st_mode & 0o022
        or (not directory and info.st_nlink != 1)
    ):
        raise EdgeIntegrationError(
            "UCKK edge policy must be root-owned, not linked and not group/other writable"
        )


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EdgeIntegrationError("Duplicate key in UCKK edge policy")
        result[key] = value
    return result


def uckk_enabled(instance_id: str) -> bool:
    """Read the optional Linux host policy; missing means disabled.

    Check file identity and each ancestor before reading. The policy contains
    no secret, arbitrary hostname, URL, middleware, or port.
    """
    if instance_id != INSTANCE_ID or os.name != "posix":
        return False

    path = POLICY_DIR / f"{INSTANCE_ID}.json"
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise EdgeIntegrationError("Cannot inspect UCKK edge policy") from exc

    try:
        _require_protected(info, directory=False)
        # Check the full path, not only the leaf directory; a writable parent
        # would allow replacement of a purportedly root-owned policy.
        for parent in path.parents:
            _require_protected(parent.lstat(), directory=True)

        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            opened = os.fstat(handle.fileno())
            _require_protected(opened, directory=False)
            if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
                raise EdgeIntegrationError("UCKK edge policy changed while opening")
            raw = handle.read(MAX_POLICY_BYTES + 1)
        if len(raw) > MAX_POLICY_BYTES:
            raise EdgeIntegrationError("UCKK edge policy is too large")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
    except (OSError, UnicodeError, ValueError) as exc:
        raise EdgeIntegrationError("Cannot read valid UCKK edge policy") from exc

    if (
        not isinstance(value, dict)
        or set(value) != {"schema", "instance_id", "uckk"}
        or value["schema"] != POLICY_SCHEMA
        or value["instance_id"] != INSTANCE_ID
        or type(value["uckk"]) is not bool
    ):
        raise EdgeIntegrationError("Invalid UCKK edge policy schema or instance")
    return value["uckk"]


def _host_identity(host: str) -> str:
    name = host.casefold()
    head, sep, port = name.rpartition(":")
    if sep and port.isdecimal():
        name = head
    return name.rstrip(".")


def add_uckk_routes(
    dynamic: dict[str, Any],
    *,
    native_hosts: Iterable[str],
    cert_resolver: str | None,
) -> None:
    """Append only the already-existing Publisher landing contract.

    The caller must authorize instance/profile/policy first. Refuse route
    name and host conflicts rather than silently overriding native entries.
    """
    if UCKK_DOMAINS.intersection(_host_identity(host) for host in native_hosts):
        raise EdgeIntegrationError(
            "UCKK host conflicts with the Konnaxion canonical host or an alias"
        )

    http = dynamic["http"]
    routers = http["routers"]
    services = http["services"]
    middlewares = http["middlewares"]
    landings = (
        ("uckk-root-entry", "uckk.org", "https://uckk.org/login/index.php?theme=uckk", 220),
        ("uckk-ucc-entry", "ucc.uckk.org", "https://uckk.org/local/uckk/index.php?theme=ucc", 230),
        ("uckk-math-entry", "math.uckk.org", "https://uckk.org/local/uckk/index.php?theme=ucmath", 230),
    )
    if (
        "uckk-site" in services
        or any(name in routers for name in ("uckk-site", *(landing[0] for landing in landings)))
        or any(f"{name}-redirect" in middlewares for name, *_ in landings)
    ):
        raise EdgeIntegrationError("UCKK route name conflicts with generated configuration")

    tls_config = {"certResolver": cert_resolver} if cert_resolver else {}
    services["uckk-site"] = {
        "loadBalancer": {"servers": [{"url": "http://uckk-web:8080"}]}
    }
    routers["uckk-site"] = {
        "rule": "Host(`uckk.org`) && PathPrefix(`/`)",
        "entryPoints": ["websecure"],
        "service": "uckk-site",
        "tls": dict(tls_config),
        "priority": 50,
        "middlewares": ["secure-headers"],
    }
    for name, host, target, priority in landings:
        middleware_name = f"{name}-redirect"
        middlewares[middleware_name] = {
            "redirectRegex": {
                "regex": r"^https?://" + re.escape(host) + r"/?(?:\?.*)?$",
                "replacement": target,
                "permanent": False,
            }
        }
        routers[name] = {
            "rule": f"Host(`{host}`) && Path(`/`)",
            "entryPoints": ["websecure"],
            "service": "uckk-site",
            "tls": dict(tls_config),
            "priority": priority,
            "middlewares": ["secure-headers", middleware_name],
        }
