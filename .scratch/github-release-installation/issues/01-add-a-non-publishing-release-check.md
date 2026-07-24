# 01 — Add a non-publishing release check

**What to build:** Give maintainers one safe release-preparation command that verifies an explicitly supplied release version against the package version and, only when they match, runs the repository's established full build pipeline.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [ ] The release-check Make interface requires `RELEASE_VERSION` and exits nonzero with an actionable message when it is absent.
- [ ] A release version that differs from the explicit package version exits nonzero with an actionable mismatch message before the build pipeline starts.
- [ ] A release version that exactly matches the explicit package version delegates to the existing build target and preserves the established `build → test → check` chain.
- [ ] Verification exercises the release-check command as the public process boundary for the missing, mismatched, and matching cases rather than coupling tests to its internal shell expressions.
- [ ] The successful path continues to reuse the existing installed-distribution smoke coverage for package metadata, the supported Python surface, zero runtime dependencies, and the `fbtk` executable.
- [ ] The release check does not change the package version, create or move tags, push Git refs, change GitHub settings, publish a GitHub Release, or upload artifacts.
- [ ] The change adds no runtime dependency and does not alter toolkit runtime commands, the supported Python API, or Forecast Workspace behavior.
