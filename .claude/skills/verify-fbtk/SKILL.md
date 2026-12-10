---
name: verify-fbtk
description: Verify ForecastBench Toolkit end to end by driving the real `fbtk` CLI and Python API, installed from a wheel of this checkout, against live ForecastBench data in a scratch Forecast Workspace, and keep the evidence. Use to prove a change works beyond the unit tests, before a release, or when asked to check a download, Submission Preflight, or Grading.
---

# Verify fbtk

The unit tests stub the network. This skill proves behaviour the way a participant meets it: a wheel built from this checkout, installed in its own venv, run from a separate Forecast Workspace, downloading real Question Sets, Resolution Sets, and the Question Difficulty file from `forecastingresearch/forecastbench-datasets` on GitHub.

Everything goes through one helper, run from the repo root:

```bash
V=.claude/skills/verify-fbtk/scripts/fbtk-verify
```

Run `$V` with no arguments for its usage text.

## Launch

```bash
$V launch <label>        # label: letters, digits, - and _, such as grading-fix
```

Launch builds the wheel with `uv build`, installs it with no dependencies into a fresh venv, and creates an empty Forecast Workspace. The run is ready when the last line reads `READY <RUN_ID>`. Pass that `RUN_ID` to every later command. Launch takes about ten seconds and needs no network beyond `uv`'s own cache.

Each run has its own venv, workspace, and evidence folder under a unique `RUN_ID`, so parallel runs never share state. Runs live under `${TMPDIR}/fbtk-verify/<RUN_ID>/`, or under `$FBTK_VERIFY_ROOT` when it is set.

The wheel is a snapshot. After you edit `src/` or `pyproject.toml`, launch a new run; doctor reports a stale build as `FAIL build-fresh`.

## Doctor

```bash
$V doctor <RUN_ID>
```

Read-only. Doctor checks that `fbtk` and the package come from the run's venv, that the wheel matches the current source, that the workspace sits outside the checkout, that the checkout has no `.forecastbench/`, and that GitHub serves the latest Question Set pointer. It ends with `DOCTOR OK`, or `DOCTOR FAIL (<n>)` and exit 1. Run it first, and again whenever a step surprises you. A `FAIL network` line means every download and Grading journey will report operational errors: stop and report it rather than reading those errors as toolkit bugs.

## Drive

```bash
$V run <RUN_ID> <step> [--offline] -- <command...>
```

`run` executes the command in the Forecast Workspace with the run's venv first on `PATH`, so `fbtk` and `python` are the installed build. It prints stdout, stderr, and the exit code, and returns the command's exit code. `<step>` names the evidence folder, such as `validate-complete`.

`--offline` points `https_proxy` and `http_proxy` at a closed local port. The toolkit's real download code then fails as it does with no network. Use it for the `KEPT_EXISTING` and download-failure journeys. Never stub `urlopen` or patch the package: the unit tests already do that.

```bash
$V forecast-set <RUN_ID> <question-set-path> <variant> [--name FILE] [--probability P]
```

`forecast-set` writes a synthetic Forecast Set for a downloaded Question Set to `forecast-sets/<variant>/<forecast_due_date>.example_org.1.json` in the workspace, prints its path, and copies it into the evidence. Every Forecast has one constant probability, 0.5 by default. The variants and the Submission Preflight status each one should produce are in the docstring of `scripts/make_forecast_set.py`. Drive only these synthetic Forecast Sets. A participant's real Forecast Set, its filename, and its scores stay out of this workflow and out of anything you post.

The feature map in [`features/README.md`](features/README.md) holds the journeys. Read it before you drive, then follow the feature file for the behaviour you are proving. When a change touches a feature, drive every entry point that feature's file lists, not only the one you changed.

## Evidence

Evidence for a run lives in `.scratch/verify-fbtk/<RUN_ID>/` in the checkout. `.scratch/` is gitignored, and cleanup never touches it.

- `00-build.txt`: git HEAD, the count of uncommitted changes in `src/` and `pyproject.toml`, toolkit version, wheel name and SHA-256, and Python version. `00-build.log` holds the build output.
- `NN-<step>/`, one per `run` call: `command.txt` (working directory, offline flag, exact command), `stdout.txt`, `stderr.txt`, `exit-code.txt`, `workspace-after.txt` (SHA-256, size, and path of every file in the workspace after the step), and copies of any Validation or Grading Artifact that the step wrote.
- `forecast-sets/<variant>/`: the synthetic Forecast Sets.
- `99-workspace-final.txt`: the workspace listing at cleanup.

A proof holds when:

- It drives the installed `fbtk` or `import forecastbench_toolkit` from the run's venv. Calling private functions, or running from the checkout with `uv run`, proves nothing about the shipped wheel.
- It records the action and the resulting state: the exit code and stdout line, and the artifact or file it produced.
- It checks side effects in `workspace-after.txt`. A download writes exactly the file it reports. A failed download, a conflict, and Submission Preflight leave every input file's hash unchanged. Nothing appears in the checkout.
- Its assertions use numbers a reader can recompute, such as Coverage counts and the 0.25 Brier Score of constant-0.5 Forecasts, rather than "looks right".

Report each journey as verified, failed (with the step folder), or not reached (with the unmet precondition). A journey proven through one entry point does not count as proven through another.

## Cleanup

```bash
$V cleanup <RUN_ID>
```

Cleanup removes only `<runs root>/<RUN_ID>`: the wheel, venv, and workspace that launch created. It refuses any other path, writes `99-workspace-final.txt`, and prints the evidence folder that it kept. Run it after every run, including failed ones. A run starts no background process, so cleanup has nothing to stop.

## Helpers

- `scripts/fbtk-verify`: launch, doctor, run, forecast-set, and cleanup, as shown above.
- `scripts/make_forecast_set.py`: the Forecast Set generator behind `forecast-set`. It runs on the run's venv Python. Call it through `forecast-set` so its output lands in the evidence.
