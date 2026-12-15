# Grading

A participant grades a submitted Forecast Set once its round's questions resolve. By default, Grading refreshes the Resolution Set and the Question Difficulty file from GitHub. With `--no-refresh`, it makes no download and grades from the copies saved in the Forecast Workspace. Grading writes `.forecastbench/grading/<stem>.grading.md`, and prints `GRADED` and the artifact path. When a refresh fails, it uses the saved copy and says so.

## Sub-features

- `gr-graded` prints `GRADED` and writes the Grading Artifact with the Forecast Set, Data, Scores, Brier Score by source, and Warnings sections.
- `gr-brier-oracle` scores constant-0.5 Forecasts at exactly `0.2500` for every question type and source.
- `gr-brier-index` reports a Brier Index per question type and overall when Question Difficulty is published.
- `gr-refresh-updated` reports `UPDATED` for a file with no saved copy, or a changed one.
- `gr-refresh-unchanged` reports `UNCHANGED` when the download matches the saved copy.
- `gr-refresh-kept` reports `KEPT_EXISTING` with a warning when a refresh fails and a saved copy exists.
- `gr-imputed` counts Imputed Forecasts and warns when their share is above 5%.
- `gr-offline-no-copy` stops with exit `2` when a refresh fails and no copy is saved.
- `gr-no-refresh` reports `SKIPPED` for both files with no refresh warning, and grades from the saved copies.
- `gr-no-refresh-no-copy` stops with exit `2`, names the missing file, and makes no download when `--no-refresh` finds no saved copy.
- `gr-no-refresh-unusable` stops with exit `2`, names the saved copy, and says why it is not usable, when `--no-refresh` finds a copy that fails its check.
- `gr-bad-forecast-set` stops with exit `2` for a Forecast Set that is not readable JSON.
- `gr-no-question-set` grades without the Question Set and without a passing Submission Preflight.

## How to get to it (user POV)

- `fbtk grade <forecast-set-path>`
- `fbtk grade --no-refresh <forecast-set-path>`
- Python: `grade(path)` and `grade(path, refresh=False)` (see [Python API](./python-api.md)).

## Driving it with fbtk-verify

Preconditions:

- A run with `DOCTOR OK`.
- The graded round's Question Set is downloaded, and `$V forecast-set` has written the `complete`, `half`, and `malformed` variants. Grading itself does not need the Question Set: the generator does.
- No Resolution Set or Question Difficulty file is saved yet, so the first Grading shows `UPDATED` for both.

- **First Grading.** Run `$V run <RUN_ID> gr-first -- fbtk grade forecast-sets/complete/2026-06-07.example_org.1.json`. Exit `0`. Stdout is `GRADED <workspace>/.forecastbench/grading/2026-06-07.example_org.1.grading.md`. The artifact shows `Resolution Set Refresh: UPDATED` and `Question Difficulty Refresh: UPDATED`. `workspace-after.txt` lists the new Resolution Set and `question_fixed_effects.tournament_leaderboard.json`.
- **Brier oracle.** In the `gr-first` artifact, the Brier Score column reads `0.2500` for Market Questions and Dataset Questions and for every source, `Imputed` is `0`, and the Overall row's Brier Score is `n/a`. The Overall Scored count equals Market plus Dataset Scored. Brier Index cells are numbers, not `unavailable`.
- **Second Grading.** Run the same command as step `gr-again`. Exit `0`. Both refresh lines read `UNCHANGED`, and the Scores table matches `gr-first`.
- **Offline with saved copies.** Run `$V run <RUN_ID> gr-offline --offline -- fbtk grade forecast-sets/complete/2026-06-07.example_org.1.json`. Exit `0`. Both refresh lines read `KEPT_EXISTING. The refresh failed, so this copy may be out of date`. Warnings list `Could not refresh the Resolution Set` and `Could not refresh the Question Difficulty file`. The Scores table matches `gr-again`.
- **Skip the refresh.** Run `$V run <RUN_ID> gr-no-refresh --offline -- fbtk grade --no-refresh forecast-sets/complete/2026-06-07.example_org.1.json`. Exit `0`, `GRADED`. Both refresh lines read `SKIPPED. Grading did not refresh this copy`. Warnings hold no `Could not refresh` line. The Scores table matches `gr-again`. The Resolution Set and Question Difficulty lines in `workspace-after.txt` match `gr-offline`.
- **Imputed Forecasts.** Run `$V run <RUN_ID> gr-half -- fbtk grade forecast-sets/half/2026-06-07.example_org.1.json`. Exit `0`. `Imputed` is above `0` for both question types, and Warnings include `Imputed Forecasts are above ForecastBench's 5% limit` with the shares.
- **Offline with no saved copy.** Grade from an empty Forecast Workspace. Run `$V run <RUN_ID> gr-offline-empty --offline -- sh -c 'mkdir -p empty-workspace && cd empty-workspace && fbtk grade ../forecast-sets/complete/2026-06-07.example_org.1.json'`. Exit `2`. Stderr starts with `ERROR Could not refresh the Resolution Set, and the Forecast Workspace has no copy of it`. `empty-workspace/` holds no `.forecastbench/grading/`.
- **Skip the refresh with no saved copy.** Run `$V run <RUN_ID> gr-no-refresh-empty --offline -- sh -c 'mkdir -p empty-no-refresh && cd empty-no-refresh && fbtk grade --no-refresh ../forecast-sets/complete/2026-06-07.example_org.1.json'`. Exit `2`. Stderr is one line, `ERROR The Forecast Workspace has no copy of the Resolution Set at <workspace>/empty-no-refresh/.forecastbench/datasets/resolution_sets/2026-06-07_resolution_set.json. Grade once with a refresh to download it`. `workspace-after.txt` lists no file under `empty-no-refresh/`, so Grading wrote no Grading Artifact and saved no download.
- **Skip the refresh with an unusable copy.** Run `$V run <RUN_ID> gr-no-refresh-unusable --offline -- sh -c 'mkdir -p unusable/.forecastbench/datasets/resolution_sets && echo "[]" > unusable/.forecastbench/datasets/resolution_sets/2026-06-07_resolution_set.json && cd unusable && fbtk grade --no-refresh ../forecast-sets/complete/2026-06-07.example_org.1.json'`. Exit `2`. Stderr is one line that starts with `ERROR The copy of the Resolution Set at <workspace>/unusable/.forecastbench/datasets/resolution_sets/2026-06-07_resolution_set.json is not usable:`. `workspace-after.txt` lists no `unusable/.forecastbench/grading/`.
- **Unreadable Forecast Set.** Run `$V run <RUN_ID> gr-bad-forecast-set -- fbtk grade forecast-sets/malformed/2026-06-07.example_org.1.json`. Exit `2`. Stderr is `ERROR The Forecast Set is not readable JSON`.
- **Without the Question Set.** Run this last: it removes the Question Set. Run `$V run <RUN_ID> gr-no-question-set -- sh -c 'rm .forecastbench/datasets/question_sets/2026-06-07-llm.json && fbtk grade forecast-sets/complete/2026-06-07.example_org.1.json'`. Exit `0`, `GRADED`.
- **Proof.** The `gr-*` step folders hold each artifact and the workspace listings that show the downloaded data.

## Gotchas

- An earlier `download resolution` in the same run makes the first Grading report `Resolution Set Refresh: UNCHANGED`, not `UPDATED`. Run Grading on its own run, or expect `UNCHANGED`.
- ForecastBench re-estimates Question Difficulty nightly and updates Resolution Sets as questions resolve. The Brier Index can move between runs, and a refresh between `gr-first` and `gr-again` can read `UPDATED`. The `0.2500` Brier Scores do not move.
- Imputed Forecasts are also 0.5, so the `half` variant still scores `0.2500`. To see imputation change the Brier Score, generate with `--probability 0.3`.
- Drive every `--no-refresh` step with `--offline`. Under `--offline`, a download attempt fails visibly: a refresh line reads `KEPT_EXISTING` and Warnings say `Could not refresh`, or Grading stops with `Could not refresh`, as in `gr-offline-empty`. A `SKIPPED` line, or a `has no copy` error with no `Could not refresh`, proves that Grading made no download.
- The Question Difficulty file is about 8 MB, so the first Grading takes a few seconds.
- Grading writes the artifact in the Forecast Workspace it runs from. The `sh -c 'cd ...'` step makes `empty-workspace/` the Forecast Workspace.
