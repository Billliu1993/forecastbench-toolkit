# Let Grading skip the refresh

By default, Grading downloads the Resolution Set and the Question Difficulty file again before each run. A caller can skip that refresh with `grade(path, refresh=False)` or `fbtk grade --no-refresh`, and Grading then uses the copies already in the Forecast Workspace. ForecastBench re-estimates Question Difficulty every night, and the Resolution Set changes as questions resolve. So two Forecast Sets graded on different days can be scored against different data. Grading the same round many times also downloads both files on every run.

A skipped refresh can be out of date. The default stays a refresh, so Grading uses older data only when the caller asks for it. The Grading Artifact reports `SKIPPED` for each file and shows the Latest Resolution Date and the Latest Question Difficulty Round, so a reader can see how current the data was. A skip adds no warning. Grading checks each saved copy as it checks a download, and stops with an error when a copy is missing or unusable.

## Considered Options

- Report a skipped refresh as `KEPT_EXISTING`. That state means a refresh failed, and it adds a warning. A skip on purpose would then look like a network failure in the Grading Artifact. A separate `SKIPPED` state keeps `KEPT_EXISTING` as the signal of a failed refresh.
