<!-- koa-multilingual-v6-20261129:begin -->
> **Référence de développement multilingue :** [Architecture multilingue du dépôt](docs/MULTILINGUE_ARCHITECTURE.md). Elle décrit le fonctionnement cible achevé et prévaut sur les anciennes orientations linguistiques. Les [adaptations et vérifications du code](docs/CODE_A_METTRE_A_JOUR_MULTILINGUE.md) sont suivies séparément. Les états de version, preuves historiques, verrous et contrats d’exécution propriétaires restent inchangés.
<!-- koa-multilingual-v6-20261129:end -->

> **Compatibilité Universes imbriqués V3 / Capsule Builder** : voir

> **Branch 08 target-system alignment:** see [docs/BRANCH08_RELEASE_ADMISSION.md](docs/BRANCH08_RELEASE_ADMISSION.md) for verified local interoperability tests, explicit authority boundaries, and unresolved deployment gates. This note does not confer release or host permissions.
> [README_UNIVERSES_NESTED_V3_CAPSULE.md](README_UNIVERSES_NESTED_V3_CAPSULE.md).
> Ce correctif aligne les catalogues sous `Konnaxion_Worlds/universes` et
> leur montage dans les capsules; il n'exécute pas de GO LIVE.

# Konnaxion Capsule Manager — Netcup Clean Rebuild / GO LIVE

<!-- kx-offline-v6:begin -->
> **Alignement offline V6 (20 décembre 2026).** Voir [le contrat et le parcours de release](docs/RELEASE_AUTONOME_V6.md) et [les preuves datées](docs/QUALIFICATION_OFFLINE_V6_2026-12-20.md). Le mode historique de registre n'est pas supprimé ; le mode autonome distinct a été testé localement et doit être intégré à main par le pack de promotion ; aucune admission de production.
<!-- kx-offline-v6:end -->


New pre-production workflow for a freshly reinstalled Netcup VPS:

- provider-side Format/Reinstall entry point and instructions;
- independent SSH host-key fingerprint scan/verification;
- automatic root-password bootstrap fallback via local `KX_NETCUP_ROOT_PASSWORD` when the fresh image did not receive the selected SSH key;
- automatic `kx-admin` creation with generated strong password;
- password saved only to the local Manager `.env` as `KX_NETCUP_KXADMIN_PASSWORD`;
- trusted SSH public key installation and key-only SSH;
- root SSH and SSH password authentication disabled after `kx-admin`/sudo verification;
- GO LIVE blocked in both UI and backend until the prepared host/user/fingerprint match;
- command failure diagnostics redact URI credentials before persistence.

See [Netcup pre-production and verification checklist](docs/NETCUP_PREPRODUCTION_CHECKLIST.md) for documented preparation and outstanding release gates. No GO LIVE or host qualification is implied by this README.

---

## Local managed-runtime evidence — 2026-12-02

Five source overlays are installed and the latest Windows suite passed 160 tests. Real capsule signing/import succeeded; activation failed before container recreation and is not yet qualified. Read the [dated ledger](docs/QUALIFICATION_2026-12-02.md), [runtime contract](docs/DOC-08_Konnaxion_Runtime_Docker_Compose.md), and [controlled recovery guide](docs/AGENT_NATIVE_CONFIG_AND_RECOVERY.md). No release/public approval is implied. Earlier version notes below are retained as history.

# Konnaxion Capsule Manager Patch v1.12.2

Purpose: make the Konnaxion Worlds data plane configuration persistent in Manager-generated runtime environments.

Changes:
- `DJANGO_ENV_DEFAULTS` now emits:
  - `KONNAXION_WORLDS_DATA_PLANE_ENABLED=true`
  - `KONNAXION_WORLDS_ENFORCE_SCOPED_API=true`
- Primary instance env generation writes those values into both `django.env` and `runtime.env`.
- The fallback compose env writer writes the same values, so bootstrap/recovery paths cannot silently disable Worlds.
- Regression tests cover both the primary and fallback env writers.

Validation performed:
- Python compilation succeeded for all modified source/test files.
- `pytest -q tests/test_runtime_django_env_v14.py tests/test_worlds_data_plane_runtime_v21.py`
- Result: 7 passed.

Apply by extracting this archive over the repository root:
`C:\mycode\Konnaxion\Konnaxion_Capsule_Manager`

This patch changes Manager/Agent source generation behavior. The production instance that was manually fixed already has the data plane enabled; no immediate prod env edit is required just to apply this source patch.
