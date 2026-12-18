# Conformance model

KristalDiag separates diagnostic campaigns from conformance profiles. A required `SKIP` is converted to `BLOCKED` by K14; missing evidence never becomes PASS.

## Kristal v10 profiles

### V10-Node-Reader

Validates v10 machine contracts, exact node/binding relations, the v9/v10 separation invariant and the v10 negative corpus.

### V10-Publisher

Includes inherited v9 state/publisher checks and K27. A strong pass requires Publication Records plus local/retrieved bundle bytes that can be independently verified. A Publication Record without bundle bytes cannot prove retry/idempotence byte equality.

### V10-Directory

Includes Node Reader + K28. Directory entries are discovery/routing surfaces and do not redefine semantic federation.

### V10-GitHub-Host

Includes Node Reader + K29 and validates `kristal.host/github/1.0`. Optional plan-dependent host capabilities may be absent without changing semantic conformance.

### V10-Full

Requires inherited V9-Full semantics plus v10 node, publisher, directory, separation and negative checks. Generic V10-Full does not require the GitHub host profile.

### V10-Standard

Examiner profile for the normative Kristal-Framework repository itself. It checks inherited v9 compatibility, v10 machine contracts, separation/negative regressions and K32 release/contract-set alignment without pretending the Standard repository is itself a hosted publisher node.

## V9 / historical profiles

`V9-State-Reader`, `V9-Builder`, `V9-Materializer`, `V9-Publisher`, `V9-Full` and historical `V7-*` profiles remain available. Their semantic commitment checks are not silently redefined by the v10 upgrade.

## Campaigns

- `baseline`: neutral read-only diagnostics;
- `standard`: historical substrate checks;
- `v9`: all K15–K24 v9 checks;
- `v10`: K25–K31 hosted-network checks plus dependencies;
- `deep`: broad neutral + historical + v9 + v10 checks;
- `release`: deep + K32 + R00–R04 release evidence.

## Qualification boundary

A PASS means observed evidence satisfies the selected checks. It does not grant epistemic authority, publication authority, activation authority, deployment authorization or factual truth.

<!-- operations-documentary-03-20261211:begin -->
## Organisation-operations — candidate qualification scope (2026-12-11)

This is a review checklist, not an available profile or an executed campaign. Retain existing profile semantics, pinned contract sets, independent examiner authority and required-check handling. A candidate Arketype profile is not a KristalDiag profile identifier. Require the exact supported native contract/version before testing; unsupported or missing evidence stays explicitly blocked/not applicable according to the selected profile, never PASS by analogy.

Candidate independent artifact checks: exact identities and commitments; declared provenance, owner scope and coverage; preserved typed relations/order; protected metadata and absent unauthorized content; pinned references with separate availability evidence; applicable byte integrity and lossless reconstruction for any adopted native recovery representation. Use synthetic copies for corruption, wrong digest/version, missing dependency, wrong tenant/release, unauthorized reference, unsafe path and interruption fixtures. Do not fetch private blobs or execute commands from the target. Preserve bounded/redacted evidence and existing no-mutation policy. A semantic projection that omits private state must disclose the limitation, not claim full recovery.

Business recovery evidence belongs to Orgo or Konnaxion/Worlds/Capsule Manager and their owner diagnostics: consistent checkpoint, isolated restore, logical data and attachments, isolation, replay safety, RPO/RTO and explicit activation controls. A local archive verification and Kristal conformance are separate evidence categories. Before adding a new diagnostic profile, obtain adopted schemas and required owner fixture/evidence contracts; missing required restore evidence cannot become a global recovery PASS. No new test, profile, release or proof is registered by this document.
<!-- operations-documentary-03-20261211:end -->
