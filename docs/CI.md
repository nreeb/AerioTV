# CI and building (iOS + tvOS)

## Building and CI (read before trying to build)

- There is no Swift toolchain on Linux/cloud sessions, so nothing compiles locally. Verify through CI.
- CI runs on the fork's **self-hosted Mac runner, label `xcode-27`** (Xcode 27). GitHub-hosted
  `macos-*` runners are NOT used: jobs queue forever there. Always build with Xcode 27
  (`DEVELOPER_DIR=/Applications/Xcode-beta.app` locally).
- The workflow is `.github/workflows/build.yml` ("Build"). It is **fork-only** and lives only on
  `ci/**` branches, never on a branch offered upstream or in a PR to `main`. It triggers on pushes
  to `ci/build` and `ci/build-**`. It uses no `uses:` actions (it clones with the job token itself).
- To check a change: push a `ci/build-<topic>` branch made of the feature branch plus
  `.github/workflows/build.yml` (copy it from an existing `ci/build-*` branch such as
  `ci/build-media`). It builds `Aerio_iOS` (iphonesimulator) and `Aerio_tvOS`
  (appletvsimulator) with `pod install` first, and runs `Scripts/*-tests/run.sh` logic tests.
  Read results with `gh api repos/nreeb/aeriotv/actions/runs?branch=<branch>` and the run's jobs.
- Keep the feature branch itself free of the workflow file; open the PR to `main` from the feature branch.
