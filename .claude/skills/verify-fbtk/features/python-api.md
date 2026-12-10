# Python API

A participant who adds the toolkit as a project dependency imports `forecastbench_toolkit` and calls `download_question_set`, `download_resolution_set`, `validate`, and `grade`. Each function returns the same outcome as the CLI and writes the same files. Operational errors raise `ToolkitError`.

## Sub-features

- `py-surface` exposes exactly the public names that the README lists, and the installed wheel has no dependencies.
- `py-download` returns `QuestionSetDownload` and `ResolutionSetDownload` with a `DownloadStatus` and a path.
- `py-validate` returns `ValidationResult` with a `ValidationStatus` and the artifact path.
- `py-grade` returns `GradingResult` with per-type `QuestionTypeGrade` values, the overall Brier Index, and the refresh states.
- `py-error` raises `ToolkitError` where the CLI exits `2`.

## How to get to it (user POV)

- `import forecastbench_toolkit` in a Python process whose working directory is the Forecast Workspace.

## Driving it with fbtk-verify

Preconditions:

- A run with `DOCTOR OK`, the graded round's Question Set downloaded, and the `missing-one` and `complete` variants generated.

- **Public surface.** Run `$V run <RUN_ID> py-surface -- python -I -c 'import importlib.metadata as m, forecastbench_toolkit as t; print(t.__all__); print(m.distribution("forecastbench-toolkit").requires)'`. Exit `0`. The list matches the README's "public Python interface" names, and the second line is `None`.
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

  Exit `0`. Stdout shows `ALREADY_PRESENT 2026-06-07-llm.json`, `DOWNLOADED 2026-06-07_resolution_set.json`, `PASS_WITH_WARNINGS 2026-06-07.example_org.1.validation.md`, `0.25 0.25 True`, and two refresh states. The step folder holds the Validation and Grading Artifacts.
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
- **Proof.** The step folders hold the printed values and the artifacts that the calls wrote.

## Gotchas

- Run Python with `-I`, so the checkout's `src/` can never shadow the installed package. Doctor's `installed-package` line confirms which copy is imported.
- The functions use the process's working directory as the Forecast Workspace. `$V run` sets it. A `python` started elsewhere writes `.forecastbench/` there.
- `validate` returns `FAIL` for a missing Forecast Set rather than raising. Only operational errors raise `ToolkitError`.
