# ForecastBench Toolkit

ForecastBench Toolkit downloads round-specific Question Sets and Resolution Sets, runs Submission Preflight on a Forecast Set before submission, and grades a submitted Forecast Set as its questions resolve. It requires Python 3.12 or newer and has no runtime dependency outside the Python standard library.

## Install

Supported remote installations come from the public GitHub repository and name an exact release tag. The first supported release is `v0.1.0`; do not substitute a branch or a floating tag when you need a reproducible installation.

### Project dependency: Python API and CLI

Add the toolkit to a forecasting repository when that project imports the Python API or should lock the CLI alongside its other dependencies:

```console
uv add 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.1.0'
```

uv records the Git source in `pyproject.toml` and resolves the exact tagged commit in `uv.lock`; commit both files with the project. Imports and the CLI then run inside that project environment:

```console
uv run python -c 'import forecastbench_toolkit'
uv run fbtk --help
```

To upgrade, deliberately select the next published exact tag and run `uv add` again. For example, after `v0.2.0` exists:

```console
uv add 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.2.0'
```

### Standalone CLI tool: isolated command

Install `fbtk` in an isolated uv-managed environment when you want to invoke it directly from any Forecast Workspace without prefixing every command with `uv run`:

```console
uv tool install 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.1.0'
```

If the uv tool executable directory is not already on `PATH`, update the shell configuration once and start a new shell:

```console
uv tool update-shell
```

The command is then available directly:

```console
fbtk --help
```

This tool installation exposes the CLI but does not make `forecastbench_toolkit` importable inside an unrelated Python project; use the project-dependency installation when Python imports are needed.

To upgrade the isolated tool, reinstall it from the next published exact tag. For example, after `v0.2.0` exists:

```console
uv tool install 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.2.0'
```

Each supported version remains available through its own immutable `vX.Y.Z` tag. GitHub may label a Release as “Latest,” but that label is not a Git ref and is not an installation source.

### Exact local build from a source checkout

To install an exact build from a source checkout, first run `make build` in the toolkit checkout. Then install the generated wheel using the mode you need:

```console
# From the forecasting repository, for Python and CLI use:
uv add /path/to/forecastbench-toolkit/dist/forecastbench_toolkit-0.1.0-py3-none-any.whl

# From any directory, for direct CLI use:
uv tool install --force /path/to/forecastbench-toolkit/dist/forecastbench_toolkit-0.1.0-py3-none-any.whl
```

CLI examples below use `uv run fbtk ...` for the project-dependency mode. After a standalone tool installation, omit `uv run` and start each command with `fbtk`.

## Forecast Workspace

The current working directory is the Forecast Workspace. Run each command from the forecasting repository that should own the managed Question Sets, Resolution Sets, Validation Artifacts, and Grading Artifacts; behavior never depends on the toolkit source checkout or installation directory.

Runtime artifacts stay under that workspace:

```text
.forecastbench/
├── datasets/
│   ├── question_fixed_effects/
│   │   └── question_fixed_effects.tournament_leaderboard.json
│   ├── question_sets/
│   │   └── <forecast_due_date>-llm.json
│   └── resolution_sets/
│       └── <forecast_due_date>_resolution_set.json
├── grading/
│   └── <forecast-set-stem>.grading.md
└── validation/
    └── <forecast-set-stem>.validation.md
```

The toolkit does not modify `.gitignore`; decide in the forecasting repository whether `.forecastbench/` should be tracked.

## 1. Download a Question Set

The latest workflow resolves the upstream latest pointer and stores the verified Question Set under its canonical dated filename, never as `latest-llm.json`.

CLI:

```console
uv run fbtk download question
```

Python:

```python
from forecastbench_toolkit import download_question_set

download = download_question_set()
print(download.status, download.path)
```

For a historical round, provide its Forecast Due Date.

CLI:

```console
uv run fbtk download question --date 2024-03-15
```

Python:

```python
from datetime import date

from forecastbench_toolkit import download_question_set

download = download_question_set(date(2024, 3, 15))
print(download.status, download.path)
```

Both forms print or return the canonical path under `.forecastbench/datasets/question_sets/` in the current Forecast Workspace.

## 2. Download a Resolution Set

Resolution Sets are ForecastBench's published, progressively updated records for a Question Set. A Resolution Set download always requires the round's Forecast Due Date; there is no implicit latest selection or round discovery.

CLI:

```console
uv run fbtk download resolution --date 2024-03-15
```

Python:

```python
from datetime import date

from forecastbench_toolkit import download_resolution_set

download = download_resolution_set(date(2024, 3, 15))
print(download.status, download.path)
```

Both forms download the exact `<forecast_due_date>_resolution_set.json` artifact and return its canonical path under `.forecastbench/datasets/resolution_sets/` in the current Forecast Workspace. The operation verifies the Resolution Set envelope before making it visible, but treats resolution rows as opaque and permits unresolved entries and additional envelope fields.

Resolution Set retrieval is independent: it neither requires nor implicitly downloads the corresponding Question Set. Every successful call atomically replaces the managed destination, even when the bytes are unchanged, and reports `DOWNLOADED`; there is no Resolution Set-specific cache status. A download, verification, or replacement failure leaves an existing managed copy untouched.

## 3. Prepare one Forecast Set

Prepare exactly one JSON Forecast Set for the downloaded Question Set. Its filename must follow `<forecast_due_date>.<organization_slug>.<N>.json`, where `N` is `1`, `2`, or `3`, and its `question_set` field must name the exact canonical cached Question Set filename.

Forecast generation is outside the toolkit's scope. Submission Preflight assesses a file that already exists.

## 4. Run Submission Preflight

CLI:

```console
uv run fbtk validate 2024-03-15.example_org.1.json
```

The command prints only the overall status and Validation Artifact path, for example:

```text
PASS /path/to/forecast-repository/.forecastbench/validation/2024-03-15.example_org.1.validation.md
```

Python:

```python
from forecastbench_toolkit import ToolkitError, validate

try:
    result = validate("2024-03-15.example_org.1.json")
except ToolkitError as error:
    print(f"Submission Preflight could not run: {error}")
else:
    print(result.status, result.artifact_path)
```

`validate` and `fbtk validate` accept one Forecast Set path, not a directory, glob, or batch. The exact Question Set must already be present in the current workspace cache because Submission Preflight is offline and never downloads references automatically.

Submission Preflight is read-only with respect to the Forecast Set and Question Set: it does not coerce, normalize, repair, or rewrite either input. It writes or atomically replaces only the deterministic Markdown file under `.forecastbench/validation/`.

## 5. Review the Validation Artifact

Open the returned `.validation.md` file before submission. It records the toolkit version; Forecast Set and Question Set paths and SHA-256 hashes; header, filename, Forecast-row, and compatibility checks; separate Market Question and Dataset Question Coverage; skipped checks; and complete Errors and Warnings sections with row and field pointers where applicable.

The artifact omits raw Forecast reasoning and other raw payload values so it can be shared for review without duplicating that content. Re-running Submission Preflight for the same Forecast Set atomically replaces the artifact at the same stable path.

## 6. Grade a submitted Forecast Set

Grading scores a submitted Forecast Set by the rules of ForecastBench's leaderboard. It reports raw Brier Scores and, once ForecastBench publishes the round's Question Difficulty, the Brier Index. Run it after ForecastBench publishes the round's Resolution Set, and again as more questions resolve.

CLI:

```console
uv run fbtk grade 2024-03-15.example_org.1.json
```

The command prints `GRADED` and the Grading Artifact path, for example:

```text
GRADED /path/to/forecast-repository/.forecastbench/grading/2024-03-15.example_org.1.grading.md
```

Python:

```python
from forecastbench_toolkit import grade

result = grade("2024-03-15.example_org.1.json")
print(result.market.brier_score, result.dataset.brier_score)
print(result.overall_brier_index)
```

Grading reads the round from the Forecast Set's `question_set` field, which must name a canonical Question Set such as `2024-03-15-llm.json`. It does not need the Question Set or a passing Submission Preflight, so you can grade a Forecast Set exactly as you submitted it.

Grading only downloads. It never uploads the Forecast Set or the Grading Artifact, and it never changes the Forecast Set file.

### How Grading scores Forecasts

Grading scores every resolved row in the Resolution Set:

- Each Forecast gets a Brier Score of `(forecast - resolved_to)²`. Lower is better.
- A Market Question Forecast matches on source and id. Its `resolution_date` is ignored.
- A Dataset Question Forecast matches on source, id, and the first ten characters of its resolution date. Each requested resolution date is a separate Forecast.
- Sources are compared in lowercase.
- A row with no usable Forecast gets an Imputed Forecast of 0.5, as ForecastBench does. A Forecast is unusable when its probability is missing, is not a number, or is outside 0 to 1, or when a Dataset Question Forecast names a resolution date that the round did not request.
- An unresolved Market Question is counted but not scored. Its current market price is ignored.
- Combination questions, whose id is a list, are left out.

A round requests the resolution dates 7, 30, 90, 180, and 365 days after its forecast due date. Grading also counts every resolution date of a Dataset Question row in the Resolution Set as requested, because older rounds used longer horizons.

ForecastBench rejects a Forecast Set that has two usable Dataset Question Forecasts for the same source, id, and requested resolution date, so Grading stops with an error for one. Duplicate Forecasts on a date that the round did not request are unusable and do not stop Grading. When a Market Question has more than one usable Forecast, Grading scores each one as a separate row, as ForecastBench does. Each row counts toward the scored and unresolved counts, the Brier Score, the Brier Index, and the share of Imputed Forecasts.

ForecastBench leaves a Forecast Set off the leaderboard when more than 5% of its Forecasts are Imputed Forecasts. Grading counts the share among resolved Dataset Question rows and all Market Question rows, for each question type and overall, and adds a warning when any share is above 5%.

### Brier Index

The Brier Index is the number on ForecastBench's tournament leaderboard. It adjusts each Brier Score for Question Difficulty, ForecastBench's estimate of the Brier Score that a typical forecaster earns on that outcome, so that rounds of unequal difficulty compare fairly. ForecastBench publishes Question Difficulty in `question_fixed_effects.tournament_leaderboard.json`. [ADR 0004](docs/adr/0004-grade-with-published-question-difficulty.md) records why Grading uses that file.

For each question type, Grading uses the scored rows that have Question Difficulty:

1. The adjusted score is the mean of each Brier Score minus its Question Difficulty.
2. The rescaled score is the adjusted score plus the mean Question Difficulty of every record of that question type in the file, across all rounds.
3. The Brier Index is `(1 - √rescaled score) × 100`. 100 is perfect, and 50 matches always forecasting 0.5 on questions of average difficulty.

The overall Brier Index applies step 3 to the mean of the Market Question and Dataset Question rescaled scores, so the two question types have equal weight.

ForecastBench's preliminary leaderboard lists a round before the round joins the tournament leaderboard, and it shows only the Dataset Brier Index. To compare with a number from the preliminary leaderboard, use the Dataset Questions row.

A resolved row without Question Difficulty counts toward the Brier Score but not the Brier Index. The Grading Artifact shows both counts.

The Brier Index is `unavailable`, and a warning says why, in these cases:

- ForecastBench has not published Question Difficulty for the round. A round joins the tournament leaderboard no earlier than 50 days after its forecast due date, and only after enough of its questions resolve. The warning gives that earliest date. Grade again after it.
- No scored row of that question type has Question Difficulty.
- The rescaled score is below 0, so it has no square root.

The overall Brier Index also needs a rescaled score for both question types.

ForecastBench estimates Question Difficulty again every night. The Brier Index of a Forecast Set can change between gradings even when no question resolved.

### Refresh and offline use

Each run refreshes two files from `forecastingresearch/forecastbench-datasets` on GitHub: the round's Resolution Set, under `.forecastbench/datasets/resolution_sets/`, and the Question Difficulty file, under `.forecastbench/datasets/question_fixed_effects/`. Grading checks each download and records one of three refresh states for each file:

| Refresh state | Meaning |
| --- | --- |
| `UPDATED` | The download differs from the copy in the Forecast Workspace, or there was no copy. Grading replaced the copy. |
| `UNCHANGED` | The download matches the copy, so Grading left the copy as it was. |
| `KEPT_EXISTING` | The download or its check failed. Grading used the copy already in the Forecast Workspace, which may be out of date, and adds a warning that gives the reason. |

To grade offline, grade once while you are online so that the Forecast Workspace has both files. If a refresh fails and the Forecast Workspace has no copy of that file, Grading stops with an error.

## 7. Read the Grading Artifact

Open the returned `.grading.md` file. It has these sections:

- **Forecast Set** gives the Forecast Set path, its SHA-256 hash, its Question Set, and the round's forecast due date.
- **Data** gives the path and refresh state of the Resolution Set and the Question Difficulty file. **Latest Resolution Date** is the latest resolution date among the resolved rows, which shows how far the round had resolved. **Latest Question Difficulty Round** is the latest forecast due date in the Question Difficulty file, which shows which leaderboard update Grading used.
- **Scores** has one row for Market Questions and one for Dataset Questions. **Scored** counts the resolved Forecasts. **Unresolved** counts the Market Questions that are still open. **Imputed** counts the rows that got an Imputed Forecast. **Brier Score** is the mean Brier Score of the scored rows. **With Question Difficulty** counts the scored rows that have Question Difficulty. **Brier Index** is the Brier Index of those rows. The **Overall** row adds up the counts and gives the overall Brier Index. Its Brier Score is `n/a`, because the leaderboard reports no overall Brier Score.
- **Brier Score by source** gives the mean Brier Score for each source, such as `acled` or `polymarket`.
- **Warnings** lists anything that affects how you read the numbers.

A value is `unavailable` when Grading cannot compute it, such as a Brier Score for a question type with no resolved rows. Grading again replaces the Grading Artifact for that Forecast Set. Warnings never change the exit code. `grade` returns the same numbers in a `GradingResult`.

## Outcomes and exit codes

| Outcome | Meaning | CLI exit code |
| --- | --- | ---: |
| `DOWNLOADED` | A verified Question Set was newly installed, or a Resolution Set was successfully refreshed and atomically replaced. | `0` |
| `ALREADY_PRESENT` | A Question Set's canonical path already contained byte-identical content, so the file was not rewritten. Resolution Set downloads do not return this status. | `0` |
| `PASS` | Submission Preflight completed with no errors or warnings. | `0` |
| `PASS_WITH_WARNINGS` | Submission Preflight completed with one or more warnings and no errors; review the artifact before submission. | `0` |
| `FAIL` | Submission Preflight completed with at least one error; the artifact contains the findings. | `1` |
| `GRADED` | Grading completed and wrote the Grading Artifact, with or without warnings. | `0` |
| Operational error or invalid CLI usage | The operation could not complete, or the invocation was invalid; CLI errors are written to standard error. | `2` |

`FAIL` is a completed assessment, not an execution failure. Missing Forecast Sets, malformed Forecast Set JSON, missing cached Question Sets, and submission-readiness findings return `FAIL` whenever the Validation Artifact can be written. Python callers receive the result statuses above and catch the single public `ToolkitError` for operational failures.

## Recovery

- Missing Question Set: read the exact canonical filename in the `FAIL` artifact, download that round with `uv run fbtk download question --date YYYY-MM-DD`, and rerun Submission Preflight. Validation stays offline and will not fetch it for you.
- Conflicting cached Question Set: the downloader preserves a Question Set whose bytes differ from verified upstream content and reports an operational error. Compare the cached file with the trusted upstream artifact, then explicitly move or remove the incorrect copy only after deciding which content should be retained; there is no force-overwrite option.
- Failed Resolution Set refresh: an existing managed Resolution Set remains untouched when download, verification, or replacement fails. Correct the network, upstream publication, or workspace permissions and rerun the command; a successful retry replaces the managed copy unconditionally, and the toolkit keeps no backup or version history.
- Failed Grading refresh: Grading uses the copy already in the Forecast Workspace and reports `KEPT_EXISTING`. Read the warning in the Grading Artifact, correct the network access, and grade again for current numbers.
- Submission findings: open the artifact's Errors and Warnings sections, update the Forecast Set in the forecasting workflow, and rerun Submission Preflight. The toolkit reports findings but never repairs or rewrites the Forecast Set.
- Operational failure: for downloads, check network access and upstream availability; for either operation, check that the current directory is the intended Forecast Workspace and that the relevant inputs and `.forecastbench/` directories are readable or writable as required. Correct the environment and rerun; do not treat exit code `2` as a submission finding.

## Version-one boundaries

Version one has no configurable workspace or workspace override, batch validation, directory scanning, glob expansion, automatic Question Set download during validation, Question Set force overwrite, automatic repair or normalization, validation history, or legacy combination-question Forecast semantics. Resolution Set downloads take one explicitly dated artifact: there is no latest selection, round discovery, batch or date-range retrieval, row-level validation, or Submission Preflight integration. Grading takes one Forecast Set at a time and does not combine rounds, report confidence intervals, or rank teams. The toolkit does not generate Forecasts, upload submissions, manage credentials, or modify `.gitignore`.

The public Python interface is intentionally limited to `download_question_set`, `download_resolution_set`, `validate`, `grade`, their result and status values (`QuestionSetDownload`, `ResolutionSetDownload`, `DownloadStatus`, `ValidationResult`, `ValidationStatus`, `GradingResult`, `QuestionTypeGrade`, and `RefreshStatus`), and `ToolkitError`. The `fbtk` CLI delegates to those same package-level operations so Python and CLI behavior share one policy implementation.

## Development

The repository uses `uv` and a small Makefile for the common developer and coding-agent workflows:

| Command | Purpose |
| --- | --- |
| `make check` | Run Ruff linting, Ruff format verification, and `ty` type checking. |
| `make fix` | Apply safe Ruff fixes and formatting, then run `make check`. |
| `make test` | Run `make check`, then the full pytest suite. |
| `make build` | Run `make test`, then build the source distribution and wheel. |
| `make release-check RELEASE_VERSION=<version>` | Require an exact package-version match, then run `make build` without publishing. |

The dependencies deliberately enforce `build → test → check`, so a build cannot proceed after failed linting, formatting, type checking, or tests.

Coding agents read [AGENTS.md](AGENTS.md). The maintainer's own agent setup, with pinned skills and personal instructions, is in [docs/maintenance.md](docs/maintenance.md). Contributors don't need it.

Maintainers publish supported exact-tag GitHub versions with the manual [release procedure](docs/releasing.md).
