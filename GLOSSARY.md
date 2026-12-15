# ForecastBench Participation

This context covers preparing artifacts for ForecastBench rounds, determining whether a forecast set is ready for submission, and grading a submitted forecast set as its questions resolve.

## Language

**Question Set**:
A round-specific collection of ForecastBench questions for which forecasts are requested.
_Avoid_: Dataset, question dataset

**Forecast Set**:
The complete collection of a participant's forecasts for one Question Set, together with the participant and model identity used by ForecastBench.
_Avoid_: Prediction file, forecast prediction file

**Organization Slug**:
The filename-safe representation of a Forecast Set's organization. It is lowercase, preserves letters, digits, and hyphens, replaces other character runs with `_`, and has no leading or trailing `_`.
_Avoid_: Organization name

**Forecast**:
A probability assigned to one requested outcome in a Question Set. A Market Question has one Forecast; a Dataset Question has one Forecast for each requested resolution date.
_Avoid_: Prediction

**Market Question**:
A binary ForecastBench question sourced from a forecasting platform and requiring one Forecast.

**Dataset Question**:
A binary ForecastBench question generated from a time series and requiring a Forecast for each resolution date listed in the Question Set.
_Avoid_: Market Question, dataset row

**Resolution Set**:
ForecastBench's published, progressively updated record of resolution values associated with a Question Set.
_Avoid_: Results file, resolved dataset

**Submission Preflight**:
An assessment of whether a Forecast Set conforms to its exact Question Set and satisfies ForecastBench's submission-readiness rules.
_Avoid_: Schema validation

**Coverage**:
The proportion of requested Forecasts present in a Forecast Set, calculated separately for Market Questions and Dataset Questions. Each resolution date requested by a Dataset Question counts as a separate Forecast.
_Avoid_: File coverage, percentage of questions mentioned

**Validation Artifact**:
A durable, human-readable record of a Submission Preflight's detailed findings and coverage, suitable for a forecaster or reviewer to reference.
_Avoid_: Console output, log file

**Forecast Workspace**:
The current working directory in which a participant keeps Question Sets and prepares Forecast Sets. The toolkit operates on this directory regardless of where the toolkit itself is installed.
_Avoid_: Toolkit repository, installation directory

**Grading**:
An assessment of the accuracy of a submitted **Forecast Set**'s resolved **Forecasts** against its **Resolution Set**, by the rules of ForecastBench's leaderboard.
_Avoid_: Scoring, evaluation

**Imputed Forecast**:
A probability of 0.5 that ForecastBench uses in place of a requested **Forecast** that a **Forecast Set** omits or that ForecastBench cannot use.
_Avoid_: Default forecast, missing forecast

**Brier Score**:
The squared difference between a **Forecast** and the value its question resolved to; lower is better.
_Avoid_: Score, error

**Question Difficulty**:
ForecastBench's estimate of the **Brier Score** a typical forecaster earns on one requested outcome, used to make **Brier Scores** comparable across **Question Sets** of unequal difficulty.
_Avoid_: Question fixed effect, difficulty score

**Brier Index**:
The mean **Brier Score** adjusted for **Question Difficulty**, expressed on ForecastBench's leaderboard scale of 0 to 100, where 100 is perfect and 50 matches always forecasting 0.5. ForecastBench reports it separately for **Market Questions** and **Dataset Questions**, and as an equal-weighted overall value.
_Avoid_: Grade, accuracy score, difficulty-adjusted Brier score

**Scored Forecast**:
One resolved outcome in a **Resolution Set**, paired with a **Forecast** or **Imputed Forecast** that **Grading** scored against it, together with its **Brier Score** and **Question Difficulty**.
_Avoid_: Scored row, graded forecast

**Grading Artifact**:
A durable, human-readable record of a **Grading**: its **Brier Scores** and **Brier Indexes**, the counts of scored, unresolved, and **Imputed Forecasts**, and how current the **Resolution Set** and **Question Difficulty** it used were.
_Avoid_: Grade report, score file
