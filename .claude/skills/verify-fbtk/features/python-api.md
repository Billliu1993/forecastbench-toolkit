# Python API

A participant who adds the toolkit as a project dependency imports `forecastbench_toolkit` and calls `download_question_set`, `download_resolution_set`, `validate`, and `grade`. Each function returns the same outcome as the CLI and writes the same files. Operational errors raise `ToolkitError`.

## Sub-features

- `py-surface` exposes exactly the public names that the README lists, and the installed wheel has no dependencies.
- `py-download` returns `QuestionSetDownload` and `ResolutionSetDownload` with a `DownloadStatus` and a path. `download_question_set()` with no date downloads the current round.
- `py-validate` returns `ValidationResult` with a `ValidationStatus` and the artifact path.
- `py-grade` returns `GradingResult` with per-type `QuestionTypeGrade` values, the overall Brier Index, the refresh states, and one `ScoredForecast` per scored row in `scored_forecasts`. With `refresh=False`, both refresh states are `SKIPPED`.
- `py-error` raises `ToolkitError` where the CLI exits `2`, including `grade(path, refresh=False)` with no saved copy.

## How to get to it (user POV)

- `import forecastbench_toolkit` in a Python process whose working directory is the Forecast Workspace.

## Driving it with fbtk-verify

Preconditions:

- A run with `DOCTOR OK`, the graded round's Question Set downloaded, the `complete` variant generated, and the `missing-one` variant generated with `--probability 0.3`.

- **Public surface.** Run `$V run <RUN_ID> py-surface -- python -I -c 'import importlib.metadata as m, forecastbench_toolkit as t; print(t.__all__); print(m.distribution("forecastbench-toolkit").requires)'`. Exit `0`. The list matches the README's "public Python interface" names, `QuestionType` and `ScoredForecast` included, and the second line is `None`.
- **All four functions.** Run the block below. The `if True:` line lets the indented body run as written.

  ```bash
  $V run <RUN_ID> py-functions -- python -I -c 'if True:
      from datetime import date
      import forecastbench_toolkit as t
      d = t.download_question_set(date(2026, 6, 7)); print(d.status, d.path.name)
      r = t.download_resolution_set(date(2026, 6, 7)); print(r.status, r.path.name)
      v = t.validate("forecast-sets/missing-one/2026-06-07.example_org.1.json"); print(v.status, v.artifact_path.name)
      g = t.grade("forecast-sets/complete/2026-06-07.example_org.1.json")
      print(g.market.brier_score, g.dataset.brier_score, g.overall_brier_index is not None)
      print(g.resolution_set_refresh, g.question_difficulty_refresh)
  '
  ```

  Exit `0`. Stdout shows `ALREADY_PRESENT 2026-06-07-llm.json`, `DOWNLOADED 2026-06-07_resolution_set.json`, `PASS_WITH_WARNINGS 2026-06-07.example_org.1.validation.md`, `0.25 0.25 True`, and `UNCHANGED UPDATED`: the Resolution Set was downloaded a line earlier, and no Question Difficulty file was saved yet. The step folder holds the Validation and Grading Artifacts.
- **Scored Forecasts without a refresh.** After `py-functions`, run:

  ```bash
  $V run <RUN_ID> py-grade --offline -- python -I -c 'if True:
      from math import isclose
      from statistics import fmean
      import forecastbench_toolkit as t
      g = t.grade("forecast-sets/missing-one/2026-06-07.example_org.1.json", refresh=False)
      print(g.resolution_set_refresh, g.question_difficulty_refresh)
      for kind, grade in ((t.QuestionType.MARKET, g.market), (t.QuestionType.DATASET, g.dataset)):
          rows = [r for r in g.scored_forecasts if r.question_type is kind]
          mean = fmean(r.brier_score for r in rows)
          recomputed = all(isclose(r.brier_score, (r.forecast - r.resolved_to) ** 2) for r in rows)
          print(kind, len(rows) == grade.scored, isclose(mean, grade.brier_score), recomputed, f"{mean:.4f}", sum(r.imputed for r in rows))
  '
  ```

  Exit `0`. The first line is `SKIPPED SKIPPED`. Each question type's line prints its value (`Market Questions` or `Dataset Questions`), `True True True`, the row mean, and the count of imputed rows. In the step's Grading Artifact Scores table, the row mean equals that question type's Brier Score, and the count equals its Imputed column: `0` for Market Questions and `1` for Dataset Questions. Both means differ from `0.2500`. The artifact's refresh lines read `SKIPPED. Grading did not refresh this copy`.
- **Operational error.** Run:

  ```bash
  $V run <RUN_ID> py-error -- python -I -c 'if True:
      from datetime import date
      import forecastbench_toolkit as t
      try:
          t.download_resolution_set(date(2026, 12, 7))
      except t.ToolkitError as error:
          print("ToolkitError:", error)
  '
  ```

  Exit `0`. Stdout is `ToolkitError: GitHub returned HTTP 404 while downloading Resolution Set 2026-12-07_resolution_set.json`.
- **Latest round.** Run `$V run <RUN_ID> py-latest -- python -I -c 'import forecastbench_toolkit as t; q = t.download_question_set(); print(q.status, q.path.name)'`. Exit `0`. Stdout is `DOWNLOADED <current round>-llm.json`, the round doctor names.
- **No saved copy.** Run this block:

  ```bash
  $V run <RUN_ID> py-no-copy --offline -- sh -c 'mkdir -p empty-py && cd empty-py && python -I -c "if True:
      import forecastbench_toolkit as t
      try:
          t.grade(\"../forecast-sets/complete/2026-06-07.example_org.1.json\", refresh=False)
      except t.ToolkitError as error:
          print(\"ToolkitError:\", error)
  "'
  ```

  Exit `0`. Stdout starts with `ToolkitError: The Forecast Workspace has no copy of the Resolution Set at` and ends with `Grade once with a refresh to download it`. `workspace-after.txt` lists no file under `empty-py/`.
- **Proof.** The step folders hold the printed values and the artifacts that the calls wrote.

## Gotchas

- Run Python with `-I`, so the checkout's `src/` can never shadow the installed package. Doctor's `installed-package` line confirms which copy is imported.
- The functions use the process's working directory as the Forecast Workspace. `$V run` sets it. A `python` started elsewhere writes `.forecastbench/` there.
- Constant-0.5 Forecasts score `0.25` on every row, so a row mean of `0.25` cannot catch a wrong set of rows. `py-grade` grades the `missing-one` variant at `0.3`, which mixes Forecasts with an Imputed Forecast and gives per-row Brier Scores that depend on each outcome.
- `validate` returns `FAIL` for a missing Forecast Set rather than raising. Only operational errors raise `ToolkitError`.
