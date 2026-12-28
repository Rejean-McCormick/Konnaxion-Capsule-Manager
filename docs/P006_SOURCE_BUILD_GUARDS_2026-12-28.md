# P006 source-build guards (28 December 2026)

This candidate corrects the actual source-build path in kx_builder/package.py.
For each new build, scoped app image tags flow from the manifest to Docker
build and the eight exported archives. Django/Celery aliases share one app
image; external runtime service tags are unchanged. An existing build tag
causes refusal. Already-built capsule verification, packaging of existing
staging trees and Agent admission remain unchanged.

Frontend source builds require an existing pnpm lock, non-floating
packageManager, basic lock structure and an obvious credential guard before
Docker work. Both the source and staged lock bytes are compared. The
generated Dockerfile copies the exact required lock and runs frozen install
with exact pnpm version. It removes the Next build cache and disables
telemetry in the build. The actual frozen install is the final dependency
consistency check; this guard is not a full credential scanner.

The staged Worlds distribution must match the existing Host
WORLD_ENGINE.lock.json version and file-byte tree digest. Its verified
source-lock record is included in the capsule staging metadata. The Host
must supply that lock; old source trees lacking it cannot build via this
new source path. No owner source changes outside the Manager are made.

This is a source safety correction, not a reproducible build implementation.
The backend production wheel and OS resolution remain unlocked. The
separate acquisition utility may measure the 82 exact third-party runtime
wheels from observed versions only after explicit public download approval;
this is not proof of the historical installed bytes, not a complete
build-tool lock and not the owner Worlds wheel. The user keeps wheel files
locally. Base/OS and build tools, owner wheel construction, locked
installation, official artifact signature, exact-artifact P006 replay,
independent qualification and effect authorization remain open. No
production admission or GO LIVE is implied.
