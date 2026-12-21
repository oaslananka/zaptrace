# Dependency Management

## Tooling

ZapTrace uses standard ecosystem tooling:

- Python project metadata and dependencies: `pyproject.toml`.
- Python lockfile: `uv.lock`.
- Rust dependencies: `zaptrace_core/Cargo.toml` and `zaptrace_core/Cargo.lock`.
- Container runtime: `Dockerfile`, `docker-compose.yml`, `requirements/container-runtime.txt`, and `requirements/container-apk.txt`.
- GitHub Actions: pinned workflow actions.
- Automation: Renovate for normal and security updates; Dependabot for GitHub-native security alerts only.

## Update policy

- Non-major updates arrive as one grouped pull request each Monday morning (Europe/Istanbul).
- Major updates arrive once a month after a 14-day quarantine.
- Every Renovate pull request merges through GitHub auto-merge once the six strict required checks pass on an up-to-date branch.
- Docker/base-runtime updates still need the container lock steps below, so their pull requests may need a follow-up commit before they turn green.
- Security updates should be triaged before routine feature work.

## Renovate PR admission

Renovate waits at least **five days** after a dependency release and uses
`prCreation: not-pending`, `internalChecksFilter: strict`, and
`internalChecksAsSuccess: true`. The last option allows the passing
`renovate/stability-days` check to satisfy Renovate's *pre-PR* branch check:
the repository's Actions jobs run on pull requests, not on unpublished
`renovate/*` branches. Without that option, the branch can remain pending
with no external checks, preventing PR creation indefinitely.

This does **not** authorize merging a PR from the Renovate check alone.
Regular PR validation, the six strict `main` required checks and the
maximum concurrent PR count still apply; GitHub auto-merge waits for all of
them on a branch that is up to date with `main`.
If branches remain pending after their release-age window, inspect the
Renovate Dependency Dashboard and actual branch checks; do not bypass
cooling-off or batch-approve all major updates.

## Container runtime locks

The container image does not resolve `.[mcp,server]` during the image build. Its Python runtime dependencies are exported from `uv.lock` into the committed, hash-complete `requirements/container-runtime.txt`; the ZapTrace wheel is then installed separately with `--no-deps`. The runtime Alpine package set is committed in `requirements/container-apk.txt` with exact package versions.

Regenerate the Python manifest from the repository root with the pinned container resolver version:

```bash
uv export \
  --frozen \
  --no-dev \
  --extra mcp \
  --extra server \
  --no-emit-project \
  --format requirements.txt \
  --no-annotate \
  --no-header \
  --output-file requirements/container-runtime.txt
```

The generated file is part of the immutable container source identity. After
exporting it, update the two `ARG CONTAINER_LOCK_SHA256` defaults in
`Dockerfile` to the new `sha256sum requirements/container-runtime.txt`.
Keep their digests identical: the builder provenance and final runtime image
must refer to the same manifest. Do not reuse a digest from an earlier lock.

Renovate's `minimumReleaseAge` eligibility applies to proposed package
updates but does not, by itself, guarantee that every transitive package
resolved into `uv.lock` has passed the same waiting period. Before merging a
sensitive runtime dependency PR, review the **resolved** `uv.lock` changes
against the package index's actual artifact upload timestamps: at least
10 days for the sensitive network/cryptography/validation runtime group
and at least the global 5-day interval for other changed resolutions.
The lock export and image scan prove consistency and known vulnerability
status; neither substitutes for the release-age review. Keep
`runtime-risk` / `status/needs-review` labels until the complete
runtime, package age and protected PR checks are accepted.

Then run the fail-closed consistency check:

```bash
python scripts/ci_container_reproducibility.py check-lock \
  --manifest requirements/container-runtime.txt \
  --apk-manifest requirements/container-apk.txt \
  --output container-lock-evidence.json \
  --markdown container-lock-evidence.md \
  --strict
```

The workflow currently pins `uv 0.11.29`. A resolver-version update and any resulting manifest change must be reviewed together. Update the Alpine manifest only after confirming the package version against the exact pinned base image and its generated SBOM.

## Review expectations

Dependency PRs should include:

- lockfile updates when applicable;
- CI results;
- release notes or changelog review for major/runtime changes;
- explicit risk if the update affects parser, export, MCP/API, plugin, CI, or release behavior.

## License awareness

The repository uses AGPL-3.0-only for current project-authored files and explicit SPDX overrides for vendored third-party assets. Earlier MIT-licensed releases remain under their original terms. REUSE 6.2.0 is invoked through an exact, reproducible `uvx --from reuse==6.2.0` command. Run:

```bash
python scripts/ci_reuse_check.py --strict
```

The gate checks every tracked file, preserves the CC-BY-SA-4.0 attribution for vendored footprints, and fails when new files lack licensing information. Dependency-license compatibility still requires engineering and legal-context review; REUSE file coverage is not a legal opinion.

## OpenSSF evidence

This document supports OpenSSF/OSPS dependency selection, dependency ingest, and dependency tracking criteria. A concise policy version is available at [Dependency Policy](../supply-chain/dependency-policy.md).
