"""Explicit, staged Agent maintenance. Never called by GO LIVE.

The two source archives are generated from clean main and checked again on
the VPS. No database, Compose instance files, key rotation or Docker command
is performed. Requires the existing private systemd service and uv.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import tarfile
import tempfile
import uuid
from typing import Any, Mapping

from kx_manager.ui.droplet_bootstrap import _make_manager_bootstrap_archive, _project_root


def _diag_archive(root: Path) -> Path:
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise RuntimeError("Diag maintenance requires clean main")
    fd, name = tempfile.mkstemp(prefix="kxdiag-v67-", suffix=".tar.gz")
    os.close(fd)
    path = Path(name)
    try:
        subprocess.run(["git", "-C", str(root), "-c", "tar.umask=0022", "archive", "--format=tar.gz",
                        "--output=" + str(path), "HEAD"], check=True)
        with tarfile.open(path) as tar:
            names = set()
            for row in tar:
                parts = row.name.rstrip("/").split("/")
                if (any(x in ("", ".", "..", ".git", ".venv", ".env", "agent.token") for x in parts)
                        or "\\" in row.name or row.name.startswith("/") or row.mode & 0o022
                        or not (row.isfile() or row.isdir()) or row.name in names
                        or parts[-1].lower().endswith((".pem", ".key", ".p12", ".pfx"))):
                    raise RuntimeError("Unsafe Diag archive member")
                names.add(row.name)
            if not {"pyproject.toml", "assurance/pep.py", "assurance/reinforced.py"} <= names:
                raise RuntimeError("Diag V6.7 implementation is missing")
        return path
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def refresh_command(root: str, label: str, ma: str, da: str, mh: str, dh: str) -> str:
    q = shlex.quote
    # New directory and relocatable venv. The final service always uses the
    # existing canonical manager path, token and unit. Failure during staging
    # leaves live Agent unchanged; on failed cutover restore old directory.
    return f"""set -Eeuo pipefail
umask 022
R={q(root)}
LABEL={q(label)}
MA={q(ma)}
DA={q(da)}
LIVE="$R/manager"
STAGE="$R/agent-refresh-$LABEL"
M="$STAGE/manager"
D="$STAGE/diag"
OLD="$STAGE/previous-manager"

test -d "$R"
  test ! -L "$R"
test "$(stat -c %u "$R")" = 0
mode=$(stat -c %a "$R"); (( (8#$mode & 022) == 0 ))
test -d "$LIVE"
  test ! -L "$LIVE"
test "$(stat -c %u "$LIVE")" = 0
mode=$(stat -c %a "$LIVE"); (( (8#$mode & 022) == 0 ))
test -s "$LIVE/agent.token"
  test ! -L "$LIVE/agent.token"
test -x /usr/local/bin/uv
systemctl is-active --quiet konnaxion-agent
test "$(systemctl show -p User --value konnaxion-agent)" = kx-agent
test "$(systemctl show -p WorkingDirectory --value konnaxion-agent)" = "$LIVE"
systemctl show -p ExecStart --value konnaxion-agent | grep -F -- "$LIVE/.venv/bin/kx-agent run" >/dev/null
for prop in ExecStartPre ExecStartPost ExecStop ExecStopPost ExecCondition PropagatesStopTo ConsistsOf BoundBy RequiredBy OnFailure; do
  test -z "$(systemctl show -p "$prop" --value konnaxion-agent)"
done
KEY="$R/agent/keys/capsule-signing-public.pem"
test -f "$KEY"
  test ! -L "$KEY"
key_before=$(sha256sum "$KEY")
test ! -e "$STAGE"
mkdir -m 0750 "$STAGE"
chgrp kx-agent "$STAGE"
mkdir -m 0755 "$M" "$D"
test -f "$MA"
  test ! -L "$MA"
  test -f "$DA"
  test ! -L "$DA"
install -m 0600 "$MA" "$STAGE/manager.tar.gz"
install -m 0600 "$DA" "$STAGE/diag.tar.gz"
printf '%s  %s\\n%s  %s\\n' {q(mh)} "$STAGE/manager.tar.gz" {q(dh)} "$STAGE/diag.tar.gz" | sha256sum -c -
tar --no-same-owner --no-same-permissions -xzf "$STAGE/manager.tar.gz" -C "$M"
tar --no-same-owner --no-same-permissions -xzf "$STAGE/diag.tar.gz" -C "$D"
echo 'STAGING relocatable Agent environment'
cd "$M"
/usr/local/bin/uv venv --relocatable .venv
UV_PROJECT_ENVIRONMENT="$M/.venv" /usr/local/bin/uv sync --locked --no-dev --no-editable
/usr/local/bin/uv pip install --python "$M/.venv/bin/python" --no-deps "$D"
/usr/local/bin/uv pip check --python "$M/.venv/bin/python"
if test -e "$M/.venv/.lock"; then
  test -f "$M/.venv/.lock"
  test ! -L "$M/.venv/.lock"
  test "$(stat -c %u:%h "$M/.venv/.lock")" = 0:1
  chmod 0600 "$M/.venv/.lock"
fi
test -z "$(find "$M" "$D" -xdev \\( -type f -o -type d \\) \\( ! -user root -o -perm /022 \\) -print -quit)"
cd "$STAGE"
mv "$M" "$STAGE/relocation-probe"
P="$STAGE/relocation-probe"
runuser -u kx-agent -- "$P/.venv/bin/kx-agent" --help >/dev/null
runuser -u kx-agent -- "$P/.venv/bin/python" -I -c 'import kx_agent.api, assurance.pep, assurance.reinforced, kx_shared.offline_images'
mv "$P" "$M"
install -o kx-agent -g kx-agent -m 0600 "$LIVE/agent.token" "$M/agent.token"
chgrp kx-agent "$M"
chmod 0750 "$M"
echo 'CUTOVER Agent only; no application actions'
cd "$R"
stopped=0
switched=0
rollback() {{
 rc=$?
 trap - ERR
 if test "$stopped" = 1; then
   systemctl stop konnaxion-agent || true
   if test "$switched" = 1
  test -d "$LIVE"; then mv "$LIVE" "$STAGE/failed-manager"; fi
   if test -d "$OLD"
  test ! -e "$LIVE"; then mv "$OLD" "$LIVE"; fi
   if test -d "$LIVE"; then systemctl start konnaxion-agent || true; fi
 fi
 echo "AGENT_REFRESH_FAILED rc=$rc stage=$STAGE" >&2
 exit "$rc"
}}
trap rollback ERR
stopped=1
systemctl stop konnaxion-agent
mv "$LIVE" "$OLD"
mv "$M" "$LIVE"
switched=1
systemctl start konnaxion-agent
valid=0
for i in $(seq 1 30); do
 if curl -fsS --max-time 3 http://127.0.0.1:8765/v1/agent/info | "$LIVE/.venv/bin/python" -c 'import sys,json; assert json.load(sys.stdin).get("release_contract")=="native-v67"'; then valid=1; break; fi
 sleep 2
done
test "$valid" = 1
systemctl is-active --quiet konnaxion-agent
test "$(sha256sum "$KEY")" = "$key_before"
trap - ERR
rm -f -- "$MA" "$DA"
echo "AGENT_REFRESH_OK recovery=$OLD"
"""


def refresh_agent(client: Any, payload: Mapping[str, Any]) -> dict[str, Any]:
    if not client.check_droplet_agent(**payload).get("ok"):
        return {"ok": False, "message": "Stage refresh requires the existing healthy Agent; no bootstrap fallback."}
    m = _make_manager_bootstrap_archive()
    d = None
    try:
        d = _diag_archive(_project_root().parent / "KonnaxionDiag")
        label = uuid.uuid4().hex
        ma, da = "/tmp/kx-v67-" + label + "-manager.tar.gz", "/tmp/kx-v67-" + label + "-diag.tar.gz"
        for p, target in ((m, ma), (d, da)):
            result = client._scp_file_to_path(payload, p, target, timeout_seconds=600)
            if not result.get("ok"):
                return result
        command = refresh_command(str(payload["remote_kx_root"]), label, ma, da,
                                  hashlib.sha256(m.read_bytes()).hexdigest(), hashlib.sha256(d.read_bytes()).hexdigest())
        result = client._ssh_privileged(payload, command, timeout_seconds=1800, success_message="Agent refreshed.")
        if result.get("ok") and "AGENT_REFRESH_OK" not in str(result.get("stdout") or ""):
            return {"ok": False, "message": "No Agent cutover receipt"}
        return result
    finally:
        m.unlink(missing_ok=True)
        if d is not None:
            d.unlink(missing_ok=True)
