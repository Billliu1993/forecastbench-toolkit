# Download a Resolution Set

A participant downloads a round's Resolution Set into `.forecastbench/datasets/resolution_sets/`. The round's date is required. Each successful download replaces the saved copy and reports `DOWNLOADED`. A failed download leaves the saved copy as it was.

## Sub-features

- `rs-download` downloads `<date>_resolution_set.json` and reports `DOWNLOADED`.
- `rs-redownload` replaces the saved copy and reports `DOWNLOADED` again, never `ALREADY_PRESENT`.
- `rs-standalone` downloads no Question Set.
- `rs-date-required` rejects the command without `--date`.
- `rs-bad-date` rejects a date that is not `YYYY-MM-DD`.
- `rs-missing-round` reports the HTTP 404 for an unpublished round, and saves nothing.
- `rs-offline-keeps-copy` reports a download failure and leaves the saved copy unchanged.

## How to get to it (user POV)

- `fbtk download resolution --date YYYY-MM-DD`
- Python: `download_resolution_set(date(...))` (see [Python API](./python-api.md)).

## Driving it with fbtk-verify

Preconditions:

- A run with `DOCTOR OK`, with no Resolution Set saved for `2026-06-07` yet.

- **Download.** Run `$V run <RUN_ID> rs-download -- fbtk download resolution --date 2026-06-07`. Exit `0`. Stdout is `DOWNLOADED <workspace>/.forecastbench/datasets/resolution_sets/2026-06-07_resolution_set.json`. When the run has no Question Set for `2026-06-07`, `workspace-after.txt` still lists none.
- **Download again.** Run `$V run <RUN_ID> rs-redownload -- fbtk download resolution --date 2026-06-07`. Exit `0`. Stdout starts with `DOWNLOADED`, not `ALREADY_PRESENT`.
- **Date required.** Run `$V run <RUN_ID> rs-date-required -- fbtk download resolution`. Exit `2`. Stderr ends with `the following arguments are required: --date`.
- **Bad date.** Run `$V run <RUN_ID> rs-bad-date -- fbtk download resolution --date 2026-6-7`. Exit `2`. Stderr ends with `argument --date: date must use YYYY-MM-DD syntax`. `workspace-after.txt` is unchanged.
- **Missing round.** Run `$V run <RUN_ID> rs-missing-round -- fbtk download resolution --date <current round date>`. Exit `2`. Stderr is `ERROR GitHub returned HTTP 404 while downloading Resolution Set <date>_resolution_set.json`. No new file.
- **Offline keeps the copy.** Run `$V run <RUN_ID> rs-offline --offline -- fbtk download resolution --date 2026-06-07`. Exit `2`. Stderr is `ERROR Could not download Resolution Set 2026-06-07_resolution_set.json from GitHub`. The file's hash in `rs-offline/workspace-after.txt` equals its hash in `rs-redownload/workspace-after.txt`.
- **Proof.** Keep the step folders. The `rs-redownload` and `rs-offline` listings together prove both replacement and preservation.

## Gotchas

- ForecastBench updates a Resolution Set as questions resolve, so two downloads minutes apart can differ. The proof of `rs-redownload` is its `DOWNLOADED` stdout, not a changed hash.
- The current round usually has no Resolution Set yet, which is what makes it the missing-round case. If ForecastBench has published it, use a date with no round instead and note the change.
- The `rs-download` listing is the proof of `rs-standalone`. Run `rs-download` in a run that has not downloaded the graded round's Question Set, so a Question Set appearing there would show.
