# Local managed-runtime qualification — 2026-12-02

Scope: operator-transmitted PowerShell outputs and recovery diagnostic from 1–2 December 2026, not a new independent qualification campaign or release admission. Source baseline: `znapshot_Konnaxion_Capsule_Manager_12011344.zip` plus RootCause, UpdateLifecycle, BuilderSignature, NativePath and AgentConfig overlays. Preserve prior historical reports; suites overlap and are not additive.

| Evidence | Observed result |
|---|---|
| UpdateLifecycle Windows | 107 passed, 13.88s |
| BuilderSignature Windows | 175 passed, 25.93s, one TAR extraction deprecation warning |
| NativePath Windows | First 139 passed / 9 failed due to inherited root; after isolation 148 passed, 14.31s |
| AgentConfig Windows | 160 passed, 23.29s; all five overlays installed |
| Real Builder | v14, capsule version `2026.12.01-demo.2`, param `kx-param-2026.04.30`, 1,406,640,183 bytes |
| Strict verify/import | PASS; imported, verified, extracted true; SHA-256 `9119CFB88F0779633A15EA72A067318538E8D935F27FE53DF0E2275B100EF2B6` |
| Direct update | FAIL `recovery_required`; previous `konnaxion-v14-local-2026.09.08`, prepared `konnaxion-v14-demo-2026.12.01` |
| Backup | `demo-001_20261202_165824_pre_update`, artifact verification PASS; custom dump 878 bytes; `pg_restore --list` exits 0; 0 table definitions / 0 table-data entries |
| Runtime inspection | `KX-Recovery-Diagnostic-20261202-123813.txt`: all 8 old container IDs remained; beat restarting 1,474 times; old Django image `123836e4e9c2` vs new tagged image `9abf6e6d5695`; old frontend `5cb22b240b28` vs new `c04fbb0ecb83` |
| Prepared controls | Compose references new capsule, local_only/private, config --quiet exit 0; Gate WARN `firewall_enabled`, no blocking failures |
| PostgreSQL | Existing bind mount retained; `konnaxion` 7,699,479 bytes, 0 application tables, no public django_migrations; only non-template DBs `konnaxion` and `postgres`; no proof of historical data absence |
| Confirmed blocker | Windows AgentConfig/release admission both fail four Pydantic `path_type` fields; Docker availability passes. Corrective suite subsequently PASS, actual activation not rerun |

## Open gates

Recovery preflight, restart corrected Agent, explicitly authorized guarded activation, image identity, migration/schema coherence, authenticated SQL for API/worker/beat, stable beat, persistence after targeted restart, isolated backup restore rehearsal, broader KonnaxionDiag/SecurityDiag and release admission. No public deployment or production qualification claimed. Do not rerun update while Compose already names target. Preserve backup and data; no hand edits to runtime secrets. TAR extraction warning, durable interrupted-update orchestration, and application-level backup semantics remain open. See DOC-08, DOC-09, DOC-14 and AGENT_NATIVE_CONFIG_AND_RECOVERY.
