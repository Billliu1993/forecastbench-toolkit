# 06 — Produce the complete shareable Validation Artifact

**What to build:** Every completed Submission Preflight produces a stable, comprehensive Markdown Validation Artifact that a forecaster can share or reference without exposing Forecast reasoning.

**Blocked by:** 05 — Validate Forecast identities and Coverage.

**Status:** ready-for-agent

- [x] Every completed preflight, including malformed JSON and missing reference data, writes an artifact under the workspace validation store when that store is writable.
- [x] The artifact has the deterministic `<forecast-set-stem>.validation.md` name, and revalidation atomically replaces that same report without accumulating timestamped copies.
- [x] The report records overall status, toolkit version, Forecast Set and Question Set paths, and SHA-256 hashes for available inputs while clearly marking unavailable inputs or dependent checks as skipped.
- [x] Filename checks, header checks, and separate Market Question and Dataset Question Coverage totals are visible in the report.
- [x] All blocking findings appear under one Errors heading and all non-blocking findings appear under a separate Warnings heading; neither group truncates or summarizes away findings.
- [x] Each finding includes a row and field pointer whenever applicable, including complete pointers for missing, duplicate, unknown, and invalid Forecast rows.
- [x] Checks skipped because a prerequisite failed are identified explicitly so missing diagnostics cannot be mistaken for success.
- [x] Raw reasoning and other raw payload text are never copied into the artifact.
- [x] Artifact-write failures raise `ToolkitError`; failed atomic replacement leaves any previous complete artifact intact.
- [x] Behavioral tests verify stable naming, replacement behavior, atomic failure safety, toolkit and input identity, Coverage summaries, separate complete finding groups, pointers, skipped checks, malformed and missing-input reports, and omission of raw reasoning.
