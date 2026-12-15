# Submission Preflight

A participant runs Submission Preflight on one Forecast Set before they submit it. It runs offline, prints the status and the Validation Artifact path, writes only `.forecastbench/validation/<stem>.validation.md`, and never changes the Forecast Set or the Question Set.

## Sub-features

- `sp-pass` reports `PASS` for a complete, well-formed Forecast Set (exit `0`).
- `sp-warnings` reports `PASS_WITH_WARNINGS` for a missing Forecast above 95% Coverage, or an unknown field (exit `0`).
- `sp-fail-coverage` reports `FAIL` when Coverage is below 95% (exit `1`).
- `sp-fail-identity` reports `FAIL` for a Forecast whose question is not in the Question Set.
- `sp-fail-probability` reports `FAIL` for a probability outside 0 to 1.
- `sp-fail-filename` reports `FAIL` for a bad filename, such as submission number `4`.
- `sp-fail-malformed` reports `FAIL` for malformed JSON.
- `sp-fail-missing-input` reports `FAIL` for a missing Forecast Set or a Question Set that is not downloaded.
- `sp-artifact` records the inputs with their hashes, each check, Coverage, and every error and warning, and leaves out Forecast values.
- `sp-read-only` leaves every input file's hash unchanged and needs no network.

## How to get to it (user POV)

- `fbtk validate <forecast-set-path>`
- Python: `validate(path)` (see [Python API](./python-api.md)).

## Driving it with fbtk-verify

Preconditions:

- A run with `DOCTOR OK`.
- `$V run <RUN_ID> qs-dated -- fbtk download question --date 2026-06-07` has saved the graded round's Question Set.
- `QS=.forecastbench/datasets/question_sets/2026-06-07-llm.json`, and for each variant below, `$V forecast-set <RUN_ID> $QS <variant>` has written `forecast-sets/<variant>/2026-06-07.example_org.1.json`.

- **Pass.** Run `$V run <RUN_ID> sp-pass --offline -- fbtk validate forecast-sets/complete/2026-06-07.example_org.1.json`. Exit `0`. Stdout is `PASS <workspace>/.forecastbench/validation/2026-06-07.example_org.1.validation.md`. The artifact shows all four checks as `PASS`, Coverage `250/250 (100.00%)` and `1997/1997 (100.00%)`, and `None.` under Errors and under Warnings.
- **Warnings.** Run `$V run <RUN_ID> sp-missing-one --offline -- fbtk validate forecast-sets/missing-one/2026-06-07.example_org.1.json`. Exit `0`. Stdout starts with `PASS_WITH_WARNINGS`. The artifact shows Dataset Questions `1996/1997 (99.95%)` and one `Missing Dataset Question Forecast` warning. Repeat with the `unknown-field` variant as step `sp-unknown-field`. The warning is `Unknown top-level field 'notes'`.
- **Coverage below 95%.** Run `$V run <RUN_ID> sp-half --offline -- fbtk validate forecast-sets/half/2026-06-07.example_org.1.json`. Exit `1`. Stdout starts with `FAIL`. The Errors list `Market Question Coverage is 50.00% (125/250), below required 95%` and `Dataset Question Coverage is 50.03% (999/1997), below required 95%`.
- **Unknown question.** Run the `unknown-question` variant as step `sp-unknown-question`. Exit `1`. The error names `unknown identity source 'manifold' and id 'fbtk-verify-unknown'`.
- **Bad probability.** Run the `bad-probability` variant as step `sp-bad-probability`. Exit `1`. The error is `Forecast row 1 field 'forecast' must be a finite JSON number in [0,1]`. Row 1 is a Market Question, and a row with an invalid probability does not count toward Coverage, so Market Questions read `249/250 (99.60%)` with one `Missing Market Question Forecast` warning.
- **Malformed JSON.** Run the `malformed` variant as step `sp-malformed`. Exit `1`. The error is `The Forecast Set contains malformed JSON`, and the Coverage lines are `SKIPPED`.
- **Bad filename.** Run `$V forecast-set <RUN_ID> $QS complete --name 2026-06-07.example_org.4.json`, then `$V run <RUN_ID> sp-filename --offline -- fbtk validate forecast-sets/complete/2026-06-07.example_org.4.json`. Exit `1`. The artifact is `2026-06-07.example_org.4.validation.md`, and its error is `Filename submission number '4' must be 1, 2, or 3`.
- **Missing Forecast Set.** Run `$V run <RUN_ID> sp-missing-file --offline -- fbtk validate absent/2026-06-07.example_org.1.json`. Exit `1`, not `2`. The error starts with `The Forecast Set does not exist at`.
- **Question Set not downloaded.** Run this last: it removes the Question Set. Run `$V run <RUN_ID> sp-rm-qs -- sh -c 'rm .forecastbench/datasets/question_sets/2026-06-07-llm.json'`, then `$V run <RUN_ID> sp-no-qs --offline -- fbtk validate forecast-sets/complete/2026-06-07.example_org.1.json`. Exit `1`. The error is `The exact Question Set '2026-06-07-llm.json' is not cached; download it before rerunning Submission Preflight`, and the artifact's Question Set SHA-256 is `unavailable`.
- **Read-only.** For each `fbtk validate` step, compare the Forecast Set and Question Set lines of its `workspace-after.txt` with the `fbtk validate` step before it. The hashes match. Only the Validation Artifact changed. The `forecast-set` and `sp-rm-qs` steps change files by design.
- **Proof.** The step folders hold the stdout line, the exit code, and the artifact for each status.

## Gotchas

- Every variant uses the same canonical filename, so each run overwrites the one Validation Artifact in the workspace. The step folder's `validation/` copy is the proof for that step. Read that copy, not the workspace file.
- `--offline` on these steps proves that Submission Preflight never touches the network. Without it, a pass proves less.
- `FAIL` is exit `1`. Exit `2` means an operational error, such as an unreadable workspace, and is a different outcome.
- Coverage counts depend on the round. The numbers above are for `2026-06-07`: 250 Market Questions and 1997 Dataset Question Forecasts. Recompute them for any other round.
