# How Grading scores a Forecast Set

Grading follows the rules of ForecastBench's tournament leaderboard, from the `forecastingresearch/forecastbench` source at commit 6409c5a. This page lists those rules. [GLOSSARY.md](../GLOSSARY.md) defines the terms, and [ADR 0004](adr/0004-grade-with-published-question-difficulty.md) explains why Grading uses ForecastBench's published Question Difficulty.

## Matching Forecasts to the Resolution Set

Grading scores every resolved row in the round's Resolution Set:

- Each Forecast gets a Brier Score of `(forecast - resolved_to)²`. Lower is better.
- A Market Question Forecast matches on source and id. Grading ignores its `resolution_date`.
- A Dataset Question Forecast matches on source, id, and the first ten characters of its resolution date. Each requested resolution date is a separate Forecast.
- Grading compares sources in lowercase.
- An unresolved Market Question is counted but not scored. Grading ignores its current market price.
- Grading leaves out combination questions, whose id is a list.

A Forecast is unusable when its probability is missing, is not a number, or is outside 0 to 1. A Dataset Question Forecast is also unusable when its resolution date is not one the round requested.

A round requests the resolution dates 7, 30, 90, 180, and 365 days after its forecast due date. Older rounds used longer horizons, so Grading also counts every resolution date of a Dataset Question row in the Resolution Set as requested.

## Imputed Forecasts

A row with no usable Forecast gets an Imputed Forecast of 0.5, as on the leaderboard.

ForecastBench leaves a Forecast Set off the leaderboard when more than 5% of its Forecasts are Imputed Forecasts. Grading counts that share among resolved Dataset Question rows and all Market Question rows. It counts the share for each question type and overall, and warns when any share is above 5%.

## Duplicate Forecasts

- **Dataset Questions.** ForecastBench rejects a Forecast Set that has two usable Forecasts for the same source, id, and requested resolution date. Grading stops with an error for one. Two Forecasts on a date the round did not request are unusable, so they do not stop Grading.
- **Market Questions.** When a Market Question has more than one usable Forecast, ForecastBench scores each one as a separate row, and so does Grading. Each row counts toward the scored and unresolved counts, the Brier Score, the Brier Index, and the share of Imputed Forecasts.

## Scored Forecasts

`GradingResult.scored_forecasts` holds each Scored Forecast that Grading used. Its rows follow these rules:

- The rows cover resolved outcomes only. An unresolved Market Question has no row.
- The rows follow Resolution Set order.
- When a Market Question has more than one usable Forecast, each Forecast is its own row, in Forecast Set order.
- A row with no usable Forecast has a `forecast` of 0.5 and `imputed` set to `True`.
- A row has a `question_difficulty` of `None` when the Question Difficulty file has no record for it.
- `source` is in lowercase.

`(source, id, resolution_date)` identifies a row. The exception is a Market Question with duplicate Forecasts, whose rows share that key.

The mean `brier_score` of the rows of one question type is that question type's Brier Score. The mean for one source is that source's Brier Score.

The number of rows with `imputed` set can be lower than `QuestionTypeGrade.imputed`. `QuestionTypeGrade.imputed` also counts unresolved Market Questions with no usable Forecast, and those have no row.

## Brier Index

The Brier Index adjusts each Brier Score for Question Difficulty, so that rounds of unequal difficulty compare fairly. ForecastBench publishes Question Difficulty in `question_fixed_effects.tournament_leaderboard.json`.

For each question type, Grading uses the scored rows that have Question Difficulty:

1. The adjusted score is the mean of each row's Brier Score minus its Question Difficulty.
2. The rescaled score is the adjusted score plus the mean Question Difficulty of every record of that question type in the file, across all rounds.
3. The Brier Index is `(1 - √rescaled score) × 100`.

On this scale, 100 is a perfect score, and always forecasting 0.5 on questions of average difficulty scores 50.

The overall Brier Index applies step 3 to the mean of the Market Question and Dataset Question rescaled scores, so the two question types have equal weight. It needs a rescaled score for both question types.

A resolved row without Question Difficulty counts toward the Brier Score but not toward the Brier Index.

A record in the file can have no Question Difficulty value. Grading leaves such a record out of the row match and out of the file-wide mean, as the leaderboard does.

## When the Brier Index is unavailable

The Grading Artifact shows the Brier Index as `unavailable`, with a warning that gives the reason, in these cases:

- ForecastBench has not published Question Difficulty for the round. A round joins the tournament leaderboard no earlier than 50 days after its forecast due date, and only after enough of its questions resolve. The warning gives that earliest date.
- No scored row of that question type has Question Difficulty.
- The rescaled score is below 0, so it has no square root.

## Comparing with the leaderboard website

ForecastBench's preliminary leaderboard lists a round before the round joins the tournament leaderboard. It shows only the Dataset Brier Index, so compare its number with the Dataset Questions row of the Grading Artifact.

ForecastBench estimates Question Difficulty again every night. A Forecast Set's Brier Index can change between gradings even when no new question has resolved.
