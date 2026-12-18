# PRF-25 — Organisation and Operations (descriptive design)

Status: design guidance only. No native contract identifier, admission, recovery codec, execution or publication authority. The ID is a catalogue proposal until the synchronized lot is approved and applied. Preserve all nineteen ARK structures and PRF-24. The historical Kit pins and `contracts/structural-profiles.json` are unchanged.

| Dimension | Orgo variant | Konnaxion variant |
|---|---|---|
| Owner scope | Instance, Organization, revision | Instance, Universe, World and exact WorldRelease where applicable |
| Semantic context | Cases, Tasks, Signals, roles, procedures, events | Governance, contributions, decisions, actors, procedures, events |
| Recovery | Owner-consistent operational checkpoint, identities, workflow versions, timers, outbox, attachments | DOC-09 Backup Set and Agent for managed instances; external provider policy otherwise |
| Exclusions | Secrets and unauthorized personal data; no blind effect replay | Private non-clonable rows cannot transfer across releases; PRF-24 remains independent |

The profile's primary structure is `composition-hybride` with `modele-multiplexe`, `dossier-suivi`, `procedure-protocole`, `registre-evenementiel`, `etat-systemes`. These are descriptive shapes, not database tables or semantic identifiers. Separate semantic projection and recovery coverage. A self-contained protected recovery package is a target, not a demonstrated encoding. Owner-native contract/version, complete payload inventory, consistency, logical commitment, byte integrity, key access, retention, recovery evidence and activation are unresolved. Native v9 materialization is a candidate; do not repin v6/v7/v11 or migrate existing states.

## Integration boundaries

- Arketype describes usage; Framework defines native identity and commitment; Authoring Kit builds under an explicitly adopted pin.
- Integration Pack C1 consumes the **unchanged** `arketype.structural-profiles/0.1` contract (19 ARK entries) for declared structural presentation. PRF-25 is not an ARK and cannot be passed as one. No new reader route, permission or classifier. Any future usage-profile presentation is a separately reviewed consumer contract.
- Kristal Manager administers authorized local instances and archives, not business recovery or admission; KristalDiag independently qualifies exact native contracts and declared evidence, not business restore by analogy.
- Orgo and Konnaxion keep operational data and restore authority. Worlds and Capsule Manager retain their rules. No local conservation dependency on Da’at, no changes to existing external routes.

All coverage checks in the usage registry are `not_evaluated`. Recognition and scope guidance are heuristic/descriptive only. Use synthetic fixtures before native contract adoption. No real data should be exported by this design lot.
