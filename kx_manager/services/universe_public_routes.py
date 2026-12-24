"""Bounded read-only probes of the production Universe host contract."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Callable
from urllib.parse import urljoin, urlsplit

import httpx

PRODUCTION_DOMAIN = "konnaxion.com"
PRODUCTION_INSTANCE = "konnaxion-prod"
PRODUCTION_UNIVERSE_ALIASES = (
    "unesco.konnaxion.com",
    "levis.konnaxion.com",
    "kristal-farms.konnaxion.com",
    "cuba-2026.konnaxion.com",
    "fakeplant.konnaxion.com",
    "konvergence-koali.konnaxion.com",
)
# Specific public routes reported by the operator on 2026-12-23.
INCIDENT_WORLDS = {"fakeplant": "fp-espace-discussion", "konvergence-koali": "uckk"}
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def catalog_items(body: Any) -> list[Mapping[str, Any]]:
    """Reject malformed payloads; do not silently interpret them as empty."""
    if isinstance(body, Mapping):
        body = next((body[key] for key in ("results", "universes", "items") if key in body), None)
    if not isinstance(body, list) or any(not isinstance(row, Mapping) for row in body):
        raise RuntimeError("Invalid public Universe catalog contract.")
    return body


def active_public_keys(body: Any) -> list[str]:
    """Derive DNS labels only from explicitly public, active catalog rows."""
    keys = []
    for row in catalog_items(body):
        if row.get("visibility") not in {"public", "private"} or row.get("status") not in {"active", "maintenance", "archived"}:
            raise RuntimeError("Public Universe catalog lacks recognized visibility/status.")
        if row.get("visibility") != "public" or row.get("status") != "active":
            continue
        key = row.get("key")
        if not isinstance(key, str) or not _DNS_LABEL.fullmatch(key) or key == "www":
            raise RuntimeError("Public Universe key is not a valid single DNS label.")
        if key in keys:
            raise RuntimeError("Duplicate public Universe key.")
        keys.append(key)
    return keys


def _get(url: str, get: Callable[..., Any], *, allow_same_origin_redirect: bool = False) -> Any:
    # Never follow cross-origin redirects, disable TLS verification, or send credentials.
    origin = urlsplit(url)
    current = url
    for _ in range(4):
        response = get(current, follow_redirects=False, timeout=12.0)
        if str(response.url) != current:
            raise RuntimeError("Unexpected response URL")
        if response.status_code == 200:
            return response
        if allow_same_origin_redirect and response.status_code in {301, 302, 303, 307, 308}:
            next_url = urljoin(current, response.headers.get("location", ""))
            target = urlsplit(next_url)
            if (target.scheme, target.netloc) != (origin.scheme, origin.netloc) or not response.headers.get("location"):
                raise RuntimeError("Unexpected redirect origin")
            current = next_url
            continue
        raise RuntimeError(f"HTTP {response.status_code}")
    raise RuntimeError("Too many redirects")


def probe_public_routes(
    domain: str, body: Any, *, get: Callable[..., Any] = httpx.get,
    include_incident_worlds: bool = False,
) -> list[dict[str, Any]]:
    """Explicitly scoped to this deployment; no discovery on arbitrary domains."""
    if domain != PRODUCTION_DOMAIN:
        raise ValueError("Universe subdomain probes are scoped to konnaxion.com.")
    checks: list[dict[str, Any]] = []
    for key in active_public_keys(body):
        host = f"{key}.{domain}"
        detail = f"https://{host}/api/control/universes/{key}/"
        urls = [(detail, "universe"), (f"https://{host}/", "frontend-root")]
        if include_incident_worlds and key in INCIDENT_WORLDS:
            world = INCIDENT_WORLDS[key]
            urls += [
                (f"https://{host}/api/u/{key}/w/{world}/runtime/", "runtime"),
                (f"https://{host}/w/{world}/ethikos/insights?sidebar=ethikos", "frontend"),
            ]
        for url, kind in urls:
            result = {"host": host, "url": url, "kind": kind, "ok": False}
            try:
                response = _get(url, get, allow_same_origin_redirect=kind == "frontend-root")
                if kind == "universe":
                    payload = response.json()
                    if not isinstance(payload, Mapping) or payload.get("key") != key or payload.get("visibility") != "public":
                        raise RuntimeError("Unexpected Universe identity or visibility")
                elif kind == "runtime":
                    payload = response.json()
                    if not isinstance(payload, Mapping) or (payload.get("universe") or {}).get("key") != key or (payload.get("world") or {}).get("key") != INCIDENT_WORLDS[key]:
                        raise RuntimeError("Unexpected World runtime identity")
                elif "text/html" not in response.headers.get("content-type", "").lower():
                    raise RuntimeError("Expected frontend HTML")
                result["ok"] = True
            except Exception as exc:
                # Do not log bodies, headers, exception URLs, cookies or credentials.
                result["error"] = str(exc) if type(exc) is RuntimeError else type(exc).__name__
            checks.append(result)
    return checks


def require_public_routes(domain: str, body: Any, *, get: Callable[..., Any] = httpx.get) -> list[dict[str, Any]]:
    checks = probe_public_routes(domain, body, get=get)
    failures = [f"{check['host']} [{check['kind']}]: {check['error']}" for check in checks if not check["ok"]]
    if failures:
        raise RuntimeError("Public Universe routes not ready (manifests may already be applied; do not blindly republish): " + "; ".join(failures))
    return checks
