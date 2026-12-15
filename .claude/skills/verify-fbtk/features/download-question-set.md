# Download a Question Set

A participant downloads a round's Question Set into `.forecastbench/datasets/question_sets/` under its dated filename. Downloading the same content again changes nothing. A saved copy with different content is never overwritten.

## Sub-features

- `qs-latest` downloads the round that `latest-llm.json` names and saves it under its dated name.
- `qs-dated` downloads the round given by `--date`.
- `qs-already-present` reports `ALREADY_PRESENT` for identical content and does not rewrite the file.
- `qs-conflict` refuses to replace a saved copy whose content differs, and leaves it unchanged.
- `qs-bad-date` rejects a date that is not `YYYY-MM-DD`.
- `qs-missing-round` reports the HTTP 404 for a round that does not exist, and saves nothing.
- `qs-offline` reports a download failure, and saves nothing.
- `qs-offline-latest` reports that the `latest-llm.json` pointer could not be downloaded, and saves nothing.

## How to get to it (user POV)

- `fbtk download question`
- `fbtk download question --date YYYY-MM-DD`
- Python: `download_question_set()` and `download_question_set(date(...))` (see [Python API](./python-api.md)).

## Driving it with fbtk-verify

Preconditions:

- A fresh run with `DOCTOR OK`. Its workspace has no `.forecastbench/`.
- Doctor's `network` line names the current round, such as `2026-12-06-llm.json`.

- **Latest round.** Run `$V run <RUN_ID> qs-latest -- fbtk download question`. Exit `0`. Stdout is `DOWNLOADED <workspace>/.forecastbench/datasets/question_sets/<current round>-llm.json`. `workspace-after.txt` lists that one file and no `latest-llm.json`.
- **Same round by date.** Run `$V run <RUN_ID> qs-already-present -- fbtk download question --date <current round date>`. Exit `0`. Stdout starts with `ALREADY_PRESENT`. The file's hash in `workspace-after.txt` matches the previous step's.
- **Graded round.** Run `$V run <RUN_ID> qs-dated -- fbtk download question --date 2026-06-07`. Exit `0`. Stdout is `DOWNLOADED .../question_sets/2026-06-07-llm.json`.
- **Bad date.** Run `$V run <RUN_ID> qs-bad-date -- fbtk download question --date 2026-6-7`. Exit `2`. Stderr ends with `argument --date: date must use YYYY-MM-DD syntax`. `workspace-after.txt` is unchanged.
- **Missing round.** Pick a date with no round, such as the day after the current round. Run `$V run <RUN_ID> qs-missing-round -- fbtk download question --date <that date>`. Exit `2`. Stderr is `ERROR GitHub returned HTTP 404 while downloading Question Set <date>-llm.json`. No new file.
- **Offline.** Run `$V run <RUN_ID> qs-offline --offline -- fbtk download question --date 2026-05-24`. Exit `2`. Stderr is `ERROR Could not download Question Set 2026-05-24-llm.json from GitHub`. No new file.
- **Offline, latest round.** Run `$V run <RUN_ID> qs-offline-latest --offline -- fbtk download question`. Exit `2`. Stderr is `ERROR Could not download the latest Question Set pointer from GitHub`. No new file.
- **Conflict.** Change the saved copy, then download again. Run `$V run <RUN_ID> qs-tamper -- sh -c 'printf " " >> .forecastbench/datasets/question_sets/2026-06-07-llm.json'`, then `$V run <RUN_ID> qs-conflict -- fbtk download question --date 2026-06-07`. Exit `2`. Stderr starts with `ERROR A Question Set already exists with different content at`. The file's hash in `qs-conflict/workspace-after.txt` equals its hash in `qs-tamper/workspace-after.txt`.
- **Proof.** Keep the step folders above. Together they show each outcome, its exit code, and the workspace state after it.

## Gotchas

- The conflict journey leaves a changed Question Set behind. Run it last, or run it on its own run, because Submission Preflight against that copy still works but hashes differently.
- `latest-llm.json` moves every two weeks. Read the current round from doctor or from the `qs-latest` stdout. Never hard-code it.
- Use a round that is not saved yet for the offline and missing-round journeys, so "no new file" in `workspace-after.txt` is something you can check.
- Each run is a new workspace, so `ALREADY_PRESENT` needs the first download in the same run.
