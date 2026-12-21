---
doc_id: DOC-12
title: Konnaxion Install Runbook
project: Konnaxion
app_version: v14
param_version: kx-param-2026.04.30
status: draft
owner: Konnaxion Architecture
last_updated: 2026-12-02
depends_on:
  - DOC-00_Konnaxion_Canonical_Variables.md
  - DOC-02_Konnaxion_Capsule_Architecture.md
  - DOC-03_Konnaxion_Capsule_Format.md
  - DOC-04_Konnaxion_Manager_Architecture.md
  - DOC-05_Konnaxion_Agent_Security_Model.md
  - DOC-06_Konnaxion_Network_Profiles.md
  - DOC-07_Konnaxion_Security_Gate.md
  - DOC-08_Konnaxion_Runtime_Docker_Compose.md
  - DOC-09_Konnaxion_Backup_Restore_Rollback.md
related_docs:
  - DOC-10_Konnaxion_Builder_CLI.md
  - DOC-11_Konnaxion_Box_Appliance_Image.md
  - DOC-13_Konnaxion_Threat_Model.md
  - DOC-14_Konnaxion_Operator_Guide.md
  - DOC-16_Konnaxion_Manager_GUI_Technical_Contract.md
  - DOC-17_Konnaxion_GUI_Action_Coverage_Contract.md
  - DOC-17A_Konnaxion_GUI_Action_Payload_Contract.md
  - DOC-19_Konnaxion_GUI_Page_Split_Droplet_Payload_Contract.md
---

# DOC-12 — Konnaxion Install Runbook

<!-- kx-offline-v6:begin -->
> **Complément V6 — mode autonome.** Voir [le contrat offline](RELEASE_AUTONOME_V6.md). Les exemples historiques à tags ou registre ne remplacent pas les références immuables qualifiées du mode offline. Les exigences de signature, admission et reprise demeurent obligatoires.
<!-- kx-offline-v6:end -->


---

## 1. Purpose

This runbook defines the standard installation process for a **Konnaxion Capsule** on a **Konnaxion Box**, local demo server, intranet machine, or hardened VPS.

The goal is plug-and-play operation:

```text
1. Prepare host or boot Konnaxion Box.
2. Open Konnaxion Capsule Manager.
3. Import .kxcap file.
4. Choose network profile.
5. Start instance.
6. Open generated URL.
```

The operator should not manually configure Docker Compose, Traefik, PostgreSQL, Redis, Celery, Django settings, Next.js runtime, certificates, ports, or firewall rules.

For fresh public VPS or Droplet targets, the control plane must be bootstrapped before capsule deployment. In that case, the operator runs the GUI bootstrap action first:

```text
bootstrap_droplet_agent
```

---

## 2. Installation model

The install process creates a **Konnaxion Instance** from a signed **Konnaxion Capsule**.

```text
Konnaxion Capsule (.kxcap)
  ↓ imported by
Konnaxion Capsule Manager
  ↓ controlled through
Konnaxion Agent
  ↓ creates
Konnaxion Instance
```

The capsule is immutable.

The instance is mutable.

```text
Capsule = app images + manifest + profiles + templates + checksums + signature
Instance = secrets + database + media + logs + backups + runtime state
```

A `.kxcap` file is an application artifact. It is not the installer for the Konnaxion Manager, Konnaxion Agent, systemd services, or host control-plane runtime.

---

## 3. Supported installation targets

| Target                     | Use case                           | Default profile    |
| -------------------------- | ---------------------------------- | ------------------ |
| `Konnaxion Box`            | Dedicated plug-and-play machine    | `intranet_private` |
| `Local demo host`          | Developer or demo machine          | `local_only`       |
| `Intranet server`          | School, organization, office LAN   | `intranet_private` |
| `Private remote demo host` | Access through Tailscale/VPN       | `private_tunnel`   |
| `Temporary demo host`      | Short-lived public access          | `public_temporary` |
| `Public VPS`               | Public production-style deployment | `public_vps`       |
| `DigitalOcean Droplet`     | Public VPS-style deployment        | `public_vps`       |

The default must never be public.

```env
KX_NETWORK_PROFILE=intranet_private
KX_EXPOSURE_MODE=private
KX_PUBLIC_MODE_ENABLED=false
```

---

## 4. Existing application stack

Konnaxion v14 uses:

```text
Frontend: Next.js / React / TypeScript
Backend: Django 5.1 + Django REST Framework
Database: PostgreSQL
Background jobs: Celery
Broker/result backend: Redis
Reverse proxy: Traefik
Media/static service: Nginx
Runtime target: Docker Compose
```

The v14 technical reference identifies Konnaxion as a Next.js frontend, Django + DRF backend, PostgreSQL primary database, and Celery + Redis background-processing stack.

The current production Docker environment includes Django, Postgres, Redis, Traefik, Celery worker, Celery beat, Flower, and Nginx for static/media handling.

---

## 5. Security baseline

Every install must follow these rules:

```text
private-by-default
deny-by-default firewall
signed capsules only
secrets generated on install
Traefik-only external entrypoint
PostgreSQL internal only
Redis internal only
Docker socket never exposed
no privileged containers
no host network mode
public temporary mode expires automatically
Konnaxion Agent local-only by default
```

The previous Namecheap VPS incident included malicious Docker containers, miner activity, cron persistence, `/tmp/sshd`, `/dev/shm` executables, a `pakchoi` sudo backdoor attempt, and exposed secrets.

The compromised VPS must not be trusted long-term and should not be cloned.

---

## 6. Ports policy

### 6.1 Public or LAN entrypoints

|  Port | Usage                  | Rule                                            |
| ----: | ---------------------- | ----------------------------------------------- |
| `443` | HTTPS through Traefik  | allowed according to profile                    |
|  `80` | HTTP redirect to HTTPS | allowed for `public_vps`; optional for intranet |
|  `22` | SSH                    | allowed only for maintenance, restricted        |

### 6.2 Forbidden public ports

These ports must never be exposed directly:

```text
3000/tcp  Next.js direct access
5000/tcp  Django/Gunicorn internal
5555/tcp  Flower or dashboard
5432/tcp  PostgreSQL
6379/tcp  Redis
8000/tcp  Django dev/server direct
8765/tcp  Konnaxion Agent API
8714/tcp  Konnaxion Manager API/UI
Docker daemon TCP ports
```

Security notes from the incident recovery plan explicitly identify `3000`, `5555`, `5432`, `6379`, `8000`, and Docker daemon ports as non-public surfaces; public traffic should reach only Traefik on `80/443`.

The Konnaxion Agent health endpoint is local-only on the target host:

```text
http://127.0.0.1:8765/v1/health
```

Do not open `8765` publicly to make GUI checks pass.

---

## 7. Required artifacts

Before installation, the operator must have:

```text
1. Konnaxion Capsule file:
   konnaxion-v14-demo-YYYY.MM.DD.kxcap

2. Konnaxion Capsule Manager installed or preloaded.

3. Konnaxion Agent running on the target host.

4. Docker runtime available.

5. Host with enough memory and disk.

6. Optional:
   - Tailscale account for private tunnel mode.
   - Cloudflare Tunnel credentials for temporary public mode.
   - VPS cloud firewall access for public_vps mode.
```

The capsule file must be produced by **Konnaxion Capsule Builder** and signed before distribution.

### 7.1 Control-plane bootstrap requirement

A `.kxcap` file is an application deployment artifact. It is not the installer for the Konnaxion control plane.

For any target that does not already include a preinstalled Konnaxion control plane, the target must be bootstrapped before capsule import or deployment.

The control plane consists of:

```text
Konnaxion Capsule Manager code
Konnaxion Agent code
Agent runtime/config directory
Shared Manager/Agent state directory
systemd service for Konnaxion Agent
Docker runtime availability
canonical /opt/konnaxion directory layout
```

For public VPS or Droplet deployments, the GUI action is:

```text
bootstrap_droplet_agent
```

This action prepares the remote host over SSH before any capsule deployment action is allowed to succeed.

The bootstrap action must create or validate:

```text
/opt/konnaxion/
/opt/konnaxion/manager/
/opt/konnaxion/agent/
/opt/konnaxion/shared/
/opt/konnaxion/capsules/
/opt/konnaxion/instances/
/opt/konnaxion/backups/
/opt/konnaxion/releases/
```

The Agent must bind only to localhost on the Droplet:

```env
KX_AGENT_HOST=127.0.0.1
KX_AGENT_PORT=8765
```

The Agent healthcheck is:

```text
http://127.0.0.1:8765/v1/health
```

Port `8765` must not be opened publicly. Public application traffic must reach only Traefik on `80/443`.

### 7.2 Bootstrap artifact source

For development builds, `bootstrap_droplet_agent` may copy the current local Konnaxion Capsule Manager repository to:

```text
/opt/konnaxion/manager
```

For production builds, bootstrap should use a trusted release artifact instead of copying a working tree.

The bootstrap artifact must not include:

```text
.git/
.venv/
runtime/
__pycache__/
.pytest_cache/
.mypy_cache/
.ruff_cache/
dist/
build/
local secrets
private SSH keys
tokens
.env files with production secrets
```

---

## 8. Hardware requirements

### 8.1 Minimum

```text
CPU: 2 cores
RAM: 4 GB
Disk: 80 GB SSD
Network: Ethernet preferred
OS: Ubuntu Server LTS or Konnaxion Box image
```

### 8.2 Recommended

```text
CPU: 4+ cores
RAM: 8–16 GB
Disk: 256 GB SSD/NVMe
Network: wired Ethernet
Power: UPS for intranet installations
```

The frontend deployment runbook confirms that `NODE_OPTIONS="--max-old-space-size=4096"` was required to avoid Next.js heap out-of-memory failures during production builds on limited-memory servers.

For capsule installs, the frontend should normally be prebuilt inside the capsule. The memory note remains relevant for build hosts and builder machines.

---

## 9. Host preparation modes

## 9.1 Konnaxion Box mode

This is the preferred plug-and-play mode.

Expected starting point:

```text
Konnaxion Box image already installed
Konnaxion Capsule Manager preinstalled
Konnaxion Agent enabled
Docker installed
Firewall enabled
Default network profile: intranet_private
```

Operator flow:

```text
1. Plug machine into power.
2. Plug Ethernet.
3. Boot.
4. Open Konnaxion Capsule Manager.
5. Import .kxcap.
6. Click Start.
```

No shell access should be required for standard operation.

---

## 9.2 Generic Linux host mode

For a generic Ubuntu/Debian machine:

```bash
sudo apt update
sudo apt upgrade -y

sudo apt install -y \
  ca-certificates \
  curl \
  gnupg \
  ufw \
  fail2ban \
  unattended-upgrades
```

Install Docker according to the approved Konnaxion runtime package or appliance image process.

Enable baseline firewall:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing

sudo ufw allow 443/tcp
sudo ufw allow 80/tcp

sudo ufw enable
sudo ufw status verbose
```

For a pure intranet host, `80/443` may be limited to private LAN ranges by the Agent profile.

---

## 9.3 Public VPS mode

Public VPS mode is not the default.

Use only for `KX_NETWORK_PROFILE=public_vps`.

Minimum baseline:

```text
Ubuntu Server LTS
SSH key only
root SSH restricted or disabled after bootstrap
password SSH disabled
cloud firewall enabled
UFW enabled
Fail2Ban enabled
unattended security updates enabled
provider snapshots/backups enabled
```

Public VPS firewall:

```text
Allow 80/tcp from anywhere
Allow 443/tcp from anywhere
Allow 22/tcp only from admin IP or VPN
Deny everything else
```

The incident recovery guidance recommends a fresh VPS, no disk clone, clean source deploy, verified DB/media restore only, full secret rotation, SSH keys only, password login disabled, cloud firewall + UFW, and only ports `22`, `80`, and `443` public.

---

## 9.4 Public VPS first-time bootstrap mode

A fresh public VPS or Droplet normally does not have Konnaxion Agent or Manager code preinstalled.

Expected starting point for a fresh Droplet:

```text
Ubuntu Server LTS
SSH key access
Docker installed or installable
/opt/konnaxion may or may not exist
Konnaxion Agent not running yet
```

Before `check_droplet_agent`, `copy_capsule_to_droplet`, or `deploy_droplet`, the operator must run:

```text
bootstrap_droplet_agent
```

The bootstrap action must:

```text
1. Connect to the Droplet over SSH.
2. Create the canonical /opt/konnaxion directory layout.
3. Copy or install the trusted Manager/Agent code on the Droplet.
4. Install required Python/runtime tooling.
5. Write a systemd service for Konnaxion Agent.
6. Start Konnaxion Agent.
7. Verify Agent health from inside the Droplet using localhost.
```

The bootstrap action must not:

```text
open Agent port 8765 publicly
publish internal app service ports
disable Security Gate
install arbitrary third-party applications
clone old compromised VPS disks
copy local private keys or secrets into the capsule
```

The required successful healthcheck is:

```bash
curl --fail --max-time 10 http://127.0.0.1:8765/v1/health
```

After bootstrap succeeds, the GUI Droplet workflow is:

```text
1. Check Droplet Agent
2. Copy Capsule to Droplet
3. Deploy Droplet
4. Start Droplet Instance only if needed
```

`Deploy Droplet` owns the normal deployment flow:

```text
prepare remote runtime
check Droplet Agent
import capsule
create or update instance
set public_vps network profile
run Security Gate
start instance
```

---

## 10. First install flow

The standard first-run flow depends on whether the target already has Konnaxion Manager and Konnaxion Agent installed.

### 10.1 Targets with preinstalled Agent

For Konnaxion Box, local demo host, or already-prepared intranet machines:

```text
1. Open Konnaxion Capsule Manager.
2. Select “Import Capsule”.
3. Choose .kxcap file.
4. Manager sends capsule to Konnaxion Agent.
5. Agent verifies signature.
6. Agent validates manifest.
7. Agent loads approved images.
8. Agent creates instance directory.
9. Agent creates canonical backup root.
10. Agent generates secrets.
11. Operator chooses network profile.
12. Agent runs Security Gate.
13. Agent starts runtime.
14. Agent runs migrations.
15. Agent runs healthchecks.
16. Agent creates and verifies initial backup.
17. Manager displays URL, status and backup health.
```

### 10.2 Fresh public VPS or Droplet

For a fresh public VPS or Droplet, the control plane must be bootstrapped first:

```text
1. Open local Konnaxion Capsule Manager.
2. Go to Targets.
3. Configure Droplet target.
4. Go to Deploy.
5. Run Bootstrap Droplet Agent.
6. Run Check Droplet Agent.
7. Build and verify .kxcap if not already done.
8. Run Copy Capsule to Droplet.
9. Run Deploy Droplet.
10. Open generated public URL.
```

The operator should only provide:

```text
Instance name
Target mode or network profile
Admin account option
Droplet host
SSH user
SSH key path
Remote KX root
Remote capsule directory
Domain
Explicit public VPS confirmation
```

Everything else is automatic.

Install is complete only when:

```text
Konnaxion Agent healthcheck passes
capsule verification passes
Security Gate is PASS
runtime starts successfully
healthchecks pass
backup root exists
initial backup is created and verified
public URL resolves when public_vps is selected
```

---

## 11. Import capsule

### 11.1 UI path

```text
Konnaxion Capsule Manager
  → Capsules
  → Import Capsule
  → Select .kxcap
```

### 11.2 CLI equivalent

```bash
kx capsule import ./konnaxion-v14-demo-2026.04.30.kxcap
```

Expected result:

```text
Capsule imported
Signature: PASS
Manifest: PASS
Images: PASS
Capsule state: ready
```

If signature verification fails:

```text
State: security_blocked
Action: reject capsule
```

Do not provide an override button in normal UI.

---

## 12. Create instance

### 12.1 UI path

```text
Konnaxion Capsule Manager
  → Capsules
  → konnaxion-v14-demo-2026.04.30
  → Create Instance
```

Required fields:

```text
Instance name: demo-001
Network profile: intranet_private
Admin account: auto-generate or user-provided
```

### 12.2 CLI equivalent

```bash
kx instance create \
  --capsule konnaxion-v14-demo-2026.04.30 \
  --instance demo-001 \
  --network intranet_private
```

Expected instance path:

```text
/opt/konnaxion/instances/demo-001/
├── env/
├── postgres/
├── redis/
├── media/
├── logs/
├── backups/
└── state/
```

---

## 13. Secret generation

During instance creation, the Agent generates:

```text
DJANGO_SECRET_KEY
POSTGRES_PASSWORD
internal service tokens
admin bootstrap token
profile-specific hostnames
local TLS material if needed
```

The capsule must contain only templates, never real secrets.

Example generated env target:

```text
/opt/konnaxion/instances/demo-001/env/.django
/opt/konnaxion/instances/demo-001/env/.postgres
/opt/konnaxion/instances/demo-001/env/.frontend
```

If installing after a compromised server incident, rotate:

```text
SSH keys
deploy passwords
DJANGO_SECRET_KEY
POSTGRES_PASSWORD
DATABASE_URL
Neon/database credentials
Django admin passwords
API keys
tokens
private keys
```

The recovery notes specifically instruct rotating these credentials and avoiding `.env` leaks in logs or chat.

---

## 14. Choose network profile

Supported profiles:

```text
local_only
intranet_private
private_tunnel
public_temporary
public_vps
offline
```

### 14.1 local_only

```text
URL: https://localhost
Exposure: same machine only
Ports: localhost only
```

### 14.2 intranet_private

```text
URL: https://konnaxion.local or generated LAN hostname
Exposure: private LAN only
Ports: 443 on LAN
Public Internet: no
```

### 14.3 private_tunnel

```text
URL: private tunnel hostname
Exposure: VPN/tailnet only
Router ports: none
Public Internet: no
```

### 14.4 public_temporary

```text
URL: temporary public tunnel
Expiration: required
Authentication: recommended
Router ports: none
```

### 14.5 public_vps

```text
URL: https://domain
Exposure: public 80/443 through Traefik only
Cloud firewall: required
SSH hardening: required
Agent API: localhost-only
```

### 14.6 offline

```text
URL: local only or none
Network: disabled except internal container network
```

---

## 15. Security Gate

Before start, the Agent must run:

```bash
kx security check demo-001
```

Required checks:

```text
capsule_signature
image_checksums
manifest_schema
secrets_present
secrets_not_default
firewall_enabled
dangerous_ports_blocked
postgres_not_public
redis_not_public
docker_socket_not_mounted
no_privileged_containers
no_host_network
allowed_images_only
admin_surface_private
backup_configured
agent_local_only
```

Allowed statuses:

```text
PASS
WARN
FAIL_BLOCKING
SKIPPED
UNKNOWN
```

Start is allowed only if all critical checks return:

```text
PASS
SKIPPED
```

Start must be blocked if any critical check returns:

```text
FAIL_BLOCKING
UNKNOWN
```

---

## 16. Start instance

### 16.1 UI path

```text
Konnaxion Capsule Manager
  → Instances
  → demo-001
  → Start
```

### 16.2 CLI equivalent

```bash
kx instance start demo-001
```

Expected lifecycle:

```text
verifying
starting
migrating
healthchecking
running
```

Expected services:

```text
traefik
frontend-next
django-api
postgres
redis
celeryworker
celerybeat
media-nginx
```

Optional/private:

```text
flower
```

---

## 17. Runtime startup sequence

The Agent must start services in this order:

```text
1. Create Docker networks.
2. Create volumes.
3. Start postgres.
4. Start redis.
5. Run database readiness check.
6. Run Django migrations.
7. Start django-api.
8. Start celeryworker.
9. Start celerybeat.
10. Start media-nginx.
11. Start frontend-next.
12. Start traefik.
13. Run healthchecks.
14. Mark instance running.
```

Production capsule installs must run:

```bash
python manage.py migrate
```

They must not run:

```bash
python manage.py makemigrations
```

Migration files must already be included in the capsule.

The existing backend workflow confirms the required operational pattern: build/start Docker services, generate migrations during development, apply `migrate`, verify service status, and optionally create a superuser. For capsule runtime, only `migrate` belongs in the install path.

---

## 18. Verify installation

### 18.1 Manager UI

Expected status:

```text
Instance: demo-001
State: running
Network profile: intranet_private
Exposure: private
Security Gate: PASS
Healthchecks: PASS
Backup: PASS
Backup root: /opt/konnaxion/backups/demo-001
Public mode: disabled
```

For public VPS or Droplet mode:

```text
Instance: demo-001
State: running
Network profile: public_vps
Exposure: public
Security Gate: PASS
Healthchecks: PASS
Backup: PASS
Public URL: https://<domain>
Agent API: local-only
```

The install is not complete if backup status is missing, unverified, failed, quarantined, or unknown.

### 18.2 CLI

```bash
kx instance status demo-001
kx security check demo-001
kx instance logs demo-001 --tail 100
```

Expected services:

```text
traefik: healthy
frontend-next: healthy
django-api: healthy
postgres: healthy
redis: healthy
celeryworker: healthy
celerybeat: healthy
media-nginx: healthy
```

### 18.3 Initial backup validation

A first verified backup must exist after install.

```bash
kx instance backup demo-001 --class manual
kx backup list demo-001
kx backup verify <BACKUP_ID>
```

Expected backup state:

```text
Backup status: verified
Backup class: manual
Backup root: /opt/konnaxion/backups/demo-001/
Security Gate: PASS
Secrets included: false
Forbidden paths included: false
```

The Manager UI should show:

```text
Backup health: PASS
Last backup: <timestamp>
Restore readiness: PASS
```

### 18.4 HTTP checks

For local mode:

```bash
curl -k -I https://localhost/
curl -k -I https://localhost/api/
curl -k -I https://localhost/admin/
```

For intranet mode:

```bash
curl -k -I https://konnaxion.local/
curl -k -I https://konnaxion.local/api/
curl -k -I https://konnaxion.local/admin/
```

For public VPS mode:

```bash
curl -I https://<KONNAXION_PUBLIC_HOST>/
curl -I https://<KONNAXION_PUBLIC_HOST>/api/
curl -I https://<KONNAXION_PUBLIC_HOST>/admin/
```

The legacy deployment guide expects `/` to route to Next.js, `/api/` to Django, `/admin/` to Django admin, and `/media/` to the media service.

---

## 19. Verify blocked ports

Run:

```bash
sudo ss -tulpen
```

There must be no public listeners for:

```text
0.0.0.0:3000
0.0.0.0:5000
0.0.0.0:5555
0.0.0.0:5432
0.0.0.0:6379
0.0.0.0:8000
0.0.0.0:8765
0.0.0.0:8714
```

For `public_vps`, expected external exposure:

```text
0.0.0.0:80
0.0.0.0:443
restricted:22
```

For `intranet_private`, expected exposure is profile-specific and should be LAN-only.

The Konnaxion Agent may listen on:

```text
127.0.0.1:8765
```

The Konnaxion Manager may listen locally on:

```text
127.0.0.1:8714
```

Neither Manager nor Agent should be public on a production VPS.

---

## 20. Admin bootstrap

During first install, the operator chooses one of:

```text
Auto-generate admin account
Create admin account manually
Import admin bootstrap file
```

### 20.1 Auto-generate

The Agent creates:

```text
username: generated or provided
temporary password: generated once
must_change_password: true
```

The Manager displays the temporary password once.

### 20.2 Manual CLI fallback

```bash
kx instance exec demo-001 django-api -- python manage.py createsuperuser
```

This should be hidden from standard users and used only by operators.

---

## 21. Backup configuration

Backups must be enabled by default.

```env
KX_BACKUP_ENABLED=true
KX_BACKUP_RETENTION_DAYS=14
KX_BACKUP_ROOT=/opt/konnaxion/backups
```

### 21.1 Canonical backup storage

Canonical backup storage:

```text
/opt/konnaxion/backups/<KX_INSTANCE_ID>/
```

Example:

```text
/opt/konnaxion/backups/demo-001/
├── daily/
├── weekly/
├── monthly/
├── pre-update/
├── pre-restore/
└── manual/
```

The instance-local backup directory is not the canonical storage root. It may exist only as a pointer, cache or state directory:

```text
/opt/konnaxion/instances/<KX_INSTANCE_ID>/backups/
```

### 21.2 Backup directory creation

During install, the Agent must create and validate:

```bash
sudo mkdir -p /opt/konnaxion/backups/demo-001/{daily,weekly,monthly,pre-update,pre-restore,manual}
sudo chown -R kx-agent:konnaxion /opt/konnaxion/backups/demo-001
sudo chmod -R 750 /opt/konnaxion/backups/demo-001
```

The exact user/group may vary by appliance implementation, but the directory must not be world-readable.

### 21.3 Backup contents

Backup contents:

```text
PostgreSQL logical dump
media files
instance metadata
redacted env metadata without secret values
capsule reference
manifest reference
network profile
Security Gate result
healthcheck result
checksums
```

### 21.4 Forbidden backup contents

Do not back up:

```text
/tmp
/dev/shm
host crontabs
unknown systemd services
old authorized_keys
old sudoers files
unknown Docker volumes
Docker daemon state
old compromised disk images
plaintext secrets
```

The incident recovery rule is that backups must recover application data, not preserve malware or host persistence.

### 21.5 Initial verified backup

After the first successful install, the Agent must create a first verified backup.

```bash
kx instance backup demo-001 --class manual
kx backup verify <BACKUP_ID>
```

Expected output:

```text
Backup created:
backup_id: demo-001_YYYYMMDD_HHMMSS_manual
backup_root: /opt/konnaxion/backups/demo-001/manual/demo-001_YYYYMMDD_HHMMSS_manual
status: verified
```

The Manager UI must show:

```text
Backup health: PASS
Last backup: <timestamp>
Restore readiness: PASS
```

A Konnaxion Instance is not considered fully installed until backup verification passes.

---

## 22. Update instance

For the implemented lifecycle (2026-12-02), see [SAFE_INSTANCE_UPDATE_LIFECYCLE](SAFE_INSTANCE_UPDATE_LIFECYCLE.md) and [Agent configuration and recovery](AGENT_NATIVE_CONFIG_AND_RECOVERY.md).

1. Require an existing instance, a distinct imported signed/checksum-verified capsule, existing canonical credentials and valid Agent settings.
2. Preserve existing network profile, exposure, host, aliases and expiry. Snapshot generated control files in memory; create and verify the mandatory pre-update logical backup before rewriting controls.
3. Render controls and run the mandatory Security Gate (PASS or non-blocking WARN with evidence). A preparation failure restores captured controls, or reports recovery required if restoration fails.
4. Direct Agent update invokes guarded start: load capsule images, enforce release admission, recreate without deleting volumes, authenticate from a one-off Django service and run migrations without fresh-only repair; start services and run readiness and authenticated SQL probes on API, worker and beat.
5. Report `completed` only after successful start and qualification. The Manager's `prepare_only=true` path returns `prepared` and subsequently owns network, gate and start operations; preparation is not activation.
6. If start fails, return `recovery_required`, retain the verified backup and require controlled operator recovery. Do not automatically restore data or restart old images against a potentially changed schema. Do not blindly retry a timeout. Compose metadata identifies the prepared target, not necessarily the running capsule.

No durable cross-request transaction or automatic post-start rollback is implemented by these overlays.

```bash
kx instance update demo-001 --capsule <CAPSULE_FILE>.kxcap
```

Use the actual capsule path, already imported and verified. Do not use `--skip-backup`; it is rejected by the Agent for updates. No automatic rollback option is implemented in this CLI. For the local direct Agent contract, see DOC-17A.

---

## 23. Rollback instance

Manual rollback:

```bash
kx instance rollback demo-001
```

Rollback flow:

```text
1. Stop failed services.
2. Restore previous capsule pointer.
3. Restore previous runtime config if needed.
4. Restore DB backup if migration is not backward-compatible.
5. Start previous stack.
6. Run healthchecks.
7. Mark running or degraded.
```

Rollback is only safe if the previous backup exists and the database migration is either backward-compatible or restored.

---

## 24. Public temporary mode

Public temporary mode is for short external demos only.

Rules:

```text
KX_PUBLIC_MODE_ENABLED=true
KX_PUBLIC_MODE_EXPIRES_AT required
authentication recommended
automatic expiration required
manual permanent public exposure forbidden
```

Start temporary access:

```bash
kx network set-profile demo-001 public_temporary \
  --duration-hours 2
```

Expected:

```text
Temporary public URL generated
Expiration set
Security Gate passed
```

After expiration:

```text
Public tunnel closed
KX_PUBLIC_MODE_ENABLED=false
Network profile returns to previous private profile
```

---

## 25. Public VPS mode

Public VPS mode is for real public deployment.

Preconditions:

```text
fresh VPS
not cloned from compromised server
cloud firewall configured
SSH key-only authentication
password login disabled
root login restricted or disabled after bootstrap
UFW enabled
Fail2Ban enabled
unattended upgrades enabled
backups/snapshots enabled
Konnaxion Agent running on localhost only
```

The new deployment must not reuse old secrets or old server state.

The recovery plan recommends clean Git/source deployment, verified DB dump/media only, full secret rotation, firewall before app exposure, and validating access only through `80/443`.

### 25.1 Public VPS control-plane bootstrap

A fresh VPS must be bootstrapped before the first capsule deployment.

Required GUI flow:

```text
Targets
  → Set Droplet Target

Deploy
  → Bootstrap Droplet Agent
  → Check Droplet Agent
  → Copy Capsule to Droplet
  → Deploy Droplet
```

The bootstrap action must use SSH and must not require public access to Agent port `8765`.

Expected post-bootstrap check from inside the Droplet:

```bash
curl --fail --max-time 10 http://127.0.0.1:8765/v1/health
```

Expected public check from outside the Droplet:

```text
http://<droplet-ip>:8765/v1/health must not be reachable
```

---

## 26. Uninstall instance

Stop instance:

```bash
kx instance stop demo-001
```

Create final backup:

```bash
kx instance backup demo-001
```

Remove instance:

```bash
kx instance remove demo-001
```

The Manager must clearly distinguish:

```text
Remove instance but keep backups
Remove instance and delete backups
```

Default:

```text
keep backups
```

---

## 27. Decommission host

For a host that is no longer trusted:

```text
1. Export verified DB dump.
2. Export required media only.
3. Copy backups off-host.
4. Rotate secrets.
5. Destroy VPS or wipe disk.
6. Do not reuse Docker volumes.
7. Do not reuse SSH keys.
8. Do not reuse authorized_keys.
9. Do not reuse crontabs.
10. Do not reuse systemd services.
```

For compromised hosts, never create a new Konnaxion Box image from that disk.

---

## 28. Troubleshooting

## 28.1 Capsule import fails

Symptoms:

```text
Signature: FAIL_BLOCKING
Manifest: FAIL_BLOCKING
Image checksum mismatch
```

Action:

```text
Reject capsule.
Do not start instance.
Rebuild capsule from trusted source.
```

---

## 28.2 Security Gate blocks start

Check:

```bash
kx security check demo-001
```

Common causes:

```text
dangerous port exposed
Docker socket mounted
unknown image found
Postgres exposed publicly
Redis exposed publicly
firewall disabled
public mode missing expiration
Agent API exposed publicly
```

Action:

```text
Fix profile or capsule.
Re-run Security Gate.
Do not bypass.
```

---

### Windows local preflight (2026-12-02)

Use PS7 with explicit absolute checkout/runtime paths and trusted key path, `uv run --offline` from the Manager checkout. Test in an isolated process/session without inherited `KX_ROOT` / `KX_RUNTIME_ROOT` when testing default paths. Restore session variables after tests. Stop only the local Agent/Manager processes and restart via `StartCapsuleManager.bat` after source fixes; compare `/v1/agent/info` root as a native normalized path, not raw string. Verify signature strictly before import (DOC-10). Never use development Compose to repair a managed runtime. If prepared activation fails, follow DOC-14 §16.2; do not retry automatically.

## 28.3 Database migration fails

Check logs:

```bash
kx instance logs demo-001 --service django-api --tail 200
kx instance logs demo-001 --service postgres --tail 200
```

Action:

```text
Stop update.
Keep backup.
Rollback if needed.
Do not run makemigrations on target host.
```

---

## 28.4 Frontend fails healthcheck

Check:

```bash
kx instance logs demo-001 --service frontend-next --tail 200
```

Possible causes:

```text
bad baked API URL
missing production build
memory-related build problem on builder
```

The legacy frontend runbook notes that production frontend values are baked at build time and that `.next/BUILD_ID` must exist before starting Next.js.

In capsule mode, frontend should be prebuilt during capsule build.

---

## 28.5 Public URL works but API fails

Check routing:

```bash
curl -I https://<HOST>/
curl -I https://<HOST>/api/
curl -I https://<HOST>/admin/
curl -I https://<HOST>/media/
```

Expected routing:

```text
/        -> frontend-next
/api/    -> django-api
/admin/  -> django-api
/media/  -> media-nginx
```

If `/api/` fails, inspect:

```bash
kx instance logs demo-001 --service traefik --tail 200
kx instance logs demo-001 --service django-api --tail 200
```

---

## 28.6 Suspicious host state

Run host inspection:

```bash
echo "== users =="
cut -d: -f1,3,7 /etc/passwd | sort

echo "== sudoers =="
sudo ls -la /etc/sudoers.d
sudo grep -R . /etc/sudoers.d /etc/sudoers 2>/dev/null

echo "== cron =="
sudo crontab -l || true
crontab -l || true
sudo ls -la /etc/cron.* /var/spool/cron/crontabs 2>/dev/null

echo "== suspicious tmp/shm =="
sudo find /tmp /dev/shm -maxdepth 2 -type f -executable -ls 2>/dev/null

echo "== ports =="
sudo ss -tulpen

echo "== docker =="
docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || true
docker images 2>/dev/null || true
```

Look for:

```text
amco_*
negoroo/amco
supportxmr
rx/0
/tmp/sshd
pakchoi
/dev/shm executable files
unexpected crontabs
unexpected sudoers files
unknown Docker containers
```

These indicators match the previous compromise pattern.

---

## 28.7 Droplet Agent check fails

Symptoms:

```text
Check Droplet Agent failed
curl to public <droplet-ip>:8765 times out
curl to 127.0.0.1:8765 on the Droplet fails
no konnaxion-agent systemd service
/opt/konnaxion/agent missing
/opt/konnaxion/manager missing
/opt/konnaxion/shared missing
```

Meaning:

```text
The Droplet control plane has not been bootstrapped.
```

Action:

```text
Run Bootstrap Droplet Agent from the Manager GUI Deploy page.
```

Do not fix this by opening port `8765` publicly.

Expected successful local Droplet healthcheck:

```bash
curl --fail --max-time 10 http://127.0.0.1:8765/v1/health
```

Expected external state:

```text
http://<droplet-ip>:8765/v1/health is not reachable publicly
```

---

## 29. Standard install checklist

Before install:

```text
[ ] Host is fresh or trusted.
[ ] Host is not cloned from compromised VPS.
[ ] Konnaxion Capsule Manager installed or available locally.
[ ] Konnaxion Agent running on target host or bootstrap action available.
[ ] Docker runtime available.
[ ] Firewall enabled.
[ ] .kxcap file available.
[ ] Capsule source trusted.
```

For fresh public VPS or Droplet targets:

```text
[ ] Droplet target configured in Manager GUI.
[ ] SSH key path exists on local Manager host.
[ ] Remote KX root configured.
[ ] Remote capsule directory configured.
[ ] Domain configured.
[ ] Public VPS confirmation checked.
[ ] Bootstrap Droplet Agent completed.
[ ] Check Droplet Agent completed.
[ ] Agent is reachable on target localhost.
[ ] Agent port 8765 is not public.
```

During install:

```text
[ ] Capsule imported.
[ ] Signature PASS.
[ ] Manifest PASS.
[ ] Images PASS.
[ ] Instance created.
[ ] Secrets generated.
[ ] Network profile selected.
[ ] Security Gate PASS.
[ ] Runtime started.
[ ] Migrations applied.
[ ] Healthchecks PASS.
[ ] Initial backup PASS.
```

After install:

```text
[ ] URL opens.
[ ] /api/ responds.
[ ] /admin/ responds.
[ ] /media/ responds if media is present.
[ ] No dangerous ports public.
[ ] Agent API is not public.
[ ] Manager API is not public.
[ ] Backup root created.
[ ] Initial backup created.
[ ] Initial backup verified.
[ ] Manager UI shows Backup health PASS.
[ ] Admin account created.
[ ] Public mode disabled unless explicitly required.
[ ] Logs show no secret leakage.
```

---

## 30. Operator quick path

For standard intranet install:

```bash
kx capsule import ./konnaxion-v14-demo-2026.04.30.kxcap

kx instance create \
  --capsule konnaxion-v14-demo-2026.04.30 \
  --instance demo-001 \
  --network intranet_private

kx security check demo-001

kx instance start demo-001

kx instance status demo-001

kx instance backup demo-001 --class manual
kx backup list demo-001
kx backup verify <BACKUP_ID>
```

Expected final state:

```text
Instance: demo-001
State: running
Network profile: intranet_private
Exposure: private
Security Gate: PASS
Backup health: PASS
Restore readiness: PASS
URL: https://konnaxion.local or generated LAN URL
```

### 30.1 GUI quick path for fresh Droplet

```text
1. Start local Agent and Manager.
2. Open http://127.0.0.1:8714/ui.
3. Go to Capsules.
4. Build capsule using Public VPS profile.
5. Verify capsule.
6. Go to Targets.
7. Set Droplet Target.
8. Go to Deploy.
9. Bootstrap Droplet Agent.
10. Check Droplet Agent.
11. Copy Capsule to Droplet.
12. Deploy Droplet.
13. Open generated public URL.
```

Expected final state:

```text
Instance: demo-001
State: running
Network profile: public_vps
Exposure: public
Security Gate: PASS
Backup health: PASS
Restore readiness: PASS
URL: https://<domain>
Agent API: localhost-only
Public ports: 80, 443, restricted 22 only
```

---

## 31. Non-goals

This runbook does not cover:

```text
Building a capsule from source
Changing application code
Writing migrations
Designing Docker images
Generic Docker hosting
Kubernetes deployment
Recovering secrets from compromised hosts
Cloning old VPS disks
Running arbitrary third-party apps
Opening Konnaxion Agent publicly
Using public Agent API as a deployment transport
```

Those are covered by other documents or explicitly out of scope.

---

## 32. Summary

The Konnaxion install process must be:

```text
plug-and-play
private-by-default
security-gated
capsule-driven
repeatable
rollback-capable
operator-safe
bootstrap-aware for fresh VPS targets
```

The canonical install path is:

```text
Bootstrap target control plane when missing
Verify Konnaxion Agent health
Import signed .kxcap
Create Konnaxion Instance
Generate secrets
Choose network profile
Run Security Gate
Start Docker Compose runtime
Apply migrations
Run healthchecks
Create backup root
Create and verify initial backup
Display URL
```

The user should configure only:

```text
Instance name
Target mode or network profile
Admin account option
Droplet connection details only when using public_vps/Droplet mode
```

Everything else is handled by the **Konnaxion Capsule Manager** and **Konnaxion Agent**.
