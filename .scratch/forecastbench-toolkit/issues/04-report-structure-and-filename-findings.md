# 04 — Report strict structure, field, and filename findings

**What to build:** A forecaster receives a completed, non-mutating preflight result for malformed or structurally incompatible Forecast Sets, with strict schema and filename findings distinguished from operational failures.

**Blocked by:** 03 — Run a passing Submission Preflight end to end.

**Status:** ready-for-agent

- [ ] Validation rejects malformed JSON, duplicate object keys, non-standard numeric constants, and any attempted coercion while preserving the Forecast Set byte for byte.
- [ ] Required top-level fields `organization`, `model`, `model_organization`, `question_set`, and `forecasts` are checked for presence and exact type, with identity fields required to be non-empty strings and `forecasts` required to be an array.
- [ ] Every Forecast requires `id`, `source`, `forecast`, and `resolution_date`; optional `reasoning` is accepted only as a string or null.
- [ ] Probabilities must be JSON numbers other than booleans, finite, and within the inclusive interval `[0,1]`.
- [ ] Unknown top-level and Forecast fields produce warnings rather than errors.
- [ ] The filename must exactly follow `<forecast_due_date>.<organization_slug>.<N>.json`, agree with the referenced Question Set date, use submission number `1`, `2`, or `3`, and contain the slug derived from the Forecast Set organization.
- [ ] Organization Slug derivation lowercases the organization, preserves letters, digits, and hyphens, replaces each other-character run with `_`, and trims leading and trailing `_`; examples include `Anonymous 9` to `anonymous_9` and `ACME, Inc.` to `acme_inc`.
- [ ] A missing Forecast Set, malformed Forecast Set, or missing exact cached Question Set returns `FAIL` plus an actionable artifact whenever the artifact can be written; a missing reference identifies the Question Set that must be downloaded.
- [ ] Submission incompatibilities do not raise, while failures that prevent completion or artifact creation raise the single public `ToolkitError`.
- [ ] `PASS` means no findings, `PASS_WITH_WARNINGS` means warnings without errors, and `FAIL` means one or more errors; the CLI maps completed failure to exit code `1` and usage or operational failure to exit code `2`.
- [ ] Behavioral tests cover strict JSON parsing, all required and optional fields, probability edge cases, unknown fields, filename/date/submission-number rules, slug normalization, missing inputs, missing references, non-coercion, statuses, and failure-model boundaries.
