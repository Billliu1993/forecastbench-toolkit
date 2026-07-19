# 07 — Verify installation and document the complete workflow

**What to build:** A forecaster can install the finished toolkit into an environment, use it safely from an unrelated forecasting repository, and follow concise documentation from Question Set download through review of a completed Validation Artifact.

**Blocked by:** 02 — Complete historical and idempotent Question Set downloads; 06 — Produce the complete shareable Validation Artifact.

**Status:** ready-for-agent

- [ ] An installation smoke test runs the installed `fbtk` command from an unrelated temporary forecasting repository and verifies that downloads and validation artifacts resolve only from that current Forecast Workspace.
- [ ] Documentation presents the latest and historical Question Set download workflows through both Python and `fbtk`.
- [ ] Documentation presents the one-file Submission Preflight workflow through both Python and `fbtk`, including where cached Question Sets and Validation Artifacts are found.
- [ ] Documentation explains `DOWNLOADED`, `ALREADY_PRESENT`, `PASS`, `PASS_WITH_WARNINGS`, and `FAIL`, together with CLI exit codes `0`, `1`, and `2`.
- [ ] Documentation gives actionable recovery guidance for a missing Question Set, a conflicting cached file, submission findings, and operational failures without suggesting automatic repair or force overwrite.
- [ ] Documentation states the current-working-directory workspace rule, offline validation behavior, read-only guarantee, single-file scope, and relevant version-one exclusions.
- [ ] The complete behavior suite passes with `pytest`, the project type-checks with `ty`, and formatting and lint checks pass with `ruff`.
- [ ] Package metadata and a clean-environment verification confirm Python 3.12 or newer and no runtime dependency outside the standard library.
- [ ] The finished public interface remains limited to the agreed package-level operations, result/status values, and `ToolkitError`, with CLI behavior delegated to those operations.
