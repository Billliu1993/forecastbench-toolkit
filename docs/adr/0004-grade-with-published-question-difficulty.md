# Grade with ForecastBench's published Question Difficulty

Grading reports the Brier Index that the ForecastBench tournament leaderboard would report for a Forecast Set. The toolkit takes Question Difficulty from the file ForecastBench publishes nightly at `forecastbench-datasets/datasets/question_fixed_effects/question_fixed_effects.tournament_leaderboard.json`. It does not estimate Question Difficulty itself. ForecastBench fits a two-way fixed-effects model with pyfixest on the forecasts of all its own models. The toolkit does not have those forecasts, and it has no runtime dependency outside the Python standard library. The published file already holds the leaderboard's estimates.

Grading subtracts each forecast's Question Difficulty from its Brier Score. The leaderboard then rescales scores so that a forecaster who always forecasts 0.5 gets a Brier Index of 50. That rescaling adds the mean Question Difficulty of every question in the file, across all rounds. So Grading needs the whole file and refreshes it before each run.

## Consequences

- A round gets a Brier Index only after it joins the tournament leaderboard. ForecastBench adds a round 50 days after its forecast due date, if at least 225 dataset forecasts and 50 market questions have resolved. Before then, Grading reports raw Brier Scores and says why the Brier Index is missing. The preliminary leaderboard estimates Question Difficulty for newer rounds but does not publish it.
- ForecastBench re-estimates Question Difficulty every night, so a Forecast Set's Brier Index can change between gradings even when none of its questions changed. Each Grading Artifact records how current its Question Difficulty was.
- The ForecastBench website hides anonymous teams, so a user cannot check the toolkit's result for an anonymous team against the leaderboard. The tests use hand-worked examples. They also check that a Forecast Set that always forecasts 0.5 gets a Brier Index of exactly 50.
- Grading does not report confidence intervals. The leaderboard computes them by resampling questions across every model, and the toolkit cannot reproduce that.
