"""Read-only public production inventory. No DB, DNS changes, credentials or writes."""
from __future__ import annotations

import concurrent.futures
import json
import re
import ssl
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request

DOMAIN = "konnaxion.com"
INCIDENTS = {"fakeplant": "fp-espace-discussion", "konvergence-koali": "uckk"}
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
WORLD_KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,119}")
LIMIT = 2 * 1024 * 1024
MAX_ROWS = 500
STATUSES = {"active", "maintenance", "archived"}


class PublicInventoryError(ValueError):
    """A bounded safe error; no response bodies are included."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_public(url, *, redirect=False):
    """Only unauthenticated GET; system TLS verification; never cross origins."""
    start = urlsplit(url)
    if (start.scheme != "https" or start.username or start.password or start.port
            or not start.hostname or not (start.hostname == DOMAIN or start.hostname.endswith("." + DOMAIN))):
        raise PublicInventoryError("URL hors cible publique")
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context()), NoRedirect())
    for _ in range(4):
        try:
            with opener.open(Request(url, headers={"Accept": "application/json, text/html", "User-Agent": "Konnaxion-Public-Inventory"}), timeout=8) as res:
                if res.status != 200:
                    raise PublicInventoryError("HTTP " + str(res.status))
                body = res.read(LIMIT+1)
                if len(body) > LIMIT:
                    raise PublicInventoryError("Reponse trop grande")
                return res.headers.get("Content-Type", ""), body
        except HTTPError as exc:
            try:
                loc = exc.headers.get("Location")
                if not redirect or exc.code not in (301,302,303,307,308) or not loc:
                    raise PublicInventoryError("HTTP " + str(exc.code)) from None
                proposed = urljoin(url, loc)
                nxt = urlsplit(proposed)
                if (nxt.scheme,nxt.netloc) != (start.scheme,start.netloc):
                    raise PublicInventoryError("Redirection hors origine")
                url = proposed
            finally:
                exc.close()
    raise PublicInventoryError("Trop de redirections")


def _catalog(body):
    if isinstance(body, dict):
        if body.get("next"):
            raise PublicInventoryError("Catalogue partiel/pagine")
        body = next((body[k] for k in ("results","universes","worlds","items") if k in body), None)
    if not isinstance(body,list) or len(body)>MAX_ROWS or any(not isinstance(r,dict) for r in body):
        raise PublicInventoryError("Contrat de catalogue invalide")
    return body


def _json(content, body):
    if "application/json" not in content.lower():
        raise PublicInventoryError("JSON attendu")
    try:
        return json.loads(body)
    except (ValueError, UnicodeError):
        raise PublicInventoryError("JSON invalide") from None


def _active(row):
    if row.get("visibility") not in ("public","private") or row.get("status") not in STATUSES:
        raise PublicInventoryError("Visibilite/etat invalides")
    return row["visibility"]=="public" and row["status"]=="active"


def plan_aliases(universes, configured=()):
    """No alias is authorized, removed, or applied by calculating this plan."""
    active=[]
    seen=set()
    for row in _catalog(universes):
        if not _active(row):
            continue
        key=row.get("key")
        if not isinstance(key,str) or not LABEL.fullmatch(key) or key=="www" or key in seen:
            raise PublicInventoryError("Cle Universe publique invalide/dupliquee")
        seen.add(key);active.append(key)
    proposed=[f"{key}.{DOMAIN}" for key in sorted(active)]
    existing=sorted(set(configured))
    return {"active_keys":sorted(active),"required_aliases":proposed,
            "missing_aliases":[h for h in proposed if h not in existing],
            "preserved_aliases":existing}


def audit_public_inventory(*, fetch=fetch_public, universes=None, worlds=None):
    """Read the canonical anonymous catalogs then probe every ACTIVE PUBLIC World.
    The only front-end deep routes are the two explicitly reported incidents.
    """
    now=datetime.now(timezone.utc).isoformat()
    if universes is None:
        universes=_json(*fetch(f"https://{DOMAIN}/api/control/universes/"))
    if worlds is None:
        worlds=_json(*fetch(f"https://{DOMAIN}/api/control/worlds/"))
    plan=plan_aliases(universes)
    active=set(plan["active_keys"])
    probes=[]
    expected=[]
    for u in sorted(active):
        host=f"{u}.{DOMAIN}"
        probes += [(u,None,"universe",f"https://{host}/api/control/universes/{u}/",None),
                   (u,None,"frontend-root",f"https://{host}/",None)]
    seen=set()
    for row in _catalog(worlds):
        if not _active(row) or row.get("universe_key") not in active:
            continue
        u,w=row["universe_key"],row.get("key")
        if not isinstance(w,str) or not WORLD_KEY.fullmatch(w) or (u,w) in seen:
            raise PublicInventoryError("Cle World publique invalide/dupliquee")
        seen.add((u,w));expected.append((u,w))
        release=row.get("current_release")
        eid=release.get("id") if isinstance(release,dict) else None
        probes.append((u,w,"world-runtime",f"https://{u}.{DOMAIN}/api/u/{u}/w/{w}/runtime/",eid))
        if INCIDENTS.get(u)==w:
            probes.append((u,w,"frontend-incident",f"https://{u}.{DOMAIN}/w/{w}/ethikos/insights?sidebar=ethikos",None))
    def one(spec):
        u,w,kind,url,eid=spec
        result={"universe":u,"world":w,"host":f"{u}.{DOMAIN}","kind":kind,"url":url,"ok":False}
        try:
            if kind=="world-runtime" and (not isinstance(eid,int) or isinstance(eid,bool) or eid<=0):
                raise PublicInventoryError("World public sans release courante")
            content,body=fetch(url,redirect=(kind=="frontend-root"))
            if kind=="universe":
                d=_json(content,body)
                if not isinstance(d,dict) or d.get("key")!=u or not _active(d):
                    raise PublicInventoryError("Identite/etat Universe different")
            elif kind=="world-runtime":
                d=_json(content,body)
                if not isinstance(d,dict) or d.get("architecture_lock")!="KX-UNIVERSES-1" or (d.get("universe") or {}).get("key")!=u or (d.get("world") or {}).get("key")!=w or (d.get("release") or {}).get("id")!=eid:
                    raise PublicInventoryError("Identite/release World differente")
            elif "text/html" not in content.lower():
                raise PublicInventoryError("HTML attendu")
            result["ok"]=True
        except Exception as exc:
            result["error"]=str(exc) if type(exc) is PublicInventoryError else type(exc).__name__
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        checks=list(pool.map(one,probes))
    return {"scope":"anonymous-public-https","checked_at":now,"domain":DOMAIN,"active_universes":sorted(active),
            "active_world_count":len(expected),"required_aliases":plan["required_aliases"],
            "incident_worlds_not_in_public_catalog":[f"{u}/{w}" for u,w in INCIDENTS.items() if (u,w) not in seen],
            "checks":checks,
            "ok":bool(active) and all(r["ok"] for r in checks)}
