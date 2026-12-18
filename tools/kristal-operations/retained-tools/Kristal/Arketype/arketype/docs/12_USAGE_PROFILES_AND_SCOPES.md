# Design semantics — usage profiles, scope and coverage (v1.4)

Arketype remains a **non-normative design library**. Its archetypes answer *how a Kristal is structured*; its use-case profiles answer *what its intended work is*, with domain, integrations and governance documented independently. These are not verified runtime capabilities.

## Five orthogonal dimensions

| Dimension | Source | Meaning |
|---|---|---|
| Structure | `catalogue.json`, `archetypes/` | Primary and supporting graph, timeline, process, casefile, etc. |
| Usage | `inventaires/profils-usage.json` | Activity family, intended input/output and expected capabilities |
| Domain | `inventaires/taxonomie-usages.json` | Education, math, culture, medical, public safety, etc. |
| Integration | `integration_targets` | Required application boundary or external adapters (Moodle, MediKristal, Formulator...) |
| Authority / data | `boundaries` and `coverage_checks` | Access, authorization, source and temporal validity, uncertainty |

**No inheritance of authority:** alignment to a profile is not a publication license, access grant, clinical validity, proof verification, administrative ruling or guarantee that content exists.

## Recognition

`python arketype.py recognize --path ... [--focus subfolder]` inspects **only file names and small workspace/origin metadata**. It does not inspect large canonical assertions, medical records, student histories, confidential documents or proofs. It provides traceable candidate signals, not a semantic audit. An archive with multiple projects can yield mixed signals; use `--focus`.

## Scope guidance

`python arketype.py scope-guide --profile PROFILE [--path ... --focus ...] [--output NEW_FILE]` produces `arketype.scope-guidance/1.0` with structure, target usage, domain, integration targets, inclusions, exclusions and `coverage_questions`, all initially `not_evaluated`. An output file is not overwritten. A new neutral instance created with `--profile` receives `design/scope-guidance.json` and a noncanonical `arketype.instance.json` origin reference. Its `state_scope` remains under the owning Authoring Kit/workspace process.

## Case families from the supplied snapshots

| Family | Representative supplied artifact | Structural candidates | Limit |
| --- | --- | --- | --- |
| Campus federation | UCKK v9 | Federation / Learning Path | LMS course publication is external |
| Mythologies | Tradition collection | Compilation / Interpretations | Cultural attribution and protected knowledge |
| Social institutions | Ekole human organizations | Multiplex | Contextuality and authority of communities |
| Long math proofs | Grand Challenges / Formulator | Proof landmarks / Research memory | Waypoint is not proof |
| Personal follow-up | Arketype dossier examples | Casefile / Event ledger | Access/retention and legal basis for real dossiers |
| Diagnostic | VehiculeDiag | Causal diagnosis / Multiplex | Vehicle-specific OEM information excluded unless sourced |
| Procedures | PoliceOps / hospital concepts | Protocol / Events | Authorization is external |
| Medical orchestration | MediKristal software | Hybrid / semantic references | Standalone app is not one Kristal |
| School-system mapping | ScolQc | Multiplex / Reference | Actual school admission decisions external |

The inventory `inventaires/cas-reels-usage.json` names sources and paths examined for modeling decisions; it does not import those sources or claim exhaustive verification.

## Extension rules

A new special-purpose use does **not** automatically require a new structural ARK type. Add a profile first, with primary/supporting references, a design-only assembly, expected evidence and status `not_evaluated`. Only add a new structural archetype if the existing nineteen cannot express its native architecture.

## LattiK navigation

PRF-23 `navigation-cristalline` is a cross-domain profile for recursively referenced maps. See [LattiK navigation](18_LATTIK_NAVIGATION.md). No new structural type or runtime contract is registered.

## Kristal EkoH

PRF-24 `kristal-ekoh` is a design-only personal experience portfolio using `dossier-suivi`. The [experience candidate 0.2](../contracts/kristal-ekoh/EXPERIENCE.md) preserves separate task assertions, professional references, native-shaped valuations and an explicitly non-authorizing excerpt preview. See [candidate contract](../contracts/kristal-ekoh/README.md). It does not introduce a structural archetype, canonical skill assertions, admission or sharing authority.

<!-- operations-documentary-20261211:begin -->
## Organisation and operations — candidate design (2026-12-11)

**Documentary target under review; not a registered usage profile or implemented capability.** The working slug `organisation-operations` is descriptive until the owner adopts a profile identifier. The common use is preservation and interpretation of organizational knowledge, governance and operational work. Orgo and Konnaxion are independent variants; neither inherits the other's domain, identifiers, access or execution authority.

| Dimension | Candidate scope |
|---|---|
| Structure | Primary `composition-hybride`; supporting `modele-multiplexe`, `dossier-suivi`, `procedure-protocole`, `registre-evenementiel`, `etat-systemes` |
| Usage | Preserve authorized organizational context, decisions, work, procedures and historical evidence; reference a verified recovery artifact only if supported by the adopted contract |
| Domain | Operational coordination (Orgo); civic/community governance (Konnaxion); do not identify their entities by lexical similarity |
| Integration | Owner export, adopted Kristal build/validation and explicit artifact references; no direct database access from Arketype |
| Authority/data | Independent owner, instance and scope; tenant isolation; exact Universe/World/Release provenance where applicable; private by default for recovery |

Orgo Cases, Tasks, Signals, workflows and durable processes are not Konnaxion consultations, contributions or decisions. A semantic projection is not a complete recovery backup. Recovery remains an owner-authorized operation, with an independently verified consistency point, schema/application versions, integrity, retention and access policy. A common design does not imply a shared database or shared Kristal instance. PRF-24 EkoH remains independent; the profile must not permit cloning private non-clonable rows or disclosure of personal evidence.

Coverage questions (all `not_evaluated`): model and relation coverage; provenance; completeness of a separately declared recovery artifact; isolation; applicable native contract versions; restore in a disposable target; replay/side-effect safety; privacy and retention. Recognition by path cannot establish these properties.

Before catalog admission, reconcile existing profiles and assemblies, choose the identifier, define bounded coverage questions and update the source JSON, design-only assembly, situated diagrams, contracts, offline HTML, PDF, Wiki and tests together as required by AGENTS.md. No new structural ARK is justified unless a structural gap is proven. Preserve existing templates, Kit pins, state references and semantic identifiers. No native contract or generated catalogue is changed by this documentary entry.
<!-- operations-documentary-20261211:end -->

<!-- operations-documentary-04-20261211:begin -->
## Organisation-operations — design decisions for owner review (lot 04)

Retain the candidate slug `organisation-operations` and primary `composition-hybride` with the five supporting shapes in the preceding section. A shared usage profile means a shared design vocabulary, not a shared state or permission. Keep the Orgo and Konnaxion variants independent, including owner, scope, state identity, access and retention. Semantic coverage and recovery coverage are separate questions; a recovery payload is not an assertion collection. PRF-24 and non-clonable private data are excluded from automatic transfer. No new structural archetype, PRF identifier, semantic identity, assembly registration or generated catalogue entry is adopted here. Admission requires the complete synchronized design lot under AGENTS.md.

The target is a protected, self-contained recovery package containing all authorized payload dependencies plus a separately interpretable semantic projection. A reference-only representation is explicitly partial unless the referenced bytes and availability are independently verified. Native v9 logical artifact/materialization support is a candidate, not a claim about the owners' v6/v7 adoption. No profile implies execution, access, restore or activation. Local owner conservation must not depend on Da’at; the existing external integration routes remain separate and unchanged. Exact contract/version, logical commitment, reconstruction and confidentiality proof are required before executable adoption.
<!-- operations-documentary-04-20261211:end -->

## PRF-25 — Organisation and Operations (synchronized descriptive profile)

See [design contract](../contracts/organisation-operations/README.md), [assembly](../assemblages/organisation-operations.json) and [Wiki source](../wiki/Organisation-Operations.md). This is admission to the design catalogue only, conditional on synchronized publication of the local catalogue files; no native contract or recovery capability. The prior candidate notes remain the design history. The structural contract and 19 ARK entries remain unchanged.
