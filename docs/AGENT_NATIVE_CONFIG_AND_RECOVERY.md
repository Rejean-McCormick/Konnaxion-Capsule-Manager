# Native Agent configuration boundary and controlled recovery

## Defect and fix

`CanonicalPath` is a stable POSIX representation, not a pathlib.Path instance.
Pydantic settings validate defaults. Four AgentConfig defaults formerly failed
with `path_type` before release admission. Explicitly construct native Path
objects at the settings boundary; native-typed path properties also return Path.
Canonical constants and serialization remain unchanged. Local, public and
operator-enforced release admission rules are unchanged.

Updates now validate actual settings before taking a backup or rendering controls
(after dry-run handling). Preparation/start failures include `data.failure` with a
fixed stage, exception class, and bounded project source locations when available.
Failed start results are classified using Agent-owned message markers; unknown
results remain `runtime_start_result`. Raw exception values, command output and
environment values are deliberately not copied into this diagnostic. This does not
classify every possible failure or change the direct start API's error contract.

## Interrupted demo-001 update, 2026-12-02

The original update returned recovery_required after preparing the new capsule.
All eight original container IDs were still present; the application database had
zero application tables, and the custom backup catalogue had zero table entries.
This is evidence of a pre-recreation failure, not a proof of historical data
absence or a successful restore. Retain the original PostgreSQL bind mount and
backup. The backup env archive records redacted metadata, not restorable secrets.

A retry of instance.update is inappropriate: Compose already references the target
capsule. The existing supported instance.start operation is the activation step
for a prepared runtime, including mandatory gate, image loading, admission,
non-volume-removing recreation, migrations and readiness. Before invoking that
operation in this particular case, recheck the backup, capsule, configuration,
container identities, bind mount, database and canonical credentials. The supplied
Check-KX-Demo001Recovery.ps1 performs only that preflight; it does not start
anything. An operator must restart the Agent with the corrected sources and
explicitly authorize activation after reviewing results. Do not restore or retry
if evidence differs; do not automatically repair schema or rotate credentials.

This overlay does not implement a durable cross-request update transaction,
change the backup format, prove recovery by a restore rehearsal, or label an
instance active solely from Compose metadata. General interrupted-update recovery
and application-level backup semantics remain follow-up work.

## Windows evidence, 2026-12-02

Before the fix, Python 3.13.12 / Pydantic 2.13.3 / pydantic-settings 2.14.0 reproduced all four `path_type` errors in both AgentConfig and release admission; Docker validation passed. The installed overlay subsequently passed 160 tests in 23.29s. The case-specific recovery preflight and activation are not yet observed. See [dated ledger](QUALIFICATION_2026-12-02.md).
