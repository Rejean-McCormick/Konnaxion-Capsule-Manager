# Safe instance update lifecycle

<!-- kx-offline-v6:begin -->
> **Complément V6 — mode autonome.** Voir [le contrat offline](RELEASE_AUTONOME_V6.md). Les exemples historiques à tags ou registre ne remplacent pas les références immuables qualifiées du mode offline. Les exigences de signature, admission et reprise demeurent obligatoires.
<!-- kx-offline-v6:end -->


## Scope and provenance

Based on the 2026-12-01 Capsule Manager snapshot plus the installed database source-of-truth overlay. This change does not modify the Konnaxion application, the running demo, PostgreSQL data, LattiK, or release-admission policy.

## Migration authentication

`reconcile_postgres_credentials` retains canonical dotenv normalization but no longer issues `ALTER ROLE`. It starts the canonical PostgreSQL service without recreating it or pulling an image, waits for TCP readiness, and executes a fixed `SELECT 1` from a one-off Django service on the instance network using its actual Django settings. Authentication failure or an absent success marker blocks migrations. It is not permission to change a live role password. Credential recovery requires a separate, explicitly authorized procedure. Probe output is not returned. The existing `password_rotated` result is retained for compatibility and is always false.

`instance.start` with readiness checks also executes this probe from the actual running Django API, Celery worker and Celery Beat containers. Any failure prevents a successful qualified-start result.

## Update authority and sequence

- `instance.update` requires an existing runtime, a distinct imported capsule ID with a trusted signature and valid checksums, existing canonical secrets, and mandatory pre-update backup verification. Skip-backup and secret-overwrite requests are rejected.
- The existing network profile, exposure, host, aliases and temporary publication expiry are preserved unless explicitly changed by an authorized operation. Missing identity/configuration blocks the update instead of inventing defaults.
- A verified logical application backup is created before rewriting the generated control files. This uses the existing backup executor and retains its contract; verification checks artifacts, not a live test restore or application-wide atomic snapshot.
- A runtime render or Security Gate preparation failure restores the previous generated control files (exact bytes/modes; absent files remain absent). The snapshot is in memory; it is not a new persistent secret archive. No startup is attempted on this path.
- Direct Agent update proceeds through the existing guarded `instance.start` path, with image reloading/recreation, migrations without fresh-only schema repair, and readiness checks. The backup ID and previous capsule ID are returned.
- The Manager's existing multi-step deploy flow explicitly uses `prepare_only=true`. A successful preparation is not a completed deployment. The Manager subsequently applies its network profile, runs Security Gate and starts/qualifies the runtime. Existing higher-level pre-deploy backups may therefore result in an additional conservative backup.
- A failure after startup begins is reported as `recovery_required` in the direct update result. The verified backup remains available. There is deliberately no automatic data restore or blind old-image restart after a migration may have committed. The split Manager flow retains its normal failure reporting; automatic cross-request rollback and durable transactional orchestration are outside this patch. Run one deployment operation at a time. Never retry a timed-out update without first checking its outcome. The SSH adapter no longer automatically replays update requests; the HTTP/SSH update timeout is separately configurable (`KX_MANAGER_UPDATE_AGENT_TIMEOUT_SECONDS`, default 7200).

The existing Agent release admission and Security Gate are not bypassed. A newly built capsule must be imported using the usual mechanism before update. Building a capsule is not deploying it.

## Qualification

Local Python execution with mocked Docker/backup operations: 19 new regression tests fail on the pre-patch code and pass on the patched code. Focused suite: 107 passed. Expanded suite: 226 passed, 4 failed; the identical four failing tests were reproduced on the pre-patch snapshot (one UI verification-message test, three production-data operation source-contract tests). No new failure in the selected suites. Docker, PowerShell, live backup/restore, signing with operator keys and real update qualification were not executed in the authoring environment. See package test scripts and operator output for those steps.

## Native filesystem boundary (2026-12-02)

The production `secrets.instance_env_dir` returns `CanonicalPath`, not `pathlib.Path`. Convert it once, in `handle_instance_update`, before assembling the control-file snapshot. Do not resolve the file paths before the existing symlink check: resolving would hide a link. Canonical serialization remains unchanged. Both canonical env and state/env mirror paths then use native filesystem operations throughout snapshot and restoration.

Regression fixture now calls the actual canonical path helper with a temporary instance root. Before this fix: 9 failed with the reported AttributeError, 14 passed. After: 23 passed, including mirror restoration and rejection of symlinks and directories before backup. The previous update-lifecycle suite plus constants tests: 148 passed in the Linux authoring environment. Docker and Windows execution remain unqualified here. On Windows, symlink tests may skip if creation is not permitted. No capsule rebuild is needed for this Agent-only fix.

## Subsequent settings fix and Windows evidence

AgentConfig adds native Pydantic path conversion, prevalidation and bounded failure diagnostics. The Windows suites passed 107/107 (UpdateLifecycle), 148/148 (NativePath, isolated default-path tests) and 160/160 (AgentConfig). See [dated ledger](QUALIFICATION_2026-12-02.md) for the failed real activation and pending recovery.
