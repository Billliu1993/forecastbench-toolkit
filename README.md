# ForecastBench Toolkit

ForecastBench Toolkit is a Python package and the `fbtk` command for ForecastBench participants. It downloads a round's Question Set and Resolution Set, runs Submission Preflight on a Forecast Set before you submit it, and grades a submitted Forecast Set as its questions resolve. It needs Python 3.12 or newer and has no runtime dependency outside the Python standard library.

The toolkit is an independent project. It is not affiliated with or endorsed by ForecastBench or the Forecasting Research Institute.

## Install

Install from the public GitHub repository and name an exact release tag, such as `v0.2.0`. A branch or a floating tag does not give a reproducible installation.

### As a project dependency

Add the toolkit to a forecasting repository when the project imports the Python API, or when you want the CLI locked with the project's other dependencies:

```console
uv add 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.2.0'
```

uv records the Git source in `pyproject.toml` and the exact tagged commit in `uv.lock`. Commit both files. Then run imports and the CLI inside the project environment:

```console
uv run python -c 'import forecastbench_toolkit'
uv run fbtk --help
```

To upgrade, run `uv add` again with the next published tag. For example, after `v0.3.0` exists:

```console
uv add 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.3.0'
```

### As a standalone CLI tool

Install `fbtk` in its own uv-managed environment when you want to run it from any Forecast Workspace without `uv run`:

```console
uv tool install 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.2.0'
```

If the uv tool directory is not on your `PATH`, update your shell configuration once, and then start a new shell:

```console
uv tool update-shell
```

Then run the command directly:

```console
fbtk --help
```

This installation gives you the CLI only. It does not make `forecastbench_toolkit` importable in another Python project. For Python imports, install the toolkit as a project dependency.

To upgrade, reinstall from the next published tag. For example, after `v0.3.0` exists:

```console
uv tool install 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.3.0'
```

Each supported version stays available through its own `vX.Y.Z` tag. GitHub can label a release "Latest", but that label is not a Git ref, so you cannot install from it.

### From a local build

To install an exact build from a source checkout, run `make build` in the toolkit checkout. Then install the wheel from `dist/`:

```console
# From the forecasting repository, for the Python API and the CLI:
uv add /path/to/forecastbench-toolkit/dist/forecastbench_toolkit-0.2.0-py3-none-any.whl

# From any directory, for the CLI only:
uv tool install --force /path/to/forecastbench-toolkit/dist/forecastbench_toolkit-0.2.0-py3-none-any.whl
```

The CLI examples below use `uv run fbtk`, for a project dependency. After a standalone installation, leave out `uv run`.

## Forecast Workspace

The current working directory is the Forecast Workspace. Run each command from the forecasting repository that should hold the toolkit's files. The toolkit's own checkout or installation directory never changes the result.

The toolkit keeps its files under `.forecastbench/` in the Forecast Workspace:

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

The toolkit does not change `.gitignore`. Decide in your forecasting repository whether to track `.forecastbench/`.

## 1. Download a Question Set

To download the latest round's Question Set, run:

```console
uv run fbtk download question
```

Python:

```python
from forecastbench_toolkit import download_question_set

download = download_question_set()
print(download.status, download.path)
```

The toolkit reads ForecastBench's `latest-llm.json` pointer, downloads the Question Set that it names, checks it, and saves it under its dated filename, such as `2024-03-15-llm.json`. It never saves a file named `latest-llm.json`.

To download an earlier round, give its forecast due date:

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

Both forms save the Question Set under `.forecastbench/datasets/question_sets/` and return its path.

## 2. Download a Resolution Set

A Resolution Set is ForecastBench's record of how a round's questions resolved. ForecastBench updates it as more questions resolve. Give the round's forecast due date. The toolkit does not pick a round for you.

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

Both forms download `<forecast_due_date>_resolution_set.json`, save it under `.forecastbench/datasets/resolution_sets/`, and return its path. Before it saves the file, the toolkit checks the top-level fields, such as `forecast_due_date` and `question_set`. It does not check the resolution rows, and it accepts unresolved rows and extra top-level fields.

A Resolution Set download does not need the Question Set, and it does not download it. Each successful download replaces the saved copy, even when the content has not changed, and reports `DOWNLOADED`. If the download, the check, or the replacement fails, the saved copy stays as it was.

## 3. Prepare one Forecast Set

Prepare one JSON Forecast Set for the downloaded Question Set:

- Name the file `<forecast_due_date>.<organization_slug>.<N>.json`, where `N` is `1`, `2`, or `3`.
- Set its `question_set` field to the Question Set's dated filename, such as `2024-03-15-llm.json`.

The toolkit does not generate Forecasts. Submission Preflight checks a Forecast Set that you already made.

## 4. Run Submission Preflight

```console
uv run fbtk validate 2024-03-15.example_org.1.json
```

The command prints the status and the Validation Artifact path, for example:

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

`validate` and `fbtk validate` take one Forecast Set path. They do not take a directory, a glob, or several files.

Submission Preflight runs offline and never downloads anything. Download the round's Question Set first.

Submission Preflight never changes, fixes, or reformats the Forecast Set or the Question Set. The only file it writes is the Validation Artifact under `.forecastbench/validation/`, which it replaces on each run.

## 5. Review the Validation Artifact

Open the `.validation.md` file before you submit. It records these details:

- The toolkit version.
- The paths and SHA-256 hashes of the Forecast Set and the Question Set.
- The result of the header, filename, Forecast row, and Question Set compatibility checks, and any check that was skipped.
- The Market Question and Dataset Question coverage.
- Every error and warning, with the row and field it applies to when there is one.

The artifact leaves out Forecast reasoning and other raw values from the Forecast Set, so you can share it for review. When you run Submission Preflight again on the same Forecast Set, it replaces the artifact at the same path.

## 6. Grade a submitted Forecast Set

Grading scores a submitted Forecast Set the way ForecastBench's leaderboard does. It always reports raw Brier Scores. When ForecastBench has published Question Difficulty for the round, it also reports the Brier Index. Grade a Forecast Set once ForecastBench publishes the round's Resolution Set, and again as more questions resolve.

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
for row in result.scored_forecasts:
    print(row.source, row.id, row.resolution_date, row.forecast, row.brier_score)
```

`result.scored_forecasts` holds each Scored Forecast that Grading used, with its outcome, its Brier Score, and its Question Difficulty. To compare two Forecast Sets for the same round question by question, pair their rows. The rows follow the same matching rules as the Brier Scores in the Grading Artifact. [Scored Forecasts](docs/grading.md#scored-forecasts) lists which rows Grading returns and the key that identifies a row.

Grading reads the round from the Forecast Set's `question_set` field, which must name a dated Question Set, such as `2024-03-15-llm.json`. Grading does not need the Question Set or a passing Submission Preflight, so you can grade a Forecast Set exactly as you submitted it.

Grading only downloads files. It never uploads the Forecast Set or the Grading Artifact, and it never changes the Forecast Set.

For the rules that Grading uses to match and score Forecasts and to compute the Brier Index, see [How Grading scores a Forecast Set](docs/grading.md).

### Refresh and offline use

By default, each run downloads two files from `forecastingresearch/forecastbench-datasets` on GitHub, and refreshes the copies in the Forecast Workspace:

- The round's Resolution Set, under `.forecastbench/datasets/resolution_sets/`.
- The Question Difficulty file, under `.forecastbench/datasets/question_fixed_effects/`.

Grading records one of four refresh states for each file:

| Refresh state | Meaning |
| --- | --- |
| `UPDATED` | The download differs from the copy in the Forecast Workspace, or there was no copy. Grading replaced the copy. |
| `UNCHANGED` | The download matches the copy. Grading left the copy as it was. |
| `KEPT_EXISTING` | The download or its check failed. Grading used the copy already in the Forecast Workspace, which may be out of date, and added a warning that gives the reason. |
| `SKIPPED` | You asked Grading to skip the refresh. Grading made no download, used the copy already in the Forecast Workspace, and added no warning. |

To skip the refresh, add `--no-refresh`:

```console
uv run fbtk grade --no-refresh 2024-03-15.example_org.1.json
```

In Python, call `grade("2024-03-15.example_org.1.json", refresh=False)`. Grading checks each saved copy as it checks a download. If a copy is missing or fails the check, Grading stops with an error that names the file.

Skip the refresh when you compare Forecast Sets that you grade on different days. ForecastBench re-estimates Question Difficulty every night, and the Resolution Set changes as questions resolve. So a grade from today can use different data from a grade made yesterday. The saved copies may be out of date. The **Latest Resolution Date** and the **Latest Question Difficulty Round** in the Grading Artifact show how current they are.

To grade offline, first grade once while you are online, so that the Forecast Workspace has both files. Then grade with `--no-refresh`. Without the flag, Grading tries each download. When a download fails, Grading uses the saved copy and reports `KEPT_EXISTING`. If a refresh fails and the Forecast Workspace has no copy of that file, Grading stops with an error.

## 7. Read the Grading Artifact

Open the `.grading.md` file. It has these sections:

- **Forecast Set** gives the Forecast Set path, its SHA-256 hash, its Question Set, and the round's forecast due date.
- **Data** gives the path and refresh state of the Resolution Set and of the Question Difficulty file. **Latest Resolution Date** is the latest resolution date among the resolved rows. A resolved Market Question can carry a resolution date in the future, so this date can be later than the day you grade. **Latest Question Difficulty Round** is the latest forecast due date in the Question Difficulty file, which shows which leaderboard update Grading used.
- **Scores** is a table with one row for Market Questions, one for Dataset Questions, and an Overall row. The columns are described below.
- **Brier Score by source** gives the mean Brier Score for each source, such as `acled` or `polymarket`.
- **Warnings** lists anything that changes how you read the numbers.

The **Scores** table has these columns:

| Column | Meaning |
| --- | --- |
| Scored | Forecasts on resolved questions. |
| Unresolved | Forecasts on Market Questions that are still open. |
| Imputed | Rows that got an Imputed Forecast of 0.5. |
| Brier Score | The mean Brier Score of the scored rows. Lower is better. The Overall row shows `n/a`, because the leaderboard reports no overall Brier Score. |
| With Question Difficulty | Scored rows that have Question Difficulty. |
| Brier Index | The Brier Index of those rows. Higher is better, and 100 is perfect. |

The Overall row adds up the counts of the other two rows. A value is `unavailable` when Grading cannot compute it, such as a Brier Score for a question type with no resolved rows, or a Brier Index before ForecastBench publishes the round's Question Difficulty. The Warnings section gives the reason.

ForecastBench's preliminary leaderboard shows only the Dataset Brier Index. To compare with a number from that leaderboard, use the Dataset Questions row.

When you grade the same Forecast Set again, Grading replaces its Grading Artifact. `grade` returns the same numbers in a `GradingResult`.

## Outcomes and exit codes

| Outcome | Meaning | CLI exit code |
| --- | --- | ---: |
| `DOWNLOADED` | The toolkit saved a new Question Set, or replaced the saved Resolution Set. | `0` |
| `ALREADY_PRESENT` | The saved Question Set already had the same content, so the toolkit did not rewrite it. Resolution Set downloads never return this status. | `0` |
| `PASS` | Submission Preflight found no errors and no warnings. | `0` |
| `PASS_WITH_WARNINGS` | Submission Preflight found warnings and no errors. Review the artifact before you submit. | `0` |
| `FAIL` | Submission Preflight found at least one error. The artifact lists the findings. | `1` |
| `GRADED` | Grading wrote the Grading Artifact. Warnings do not change this outcome. | `0` |
| Operational error or invalid CLI usage | The command could not run. The CLI writes the error to standard error. | `2` |

`FAIL` is a finished check, not a crash. Submission Preflight returns `FAIL` for a missing Forecast Set, malformed Forecast Set JSON, a missing Question Set, and every submission finding, as long as it can write the Validation Artifact. In Python, the functions return these outcomes and raise `ToolkitError` for operational errors.

## Recovery

- **Missing Question Set.** Read the Question Set filename in the `FAIL` artifact. Download that round with `uv run fbtk download question --date YYYY-MM-DD`, and then run Submission Preflight again.
- **Conflicting saved Question Set.** When a saved Question Set differs from the content on GitHub, the toolkit keeps the saved file and reports an error. There is no option to overwrite it. Compare the two files, decide which content is right, and then move or remove the wrong copy yourself.
- **Failed Resolution Set download.** The saved copy stays as it was. Fix the network access, wait for ForecastBench to publish the file, or fix the workspace permissions. Then run the command again. A successful download replaces the saved copy, and the toolkit keeps no backup.
- **Failed Grading refresh.** Grading uses the copy already in the Forecast Workspace and reports `KEPT_EXISTING`. Read the warning in the Grading Artifact, fix the network access, and grade again for current numbers. To grade with the saved copies on purpose, use `fbtk grade --no-refresh` or `grade(path, refresh=False)`.
- **Missing or unusable copy when you skip the refresh.** Grading stops with an error that names the file. Grade once without `--no-refresh`, or with `refresh=True` in Python, to download both files. Then grade with `--no-refresh` again.
- **Submission findings.** Read the Errors and Warnings sections of the Validation Artifact. Fix the Forecast Set in your forecasting workflow, and then run Submission Preflight again. The toolkit never fixes or rewrites the Forecast Set.
- **Operational error.** Check that the current directory is the Forecast Workspace you meant, and that the toolkit can read your files and write `.forecastbench/`. For a download or a grade, also check the network access and whether ForecastBench has published the file. Exit code `2` is not a submission finding.

## Scope of version one

The toolkit handles one Forecast Set or one round at a time, in the current directory. Version one does not include these features:

- A configurable Forecast Workspace.
- Checking or grading several Forecast Sets, a directory, or a glob in one run.
- Downloading a Question Set during Submission Preflight, or overwriting a saved Question Set.
- Fixing or reformatting a Forecast Set, or keeping a history of Validation Artifacts.
- Submission Preflight for older Question Sets that have combination questions, whose id is a list.
- Picking the latest Resolution Set, finding rounds, or downloading several Resolution Sets at once.
- Checking Resolution Set rows, or using the Resolution Set in Submission Preflight.
- Combining rounds into one grade, confidence intervals, or a rank among teams.
- Generating Forecasts, uploading submissions, managing credentials, or changing `.gitignore`.

The public Python interface is limited to these names:

- The functions `download_question_set`, `download_resolution_set`, `validate`, and `grade`.
- Their result and status types `QuestionSetDownload`, `ResolutionSetDownload`, `DownloadStatus`, `ValidationResult`, `ValidationStatus`, `GradingResult`, `QuestionTypeGrade`, `ScoredForecast`, `QuestionType`, and `RefreshStatus`.
- The exception `ToolkitError`.

The `fbtk` CLI calls the same functions, so the CLI and the Python API behave the same way.

## Development

The repository uses `uv` and a small Makefile:

| Command | Purpose |
| --- | --- |
| `make check` | Run Ruff linting, the Ruff format check, and `ty` type checking. |
| `make fix` | Apply safe Ruff fixes and formatting, and then run `make check`. |
| `make test` | Run `make check`, and then the full pytest suite. |
| `make build` | Run `make test`, and then build the source distribution and the wheel. |
| `make release-check RELEASE_VERSION=<version>` | Check that the package version matches, and then run `make build`. It does not publish. |

`make build` runs `make test`, which runs `make check`. A build therefore stops at the first failed lint, format, type, or test check.

Coding agents read [AGENTS.md](AGENTS.md). The maintainer's own agent setup, with pinned skills and personal instructions, is in [docs/maintenance.md](docs/maintenance.md). Contributors don't need it.

Maintainers publish each release with a Git tag, following the [release procedure](docs/releasing.md).

## License

The toolkit is licensed under the [MIT License](LICENSE).

The datasets that the toolkit downloads, such as Question Sets, Resolution Sets, and the Question Difficulty file, come from ForecastBench's [`forecastbench-datasets`](https://github.com/forecastingresearch/forecastbench-datasets) repository. They are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The toolkit does not include them. If you share a downloaded dataset, credit ForecastBench and keep the CC BY-SA 4.0 license.
