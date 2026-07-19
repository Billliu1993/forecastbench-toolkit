# 03 — Run a passing Submission Preflight end to end

**What to build:** A forecaster can validate one complete, compatible Forecast Set against its exact cached Question Set through Python or `fbtk` and receive a simple passing result plus a durable Markdown report.

**Blocked by:** 01 — Download the latest Question Set end to end.

**Status:** ready-for-agent

- [ ] Package-level `validate(path)` accepts exactly one Forecast Set path and returns `ValidationResult(status=PASS, artifact_path=<report path>)` for a complete compatible submission.
- [ ] Validation locates the exact Question Set named by the Forecast Set in the current Forecast Workspace and performs no network access or automatic download.
- [ ] A valid fixture containing both Market Question and Dataset Question Forecasts, including multiple Dataset Question resolution dates, passes against its cached Question Set.
- [ ] Submission Preflight reads but never modifies the Forecast Set or Question Set and does not coerce, normalize, repair, or rewrite input values.
- [ ] A completed passing preflight writes a Markdown Validation Artifact to the workspace validation store using the deterministic Forecast Set stem-based name.
- [ ] Running `fbtk validate <forecast-set>` invokes the same package behavior, prints only the overall status and artifact path, and exits with code `0`.
- [ ] Public validation behavior is represented by `ValidationStatus` values `PASS`, `PASS_WITH_WARNINGS`, and `FAIL`; the public result does not expose internal findings.
- [ ] Package-level tests use real temporary Forecast Workspaces to cover the full passing path, while thin CLI tests cover parsing, output, and exit-code mapping without duplicating validation rules.
