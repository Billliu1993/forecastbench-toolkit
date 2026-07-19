# 05 — Validate Forecast identities and Coverage

**What to build:** A forecaster can determine whether every Forecast targets a requested outcome and whether separate Market Question and Dataset Question Coverage meet ForecastBench's submission threshold.

**Blocked by:** 04 — Report strict structure, field, and filename findings.

**Status:** ready-for-agent

- [x] Market Question Forecasts match expected source and string identifier and require a null resolution date.
- [x] Dataset Question Forecasts match expected source, string identifier, and one exact requested resolution date, with each requested date treated as a separate expected Forecast.
- [x] Unknown identities, invalid Market Question resolution dates, invalid Dataset Question resolution dates, and duplicate expected identities are errors.
- [x] Only structurally valid, unique Forecasts matching expected identities count toward Coverage; malformed, duplicate, and unknown rows cannot inflate it.
- [x] Market Question Coverage and Dataset Question Coverage are calculated and reported separately using their own expected denominators.
- [x] Every missing expected Forecast is emitted as a warning so the report completely identifies rows ForecastBench would impute.
- [x] Coverage below 95% in either category adds an error; Coverage at or above 95% can pass even when missing-Forecast warnings remain.
- [x] Complete Coverage with no other warnings returns `PASS`, eligible Coverage with warnings returns `PASS_WITH_WARNINGS`, and any identity or Coverage error returns `FAIL`.
- [x] A referenced Question Set containing an array-valued legacy combination identifier completes preflight as a clear unsupported-format `FAIL` rather than attempting legacy Forecast semantics.
- [x] Behavioral tests use compact mixed-category fixtures with differing Dataset Question date counts and cover exact identity matching, duplicates, unknowns, invalid dates, valid-row counting, complete missing-row reporting, the exact 95% boundary, both category denominators, all statuses, and legacy failure.
