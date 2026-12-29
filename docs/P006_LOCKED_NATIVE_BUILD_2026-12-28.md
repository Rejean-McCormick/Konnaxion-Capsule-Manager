# P006 locked native build review mode

The existing source build path is preserved for unrelated workflows. Providing
both KX_LOCKED_BUILD_INPUTS and KX_LOCKED_BUILD_INPUTS_SHA256 explicitly opts
into the checked P006 path; setting only one is rejected. The manifest fixes
the 83 wheel bytes, full hashed Python requirements, 14 OS archive bytes,
exact base and runtime image identities and relevant owner source inputs.

The locked source build checks the staged Worlds source lock without rebuilding
the already-qualified wheel. It builds the backend from the recorded Python
base, installs the exact measured OS archives and Python wheels without
network, audits package relations and compares the installed OS and Python
inventories. The runtime instructions after the owner Dockerfile's entrypoint
boundary are preserved. Transient build inputs are excluded from the final
application layer.

The frontend uses the pinned Node base and exact pnpm version. Only the
manifest and frozen lock are copied into the public dependency fetch stage.
The lock is checked for non-public tarball references; the subsequent frozen
install and application build run without network. This is not yet an
independently verified full frontend artifact lock. No exact historical
pnpm binary byte identity or full reproducible capsule is asserted.

The existing native Builder exports eight archives under fresh app image
tags, validates their identities, and packages/verifies the capsule. External
service images must already match their local recorded identities; locked mode
does not pull or retag them. The observation is included in signed capsule
metadata and a local build-side export record. No runtime is started.

The operator runner snapshots tracked source files locally, preserves pinned
Facet files, validates prior evidence, installs the Manager patch with tests
and rollback on regression failure, and invokes the native Builder using a
disposable lab signing key. The key is not an owner release signing key. The
capsule is an offline demo candidate, not a promoted or admitted release.
The private lab key is removed from the temporary directory after use.

## V3 lockfile metadata correction

The exact reviewed lock contained three public Playwright documentation links,
not dependency archive URLs. The URL guard now parses the lock as a YAML node
tree: only direct package metadata fields (deprecated, homepage, repository)
may contain HTTPS playwright.dev links without credentials or query parameters.
Non-public sources in resolution/importer/snapshot fields remain forbidden,
including aliases into resolution and links outside the documented metadata.
No change to the lockfile, registry configuration or dependency bytes.

### V4: explicit local export-only resume

The observed V3 attempt completed both scoped builds before failing on
Traefik's exported image identity. Docker general IDs and Linux AMD64
IDs represent distinct objects in this image store and must not be compared
as if equal. The locked manifest still pins the original general IDs;
the export operation verifies the AMD64 identity independently.

An explicit, separately hash-pinned resume plan binds the six observed
general/platform ID pairs, unique application tags and the original locked
manifest. Both application images must retain the exact locked-input label.
The runner checks previous logs and source pins, and the Builder checks
the full locked bundle plus owner source inputs before export; no build,
pull, retag, image load or container start accompanies the resume. The
regular locked build now captures the external AMD64 IDs before building.
All eight service archives retain exact native archive verification. Source
and package metadata distinguish reused images from a fresh build. Evidence
remains operator-local, with independent qualification, owner release
signature and effect authorization unresolved.

### Targeted authentication-template repair

The previous exact capsule was verified, but the Host source inventory
identified one required missing HTML template. The secret-like basename rule
had excluded it. Admit only the exact reviewed source path and raw file
digest in the Django backend source-copy operation. A changed or linked file
requires further review; the general secret-like path and text rules remain
unchanged. The locked backend is rebuilt independently, and the original
frontend and external image identities are preserved. A distinct resume plan
version 0.2 requires the original plan and a hash-pinned successful
measurement of the new backend before an export-only packaging invocation.
The measurement and new signature remain local laboratory observations, not
release authorization or independent qualification.
