# ForecastBench Toolkit: Question Set Download and Submission Preflight

Status: ready-for-agent

## Problem Statement

A forecaster participating in ForecastBench needs a dependable way to acquire the correct Question Set and determine whether a self-produced Forecast Set is safe to submit. The upstream instructions describe the submission contract, but manually downloading files, matching Forecasts to the correct questions and resolution dates, calculating Coverage, and inspecting JSON for subtle incompatibilities is slow and error-prone. Existing ForecastBench code does not provide a lightweight participant-facing preflight tool, and a toolkit installed into one environment must still work naturally from an unrelated forecasting repository.

## Solution

Provide a lightweight Python distribution named `forecastbench-toolkit` with an import namespace of `forecastbench_toolkit` and one CLI executable named `fbtk`. The toolkit uses the current working directory as the Forecast Workspace, downloads latest or historical Question Sets into a hidden workspace store, and performs strict offline Submission Preflight on one Forecast Set at a time. Submission Preflight compares the Forecast Set with its exact cached Question Set, calculates separate Market Question and Dataset Question Coverage, returns a simple overall status plus a pointer to a durable Markdown Validation Artifact, and never modifies or repairs the submitted file.

## User Stories

1. As a forecaster, I want to install the toolkit independently of my forecasting repository, so that I can use the same trusted tooling across projects.
2. As a forecaster, I want the toolkit to treat my current working directory as the Forecast Workspace, so that its behavior is predictable wherever it is installed.
3. As a forecaster, I want the toolkit never to resolve workspace data relative to its installation directory, so that package installation details cannot redirect my artifacts.
4. As a CLI user, I want a short `fbtk` executable, so that I avoid collisions with a possible future upstream `forecastbench` command and existing unrelated `ftk` commands.
5. As a Python user, I want a stable `forecastbench_toolkit` import namespace, so that I can use the toolkit programmatically without colliding with upstream ForecastBench code.
6. As a forecaster, I want to download the latest published Question Set with `fbtk download question`, so that preparing for the current round is simple.
7. As a forecaster, I want the latest pointer resolved to the canonical dated Question Set, so that the downloaded artifact has durable provenance.
8. As a forecaster, I want the downloaded Question Set stored under the Forecast Workspace's `.forecastbench/datasets/question_sets/` directory, so that ForecastBench-provided data has a predictable home.
9. As a forecaster, I want the canonical dated filename preserved, so that I can identify the exact round without opening the file.
10. As a forecaster, I want to download a historical Question Set by ISO date, so that I can test forecasting workflows against prior rounds.
11. As a Python user, I want to request the latest Question Set by omitting a date, so that the common case is concise.
12. As a Python user, I want to request a historical Question Set with a Python date value, so that Python callers do not need to reproduce CLI string parsing.
13. As a forecaster, I want downloaded content and embedded metadata verified before installation, so that corrupt or mismatched upstream responses do not enter my Forecast Workspace.
14. As a forecaster, I want Question Set writes to be atomic, so that an interrupted download cannot leave a partially written canonical file.
15. As a forecaster, I want a repeated download of identical content to succeed as already present, so that commands are idempotent.
16. As a forecaster, I want a conflicting local Question Set to remain untouched and produce an error, so that the toolkit never destroys evidence of a mismatch.
17. As a forecaster, I want no force-overwrite option in version one, so that destructive recovery remains an explicit manual act.
18. As a Python user, I want a download result that distinguishes downloaded from already present and provides the resulting path, so that my automation can report what happened without understanding the cache implementation.
19. As a forecaster, I want to validate one Forecast Set with `fbtk validate`, so that the submission check has a focused and obvious command.
20. As a Python user, I want one `validate` function, so that all ForecastBench compatibility behavior is available through a small public interface.
21. As a forecaster, I want Submission Preflight to use the exact Question Set named by my Forecast Set, so that validation cannot silently target another round.
22. As a forecaster, I want Submission Preflight to fail when the exact Question Set is not cached, so that validation remains offline and deterministic.
23. As a forecaster, I want a missing-reference error to tell me which Question Set must be downloaded, so that recovery is actionable.
24. As a forecaster, I want validation to be strictly read-only, so that the file checked is exactly the file I may submit.
25. As a forecaster, I want string probabilities, truncated timestamps, normalized sources, and other coercions rejected, so that the toolkit does not validate a repaired representation that ForecastBench never received.
26. As a forecaster, I want malformed JSON and duplicate JSON object keys detected, so that ambiguous input cannot pass preflight.
27. As a forecaster, I want non-standard numeric constants, booleans masquerading as probabilities, non-finite numbers, and probabilities outside `[0,1]` rejected, so that every Forecast is a valid probability.
28. As a forecaster, I want required Forecast Set identity fields checked for presence, type, and non-empty values, so that ForecastBench can identify the participant and model.
29. As a forecaster, I want missing or mistyped required Forecast fields reported as errors, so that every submitted row has the required meaning.
30. As a forecaster, I want optional reasoning accepted only as a string or null, so that optional content still conforms to the submission schema.
31. As a forecaster, I want unknown top-level and Forecast fields reported as warnings rather than errors, so that harmless metadata and future upstream extensions do not make the toolkit unnecessarily brittle.
32. As a forecaster, I want each Market Question matched by source and identifier with a null resolution date, so that Market Forecasts target the correct requested outcome.
33. As a forecaster, I want each Dataset Question matched by source, identifier, and an exact requested resolution date, so that every Dataset Forecast targets a real requested horizon.
34. As a forecaster, I want unknown Forecast identities and invalid resolution-date combinations reported as errors, so that extra rows cannot masquerade as valid Coverage.
35. As a forecaster, I want duplicate Forecast identities reported as errors, so that ForecastBench never has to choose among conflicting probabilities.
36. As a forecaster, I want Market Question Coverage calculated separately, so that I can verify the leaderboard eligibility threshold for market-derived questions.
37. As a forecaster, I want Dataset Question Coverage calculated separately, so that strong Coverage in one category cannot hide weak Coverage in the other.
38. As a forecaster, I want each requested Dataset Question resolution date counted as a separate Forecast for Coverage, so that the metric reflects the rows ForecastBench will impute and score.
39. As a forecaster, I want only valid, unique, expected Forecasts counted toward Coverage, so that malformed or duplicate rows cannot inflate readiness.
40. As a forecaster, I want missing Forecasts listed as warnings, so that I can see exactly what ForecastBench would impute to `0.5`.
41. As a forecaster, I want Submission Preflight to fail below 95% Coverage in either category, so that a passing result meets ForecastBench leaderboard eligibility rules.
42. As a forecaster, I want a passing result with warnings when Coverage is at least 95% but Forecasts or optional expectations are missing, so that upstream tolerance is represented accurately.
43. As a forecaster, I want complete Coverage to pass without warnings when no other warnings exist, so that clean submissions receive an unambiguous result.
44. As a forecaster, I want Forecast Set filenames enforced as `<forecast_due_date>.<organization_slug>.<N>.json`, so that submissions follow one deterministic convention.
45. As a forecaster, I want the filename date to match the referenced Question Set, so that the filename and content cannot indicate different rounds.
46. As a forecaster, I want the submission number constrained to `1`, `2`, or `3`, so that the filename reflects ForecastBench's per-round submission limit.
47. As a forecaster representing `Anonymous 9`, I want the Organization Slug to be `anonymous_9`, so that organization names with spaces remain suitable for filenames.
48. As a forecaster representing `ACME, Inc.`, I want the Organization Slug to be `acme_inc`, so that punctuation is normalized predictably.
49. As a forecaster, I want the Organization Slug derived by lowercasing the organization, preserving letters, digits, and hyphens, replacing other character runs with `_`, and trimming leading or trailing `_`, so that filename validation is deterministic.
50. As a forecaster, I want the filename Organization Slug to match the value derived from the Forecast Set's organization, so that file identity and content identity agree.
51. As a Python user, I want validation to return only `PASS`, `PASS_WITH_WARNINGS`, or `FAIL` plus a Validation Artifact path, so that the public result remains simple.
52. As a CLI user, I want `fbtk validate` to print the overall status and Validation Artifact path, so that console output remains concise.
53. As an automation author, I want exit code `0` for a successful download, `PASS`, or `PASS_WITH_WARNINGS`, so that successful workflows continue normally.
54. As an automation author, I want exit code `1` for a completed Submission Preflight with `FAIL`, so that incompatibility is distinguishable from execution failure.
55. As an automation author, I want exit code `2` for invalid CLI usage or operational failure, so that broken invocations and infrastructure problems are distinguishable from invalid Forecast Sets.
56. As a forecaster, I want a Markdown Validation Artifact generated for every completed preflight, including malformed JSON and missing reference data, so that failures remain reviewable.
57. As a forecaster, I want the Validation Artifact stored under the Forecast Workspace's `.forecastbench/validation/` directory, so that reports have a predictable home.
58. As a forecaster, I want a deterministic `<forecast-set-stem>.validation.md` artifact name, so that I can reference the report from other forecasting work.
59. As a forecaster, I want revalidation to atomically replace the report at the same path, so that references remain stable without accumulating timestamped files.
60. As a reviewer, I want the Validation Artifact to identify the toolkit version, so that I know which implementation produced the result.
61. As a reviewer, I want the Forecast Set and Question Set paths and SHA-256 hashes recorded, so that the report identifies the exact inputs it assessed.
62. As a reviewer, I want filename and header checks recorded, so that identity mismatches are visible.
63. As a reviewer, I want a Market Question and Dataset Question Coverage summary, so that readiness is understandable at a glance.
64. As a reviewer, I want complete errors grouped under an Errors heading, so that blocking findings are easy to scan.
65. As a reviewer, I want complete warnings grouped under a Warnings heading, so that non-blocking findings remain separate from errors.
66. As a reviewer, I want each finding to identify its row and field when applicable, so that a forecaster can locate the problem quickly.
67. As a reviewer, I want checks skipped because prerequisites failed identified explicitly, so that absence of diagnostics is not mistaken for success.
68. As a forecaster, I want raw reasoning omitted from the Validation Artifact, so that a shareable report does not duplicate potentially large or sensitive rationale text.
69. As a Python user, I want Forecast Set incompatibilities returned as `FAIL` rather than raised as exceptions whenever a Validation Artifact can be written, so that expected preflight outcomes share one result model.
70. As a Python user, I want one public `ToolkitError` for operational failures, so that callers can catch infrastructure failures without learning internal exception hierarchies.
71. As a maintainer, I want the runtime implementation to use only the Python standard library where feasible, so that installation in forecasting repositories remains lightweight.
72. As a maintainer, I want to use `pytest`, `ty`, and `ruff` for development, so that tests, type checking, and formatting remain consistent with the repository toolchain.
73. As a maintainer, I want ForecastBench rules concentrated behind the two package-level functions, so that Python and CLI behavior cannot drift.
74. As a maintainer, I want the GitHub transport hidden behind a private internal seam with production and fake adapters, so that network behavior is testable without expanding the public interface.
75. As a maintainer, I want no public workspace object in version one, so that an interface without configuration or variable state does not add shallow abstraction.
76. As a maintainer, I want future artifact operations such as Resolution Set download to be addable as package functions, so that the small interface can expand without breaking callers.
77. As a maintainer, I want validation rules to ship with normal toolkit releases rather than scrape upstream documentation at runtime, so that behavior is deterministic and repair remains under project control.
78. As a maintainer, I want historical Question Sets containing legacy combination questions to download successfully but fail preflight as unsupported, so that current submissions stay simple without corrupting historical data access.

## Implementation Decisions

- The distribution is named `forecastbench-toolkit`, the Python import namespace is `forecastbench_toolkit`, and the sole CLI executable is `fbtk`.
- The public Python seam consists of two package-level functions: `download_question_set`, which accepts an optional forecast due date, and `validate`, which accepts one Forecast Set path.
- Each public operation captures the current working directory once and treats it as the Forecast Workspace. There is no workspace argument, persistent configuration, or installation-relative path resolution.
- The `fbtk` CLI is a thin adapter over the public Python seam and contains no download, validation, Coverage, filename, or artifact policy of its own.
- `fbtk download question` downloads the latest published LLM Question Set, while its optional ISO-date argument selects a historical round.
- The Question Set store is the Forecast Workspace's `.forecastbench/datasets/question_sets/` runtime directory. Latest-pointer content is stored under the canonical dated filename embedded in the verified Question Set.
- Question Set downloads verify HTTP success, valid JSON, required embedded metadata, agreement between requested and embedded round identity, and canonical question-set naming before installation.
- Question Set installation uses a temporary sibling file and atomic replacement. An absent destination becomes `DOWNLOADED`, byte-identical content becomes `ALREADY_PRESENT`, and conflicting existing content raises `ToolkitError` without modification. Version one has no force-overwrite operation.
- `download_question_set` returns a `QuestionSetDownload` containing a `DownloadStatus` of `DOWNLOADED` or `ALREADY_PRESENT` and the canonical local path.
- `fbtk validate` and `validate` accept exactly one Forecast Set. Directory discovery, globs, and batch reports are not supported.
- Submission Preflight is offline, never auto-downloads its reference, and requires the exact Question Set named by the Forecast Set to exist in the workspace Question Set store.
- Submission Preflight is read-only with respect to the Forecast Set and Question Set. It performs no coercion, repair, source normalization, date truncation, or rewrite.
- The JSON reader rejects duplicate object keys and non-standard numeric constants rather than accepting Python's permissive defaults.
- Required top-level fields are `organization`, `model`, `model_organization`, `question_set`, and `forecasts`. Identity values must be non-empty strings and `forecasts` must be an array.
- Required Forecast fields are `id`, `source`, `forecast`, and `resolution_date`. `reasoning` is optional and, when present, must be a string or null.
- Unknown top-level and Forecast fields produce warnings rather than errors.
- A valid probability is a JSON number other than a boolean, is finite, and lies in the inclusive interval `[0,1]`.
- Current-format Question Sets require string identifiers. A referenced legacy Question Set containing an array-valued combination identifier produces an unsupported-format error; the downloader itself may still store that historical Question Set.
- Expected Market Question Forecast identities consist of source and identifier and require a null resolution date. Expected Dataset Question Forecast identities consist of source, identifier, and each exact resolution date listed by the Question Set.
- Unknown identities, invalid Market Question resolution dates, invalid Dataset Question resolution dates, and duplicate expected identities are errors.
- Coverage counts only valid, unique Forecasts matching expected identities. Market Question Coverage and Dataset Question Coverage are calculated separately, and every requested Dataset Question resolution date contributes one expected Forecast.
- Missing expected Forecasts produce warnings and are listed completely. Coverage below 95% in either category adds an error; Coverage at or above 95% remains eligible to pass.
- Forecast Set filenames must conform to `<forecast_due_date>.<organization_slug>.<N>.json`, the date must match the referenced Question Set, and `N` must be `1`, `2`, or `3`.
- The Organization Slug is derived from the Forecast Set organization by lowercasing it, preserving letters, digits, and hyphens, replacing every other character run with `_`, and removing leading or trailing `_`. The derived value must exactly equal the filename segment.
- `validate` returns a `ValidationResult` with a `ValidationStatus` of `PASS`, `PASS_WITH_WARNINGS`, or `FAIL` and a Validation Artifact path. It does not expose the internal finding model.
- `PASS` means no errors or warnings, `PASS_WITH_WARNINGS` means at least one warning and no errors, and `FAIL` means at least one error.
- Submission defects, missing input, malformed JSON, and missing reference data are represented as findings and return `FAIL` whenever a Validation Artifact can be written. Operational failures that prevent completion or artifact creation raise the single public `ToolkitError`.
- The Validation Artifact is written to the Forecast Workspace's `.forecastbench/validation/` runtime directory with the deterministic `<forecast-set-stem>.validation.md` name. Revalidation atomically replaces the prior artifact.
- Every Validation Artifact contains overall status, toolkit version, input paths and SHA-256 hashes, filename and header results, separate Coverage totals, checks not run, a complete Errors group, and a complete Warnings group.
- Findings include row and field pointers when applicable. Raw Forecast reasoning and other raw payload text are not copied into the artifact.
- CLI exit code `0` represents successful download, `PASS`, or `PASS_WITH_WARNINGS`; exit code `1` represents a completed `FAIL`; exit code `2` represents invalid CLI usage or operational failure.
- Runtime code uses only the Python 3.12 standard library where feasible. Existing development dependencies remain available for testing, type checking, and formatting.
- GitHub is a true external dependency behind a private internal source seam. The production adapter uses the standard-library HTTP client and tests use a fake adapter; neither adapter is part of the public interface.
- The filesystem is exercised directly through temporary Forecast Workspaces rather than hidden behind a hypothetical public port.
- Validation rules are maintained in toolkit code and released through normal package versions. There is no separate contract-version system and no runtime wiki scraping.
- The design follows ADR-0001 for Organization Slug filenames and ADR-0002 for package functions with an implicit current Forecast Workspace.

## Testing Decisions

- The package-root `download_question_set` and `validate` functions are the single primary behavioral seam. Tests exercise observable results, raised `ToolkitError`, workspace files, and Validation Artifact contents without reaching past this seam into internal helpers.
- Tests use real temporary directories as Forecast Workspaces and temporarily set the current working directory, covering the same filesystem behavior used in production.
- Tests substitute the true external GitHub dependency with a private fake adapter. No test requires live network access, and no public dependency-injection interface is introduced.
- Download tests cover latest-pointer resolution, explicit historical dates, canonical naming, embedded metadata agreement, verified storage, atomic success, identical-content idempotency, conflict preservation, malformed upstream content, HTTP failures, and operational filesystem failures.
- Submission Preflight tests cover missing Forecast Sets, malformed JSON, duplicate JSON keys, non-standard numeric constants, wrong top-level types, missing required fields, empty identity fields, optional reasoning types, and unknown-field warnings.
- Forecast-row tests cover booleans, strings, non-finite values, out-of-range probabilities, missing fields, Market Question null resolution dates, Dataset Question exact resolution dates, unknown identities, duplicate identities, and strict refusal to coerce.
- Coverage tests use compact Question Set fixtures containing both Market Questions and Dataset Questions with different resolution-date counts. They verify category-specific denominators, valid-row counting, complete missing-Forecast warnings, the exact 95% threshold, and all three Validation Status values.
- Filename tests cover date agreement, submission numbers `1` through `3`, rejected numbers, Organization Slug derivation, punctuation and whitespace normalization, leading and trailing separators, and filename/header agreement.
- Legacy tests verify that historical Question Sets with combination identifiers can be downloaded but cause a clear unsupported-format preflight failure.
- Validation Artifact tests assert the stable runtime name, atomic replacement, status, toolkit version, SHA-256 input identity, Coverage summary, separate Errors and Warnings groups, row and field pointers, skipped checks, and omission of raw reasoning.
- Failure-model tests verify that submission defects return `FAIL` plus an artifact, while failures that prevent artifact creation raise `ToolkitError`.
- CLI tests are deliberately thin: they verify command parsing, mapping to the Python seam, concise status/path output, historical-date parsing, and exit codes `0`, `1`, and `2`. They do not duplicate the validation matrix.
- The full behavior suite runs with `pytest`; `ty` verifies the public type surface and internal annotations; `ruff` verifies formatting and lint rules.
- Good tests assert public behavior and durable artifacts rather than internal classes, helper calls, or implementation ordering. Tests should continue to pass when internal parsing, finding collection, Markdown rendering, or transport composition is refactored without changing the public contract.
- There is no existing source or test implementation in this repository to use as behavioral prior art. The glossary, ADRs, agreed public interface, and current ForecastBench submission examples are the authoritative starting points.

## Out of Scope

- Generating Forecasts or Forecast Sets.
- Forecasting strategy, prompting, model orchestration, or reasoning generation.
- ForecastBench scoring, resolution, leaderboard calculation, or score prediction.
- Uploading Forecast Sets to GCP, email fallback, credentials, registration, or submission scheduling.
- Downloading Resolution Sets in version one.
- Validating ForecastBench-provided Question Sets or Resolution Sets as user-authored artifacts.
- Automatically downloading a Question Set during Submission Preflight.
- Supporting a configurable Forecast Workspace, workspace override, or multiple Forecast Workspaces in one process.
- Batch validation, directory scanning, glob expansion, aggregate reports, or validation history.
- Automatic repair, normalization of Forecast content, rewriting, or a force-overwrite mode.
- Supporting legacy combination-question Forecast semantics.
- Public validation-rule plugins, alternate report renderers, alternate upstreams, or a public transport interface.
- Runtime dependency on dataframe, schema-validation, CLI-framework, or rich-terminal libraries unless a future implementation proves the standard library infeasible.
- A separate ForecastBench contract-version identifier or runtime scraping of the ForecastBench wiki.
- Automatic `.gitignore` modification.

## Further Notes

- The design reflects the ForecastBench submission wiki and published Question Set behavior reviewed on 2026-07-18.
- ForecastBench currently requires separate 95% Market Question and Dataset Question Coverage for leaderboard inclusion and imputes missing Forecasts to `0.5`; the toolkit reports missing Forecasts even when the threshold is met.
- `latest-llm.json` is a pointer to a canonical dated Question Set and must not become the local stored filename.
- The Validation Artifact is the detailed human-facing result; the Python and CLI surfaces intentionally expose only the overall status and artifact path.
- Additional operations such as `download_resolution_set` may be added as package functions when needed. A stateful workspace interface should be reconsidered only if real workspace configuration or multi-workspace use appears.
- The spec is ready for implementation under the `ready-for-agent` triage state.
