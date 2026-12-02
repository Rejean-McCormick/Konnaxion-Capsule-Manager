# Builder signature verification

## Incident and root cause

`kx-builder capsule verify --strict --public-key-file ... --require-signature-verifier`
reported `signature_verifier_missing`. The CLI forwarded PEM bytes, but the archive
verifier required an injected callback. Separately, `build_package` did not accept
the public-key and signature-requirement arguments forwarded by the CLI adapter;
its post-package verification was structural only.

## Contract

- An explicitly supplied public PEM activates native Ed25519 verification of
  the existing canonical JSON envelope and length-prefixed manifest/checksums
  payload. Extracted-root and archive verification reuse the same implementation.
- Invalid keys, envelopes, payload digests, fingerprints or signatures fail closed.
- Strict verification without a public key or supplied verifier still fails closed.
- A signed build with post-build verification enabled must verify the packaged
  artifact cryptographically. The supplied public key is used when present;
  otherwise the public key is derived from the signing private key. Required
  verification cannot be disabled by `--no-verify` or `--unsigned`.
- Unsigned development builds remain distinct from verified signed artifacts.
- Existing envelope format, signing algorithm and Agent verification contract
  remain unchanged. An existing artifact can be independently reverified without
  re-signing or rebuilding it. Do not import an artifact that fails verification.

## Qualification

The focused suite includes real ephemeral Ed25519 keys and small signed test
archives, positive and negative signature checks, and the post-package contract.
It does not build Docker images or qualify the user's actual capsule or keys.

## Operator evidence, 2026-12-01

Windows focused suite: 175 passed (one TAR extraction deprecation warning). The actual 1,406,640,183-byte capsule `konnaxion-v14-demo-2026.12.01` passed strict verification and subsequent Agent import/extraction with SHA-256 unchanged. See [dated ledger](QUALIFICATION_2026-12-02.md). No new rebuild was required for the verifier correction.
