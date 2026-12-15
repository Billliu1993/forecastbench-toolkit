# fbtk verification map

This folder is the maintained source for verifying what a ForecastBench participant can do with `fbtk` and the Python API. Read this index, then use the matching feature file as the recipe. `GLOSSARY.md` at the repo root defines the domain terms used here.

## Baseline preconditions

- `V=.claude/skills/verify-fbtk/scripts/fbtk-verify`, run from the repo root.
- A run from `$V launch <label>`, with `$V doctor <RUN_ID>` reporting `DOCTOR OK`.
- The **current round** is the one named by `latest-llm.json`. Doctor prints it, such as `2026-12-06-llm.json`. Its Resolution Set is usually not published yet.
- The **graded round** is `2026-06-07`. Its Question Set, Resolution Set, and Question Difficulty are all published, so Grading can compute a Brier Index. If that round's Grading Artifact shows the Brier Index as `unavailable`, pick a round at least 60 days old that the Question Difficulty file covers, and record the substitution.
- Steps within a feature run in order on one run: later steps rely on files that earlier steps downloaded.

## Driving conventions

- Run every `fbtk` and `python` command through `$V run <RUN_ID> <step> -- ...`. Its working directory is the Forecast Workspace.
- Paths in commands are relative to the workspace. Generated Forecast Sets sit at `forecast-sets/<variant>/<date>.example_org.1.json`.
- `fbtk` prints physical paths, such as `/private/var/...` on macOS. Compare paths with `pwd -P`, or compare the filename.
- Use `--offline` for every network-failure journey.
- To prove that a file did not change, compare its line in `workspace-after.txt` across two step folders.

## Proof and skip reporting

- CLI proof: `command.txt`, `stdout.txt`, `stderr.txt`, and `exit-code.txt` from the step folder, plus the artifact or `workspace-after.txt` line that shows the end state.
- Python API proof: the printed return values, and the same files on disk that the CLI journey checks.
- Record the feature ID and the step folder with each claim.
- A journey that cannot run, such as one blocked by a `FAIL network` doctor line, is reported with its unmet precondition. It never counts as verified through another path.

## Feature entry contract

Each feature file starts with an H1 and one paragraph on the user-visible behaviour, then exactly four H2 sections, in this order:

1. `Sub-features`: short IDs, one line each.
2. `How to get to it (user POV)`: every entry point a participant uses.
3. `Driving it with fbtk-verify`: starts with `Preconditions:`, then labelled bullets that pair a user action with an exact command and the observable result.
4. `Gotchas`: traps that waste or invalidate a run.

Keep implementation details out of the map: name only commands, files, outcomes, and the proof.

## Features

- [Download a Question Set](./download-question-set.md): latest and dated downloads, `ALREADY_PRESENT`, conflicts, bad dates, missing rounds, and network failure.
- [Download a Resolution Set](./download-resolution-set.md): the required date, replacement on every download, missing rounds, and a failed download that keeps the saved copy.
- [Submission Preflight](./submission-preflight.md): `PASS`, `PASS_WITH_WARNINGS`, and each `FAIL` kind, the Validation Artifact, and input files left unchanged.
- [Grading](./grading.md): the Grading Artifact, refresh states including `KEPT_EXISTING` and `SKIPPED`, Imputed Forecasts, `--no-refresh` with a missing or unusable saved copy, an unreadable Forecast Set, and offline Grading with no saved data.
- [Python API](./python-api.md): the same four functions through `import forecastbench_toolkit`, the latest round from `download_question_set()`, Scored Forecasts and `refresh=False` from `grade`, and `ToolkitError` for operational errors.
