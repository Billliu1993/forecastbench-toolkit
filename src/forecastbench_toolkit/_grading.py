from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from importlib.metadata import version
from pathlib import Path
from statistics import fmean
from types import MappingProxyType
from typing import Any

from . import _download
from ._errors import ToolkitError
from ._files import replace_atomically

_GRADING_STORE = Path(".forecastbench/grading")
_IMPUTED_FORECAST = 0.5
_IMPUTED_LIMIT_PERCENT = 5
_TOURNAMENT_LEADERBOARD_DELAY = timedelta(days=50)
# ForecastBench's FORECAST_HORIZONS_IN_DAYS, src/helpers/constants.py at commit
# 6409c5a.
_FORECAST_HORIZONS_IN_DAYS = (7, 30, 90, 180, 365)


class RefreshStatus(StrEnum):
    UNCHANGED = "UNCHANGED"
    UPDATED = "UPDATED"
    KEPT_EXISTING = "KEPT_EXISTING"
    SKIPPED = "SKIPPED"


class QuestionType(StrEnum):
    MARKET = "Market Questions"
    DATASET = "Dataset Questions"


# ForecastBench's source registry, src/sources/_metadata.py at commit 6409c5a.
_SOURCE_TYPES: Mapping[str, QuestionType] = MappingProxyType(
    {
        "infer": QuestionType.MARKET,
        "kalshi": QuestionType.MARKET,
        "manifold": QuestionType.MARKET,
        "metaculus": QuestionType.MARKET,
        "polymarket": QuestionType.MARKET,
        "acled": QuestionType.DATASET,
        "dbnomics": QuestionType.DATASET,
        "fred": QuestionType.DATASET,
        "serpapi": QuestionType.DATASET,
        "wikipedia": QuestionType.DATASET,
        "yfinance": QuestionType.DATASET,
    }
)

# (source, id, resolution date); the resolution date is None for Market Questions.
_MatchKey = tuple[str, str, str | None]
# (forecast due date, source, id, horizon in days); the horizon is None for
# Market Questions.
_DifficultyKey = tuple[date, str, str, float | None]


@dataclass(frozen=True, slots=True)
class QuestionTypeGrade:
    scored: int
    unresolved: int
    imputed: int
    brier_score: float | None
    with_question_difficulty: int
    brier_index: float | None


@dataclass(frozen=True, slots=True)
class ScoredForecast:
    question_type: QuestionType
    source: str
    id: str
    resolution_date: date
    resolved_to: float
    forecast: float
    imputed: bool
    brier_score: float
    question_difficulty: float | None


@dataclass(frozen=True, slots=True)
class GradingResult:
    artifact_path: Path
    market: QuestionTypeGrade
    dataset: QuestionTypeGrade
    overall_brier_index: float | None
    brier_score_by_source: Mapping[str, float]
    resolution_set_refresh: RefreshStatus
    latest_resolution_date: date | None
    question_difficulty_refresh: RefreshStatus
    latest_question_difficulty_date: date | None
    warnings: tuple[str, ...]
    scored_forecasts: tuple[ScoredForecast, ...]


@dataclass(frozen=True, slots=True)
class _Outcome:
    question_type: QuestionType
    source: str
    id: str
    resolution_date: date
    resolved_to: float | None

    @property
    def key(self) -> _MatchKey:
        if self.question_type is QuestionType.MARKET:
            return (self.source, self.id, None)
        return (self.source, self.id, self.resolution_date.isoformat())


@dataclass(frozen=True, slots=True)
class _ResolutionSet:
    outcomes: tuple[_Outcome, ...]
    dataset_resolution_dates: frozenset[date]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _QuestionDifficulty:
    by_forecast: Mapping[_DifficultyKey, float]
    leaderboard_shift_by_type: Mapping[QuestionType, float]
    rounds: frozenset[date]

    def of(self, outcome: _Outcome, forecast_due_date: date) -> float | None:
        horizon = (
            None
            if outcome.question_type is QuestionType.MARKET
            else (outcome.resolution_date - forecast_due_date).days
        )
        return self.by_forecast.get(
            (forecast_due_date, outcome.source, outcome.id, horizon)
        )


@dataclass(frozen=True, slots=True)
class _Refreshed[T]:
    value: T
    path: Path
    status: RefreshStatus
    warnings: tuple[str, ...]


def grade(path: str | Path, *, refresh: bool = True) -> GradingResult:
    """Grade a submitted Forecast Set in the current Forecast Workspace."""
    try:
        workspace = Path.cwd()
    except OSError as error:
        raise ToolkitError(
            "Could not determine the current Forecast Workspace"
        ) from error

    forecast_set_path = Path(path)
    if not forecast_set_path.is_absolute():
        forecast_set_path = workspace / forecast_set_path
    forecast_set_content = _read_forecast_set(forecast_set_path)
    forecast_set = _parse_forecast_set(forecast_set_content)
    forecast_due_date = _forecast_due_date(forecast_set)

    canonical_name = f"{forecast_due_date.isoformat()}_resolution_set.json"
    refreshed_resolution_set = _refresh(
        workspace / _download._RESOLUTION_SET_STORE / canonical_name,
        "the Resolution Set",
        refresh=refresh,
        download=lambda: _download._source.download_resolution_set(canonical_name),
        parse=lambda content: _parse_resolution_set(content, forecast_due_date),
    )
    resolution_set = refreshed_resolution_set.value
    usable_forecasts = _usable_forecasts(
        forecast_set["forecasts"],
        _requested_dates(forecast_due_date, resolution_set),
    )
    refreshed_difficulty = _refresh(
        workspace / _download._QUESTION_DIFFICULTY_PATH,
        "the Question Difficulty file",
        refresh=refresh,
        download=lambda: _download._source.download_question_difficulty(),
        parse=_parse_question_difficulty,
    )
    difficulty = refreshed_difficulty.value

    scored, unresolved, imputed = _score(
        resolution_set.outcomes, usable_forecasts, difficulty, forecast_due_date
    )
    market, market_rescaled = _question_type_grade(
        QuestionType.MARKET, scored, unresolved, imputed, difficulty
    )
    dataset, dataset_rescaled = _question_type_grade(
        QuestionType.DATASET, scored, unresolved, imputed, difficulty
    )
    overall_rescaled = (
        None
        if market_rescaled is None or dataset_rescaled is None
        else fmean((market_rescaled, dataset_rescaled))
    )
    result = GradingResult(
        artifact_path=(
            workspace / _GRADING_STORE / f"{forecast_set_path.stem}.grading.md"
        ),
        market=market,
        dataset=dataset,
        overall_brier_index=_brier_index(overall_rescaled),
        brier_score_by_source=_brier_score_by_source(scored),
        resolution_set_refresh=refreshed_resolution_set.status,
        latest_resolution_date=max(
            (forecast.resolution_date for forecast in scored), default=None
        ),
        question_difficulty_refresh=refreshed_difficulty.status,
        latest_question_difficulty_date=max(difficulty.rounds, default=None),
        warnings=(
            *refreshed_resolution_set.warnings,
            *refreshed_difficulty.warnings,
            *resolution_set.warnings,
            *_imputed_share_warnings(market, dataset),
            *_brier_index_warnings(
                forecast_due_date,
                difficulty,
                (
                    ("Market Questions", market, market_rescaled),
                    ("Dataset Questions", dataset, dataset_rescaled),
                ),
                overall_rescaled,
            ),
        ),
        scored_forecasts=scored,
    )
    report = _render_report(
        result,
        forecast_set_path=forecast_set_path,
        forecast_set_sha256=hashlib.sha256(forecast_set_content).hexdigest(),
        question_set=forecast_set["question_set"],
        forecast_due_date=forecast_due_date,
        resolution_set_path=refreshed_resolution_set.path,
        question_difficulty_path=refreshed_difficulty.path,
    )
    replace_atomically(
        report, result.artifact_path, action="write the Grading Artifact"
    )
    return result


def _refresh[T](
    path: Path,
    description: str,
    *,
    refresh: bool,
    download: Callable[[], bytes],
    parse: Callable[[bytes], T],
) -> _Refreshed[T]:
    try:
        existing = path.read_bytes()
    except FileNotFoundError:
        existing = None
    except OSError as error:
        raise ToolkitError(f"Could not read {description} at {path}") from error

    if not refresh:
        if existing is None:
            raise ToolkitError(
                f"The Forecast Workspace has no copy of {description} at {path}. "
                "Grade once with a refresh to download it"
            )
        try:
            value = parse(existing)
        except ToolkitError as error:
            raise ToolkitError(
                f"The copy of {description} at {path} is not usable: {error}"
            ) from error
        return _Refreshed(value, path, RefreshStatus.SKIPPED, ())

    try:
        content = download()
        value = parse(content)
    except ToolkitError as error:
        if existing is None:
            raise ToolkitError(
                f"Could not refresh {description}, and the Forecast Workspace has "
                f"no copy of it: {error}"
            ) from error
        try:
            value = parse(existing)
        except ToolkitError as existing_error:
            raise ToolkitError(
                f"Could not refresh {description} ({error}), and the copy at "
                f"{path} is not usable: {existing_error}"
            ) from existing_error
        warning = (
            f"Could not refresh {description}: {error}. Grading used the copy "
            f"already in the Forecast Workspace, which may be out of date"
        )
        return _Refreshed(value, path, RefreshStatus.KEPT_EXISTING, (warning,))

    if content == existing:
        return _Refreshed(value, path, RefreshStatus.UNCHANGED, ())
    replace_atomically(content, path, action=f"install {description}")
    return _Refreshed(value, path, RefreshStatus.UPDATED, ())


def _read_forecast_set(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise ToolkitError(f"Could not read the Forecast Set at {path}") from error


def _parse_forecast_set(content: bytes) -> dict[str, Any]:
    try:
        document = json.loads(content)
    # ValueError covers JSONDecodeError, UnicodeDecodeError, and an integer of
    # more than 4300 digits.
    except (ValueError, RecursionError) as error:
        raise ToolkitError("The Forecast Set is not readable JSON") from error
    if not isinstance(document, dict):
        raise ToolkitError("The Forecast Set must be a JSON object")
    if not isinstance(document.get("forecasts"), list):
        raise ToolkitError("The Forecast Set must have a 'forecasts' array")
    return document


def _forecast_due_date(forecast_set: dict[str, Any]) -> date:
    question_set = forecast_set.get("question_set")
    suffix = "-llm.json"
    if type(question_set) is str and question_set.endswith(suffix):
        forecast_due_date = _canonical_date(question_set.removesuffix(suffix))
        if forecast_due_date is not None:
            return forecast_due_date
    raise ToolkitError(
        "The Forecast Set's 'question_set' must name a canonical Question Set, "
        "<forecast_due_date>-llm.json"
    )


def _parse_resolution_set(content: bytes, forecast_due_date: date) -> _ResolutionSet:
    rows = _download._verify_resolution_set_round(content, forecast_due_date)
    outcomes: list[_Outcome] = []
    dataset_resolution_dates: set[date] = set()
    unknown_sources = Counter[str]()
    for row_number, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ToolkitError(f"Resolution Set row {row_number} must be an object")
        identifier = row.get("id")
        if isinstance(identifier, list):
            continue  # A combination question.
        source = row.get("source")
        if type(identifier) is not str or type(source) is not str:
            raise ToolkitError(
                f"Resolution Set row {row_number} has an invalid id or source"
            )
        question_type = _SOURCE_TYPES.get(source)
        if question_type is None:
            unknown_sources[source] += 1
            continue
        resolved = row.get("resolved")
        if type(resolved) is not bool:
            raise ToolkitError(
                f"Resolution Set row {row_number} has an invalid resolved flag"
            )
        resolution_date = _parse_resolution_date(row.get("resolution_date"))
        if resolution_date is None:
            raise ToolkitError(
                f"Resolution Set row {row_number} has an invalid resolution date"
            )
        if question_type is QuestionType.DATASET:
            dataset_resolution_dates.add(resolution_date)
        if not resolved:
            if question_type is QuestionType.MARKET:
                # An unresolved Market Question's resolved_to is its current
                # market price, which ForecastBench does not score.
                outcomes.append(
                    _Outcome(question_type, source, identifier, resolution_date, None)
                )
            continue
        resolved_to = row.get("resolved_to")
        if not _is_finite_number(resolved_to):
            raise ToolkitError(
                f"Resolution Set row {row_number} has an invalid resolved_to value"
            )
        outcomes.append(
            _Outcome(
                question_type, source, identifier, resolution_date, float(resolved_to)
            )
        )
    warnings = tuple(
        f"The Resolution Set has {count} rows from unknown source {source!r}, "
        "which Grading leaves out"
        for source, count in sorted(unknown_sources.items())
    )
    return _ResolutionSet(
        tuple(outcomes), frozenset(dataset_resolution_dates), warnings
    )


def _parse_resolution_date(value: Any) -> date | None:
    if type(value) is not str:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _is_finite_number(value: Any) -> bool:
    """Return whether value is a JSON number that converts to a finite float."""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _parse_question_difficulty(content: bytes) -> _QuestionDifficulty:
    try:
        records = json.loads(
            content, parse_constant=_download._reject_non_standard_constant
        )
    except (ValueError, RecursionError) as error:
        raise ToolkitError(
            "The Question Difficulty file is not readable JSON"
        ) from error
    if not isinstance(records, list):
        raise ToolkitError("The Question Difficulty file must be a JSON array")

    by_forecast: dict[_DifficultyKey, float] = {}
    by_type: dict[QuestionType, list[float]] = {}
    rounds: set[date] = set()
    for number, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            raise ToolkitError(f"Question Difficulty record {number} must be an object")
        forecast_due_date = _canonical_date(record.get("forecast_due_date"))
        source = record.get("source")
        identifier = record.get("id")
        horizon = record.get("horizon")
        difficulty = record.get("question_fixed_effect")
        checks = {
            "forecast_due_date": forecast_due_date is not None,
            "source": type(source) is str,
            "id": type(identifier) is str,
            "horizon": horizon is None or _is_finite_number(horizon),
            "leaderboard_type": type(record.get("leaderboard_type")) is str,
            "question_fixed_effect": "question_fixed_effect" in record
            and (difficulty is None or _is_finite_number(difficulty)),
        }
        invalid_fields = [field for field, valid in checks.items() if not valid]
        if forecast_due_date is None or invalid_fields:
            raise ToolkitError(
                f"Question Difficulty record {number} has invalid or missing "
                f"fields: {', '.join(invalid_fields)}"
            )
        rounds.add(forecast_due_date)
        question_type = _SOURCE_TYPES.get(source)
        if question_type is None or difficulty is None:
            continue
        by_forecast[(forecast_due_date, source, identifier, horizon)] = float(
            difficulty
        )
        by_type.setdefault(question_type, []).append(float(difficulty))
    return _QuestionDifficulty(
        by_forecast=MappingProxyType(by_forecast),
        leaderboard_shift_by_type=MappingProxyType(
            {question_type: fmean(values) for question_type, values in by_type.items()}
        ),
        rounds=frozenset(rounds),
    )


def _canonical_date(value: Any) -> date | None:
    if type(value) is not str:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == value else None


def _requested_dates(
    forecast_due_date: date, resolution_set: _ResolutionSet
) -> frozenset[str]:
    """Return the Dataset Question resolution dates that the round requested.

    The Resolution Set's dates cover older rounds that used longer horizons.
    """
    horizon_dates = {
        forecast_due_date + timedelta(days=days) for days in _FORECAST_HORIZONS_IN_DAYS
    }
    return frozenset(
        requested.isoformat()
        for requested in horizon_dates | resolution_set.dataset_resolution_dates
    )


def _usable_forecasts(
    forecasts: list[Any], requested_dates: frozenset[str]
) -> dict[_MatchKey, list[float]]:
    """Keep the Forecasts that ForecastBench's preparation step keeps.

    Each key holds its probabilities in Forecast Set order. A Market Question
    key can hold several, because ForecastBench scores each one.

    Follows src/resolve/_prepare.py at ForecastBench commit 6409c5a.
    """
    usable: dict[_MatchKey, list[float]] = {}
    dataset_rows: dict[_MatchKey, int] = {}
    for row_number, forecast in enumerate(forecasts, start=1):
        if not isinstance(forecast, dict):
            continue
        identifier = forecast.get("id")
        source = forecast.get("source")
        probability = forecast.get("forecast")
        if type(identifier) is not str or type(source) is not str:
            continue
        source = source.lower()
        question_type = _SOURCE_TYPES.get(source)
        if question_type is None or not _is_probability(probability):
            continue
        if question_type is QuestionType.MARKET:
            usable.setdefault((source, identifier, None), []).append(float(probability))
            continue
        resolution_date = forecast.get("resolution_date")
        if type(resolution_date) is not str:
            continue
        key = (source, identifier, resolution_date[:10])
        if key[2] not in requested_dates:
            continue
        if key in dataset_rows:
            raise ToolkitError(
                f"Forecast rows {dataset_rows[key]} and {row_number} are duplicate "
                f"Dataset Question Forecasts for source {source!r}, id "
                f"{identifier!r}, resolution date {key[2]!r}. ForecastBench rejects "
                "a Forecast Set with duplicate Dataset Question Forecasts"
            )
        dataset_rows[key] = row_number
        usable[key] = [float(probability)]
    return usable


def _is_probability(value: Any) -> bool:
    return _is_finite_number(value) and 0 <= value <= 1


def _score(
    outcomes: tuple[_Outcome, ...],
    usable_forecasts: dict[_MatchKey, list[float]],
    difficulty: _QuestionDifficulty,
    forecast_due_date: date,
) -> tuple[tuple[ScoredForecast, ...], Counter[QuestionType], Counter[QuestionType]]:
    scored: list[ScoredForecast] = []
    unresolved = Counter[QuestionType]()
    imputed = Counter[QuestionType]()
    for outcome in outcomes:
        forecasts = usable_forecasts.get(outcome.key)
        is_imputed = forecasts is None
        if is_imputed:
            imputed[outcome.question_type] += 1
            forecasts = [_IMPUTED_FORECAST]
        for forecast in forecasts:
            if outcome.resolved_to is None:
                unresolved[outcome.question_type] += 1
            else:
                scored.append(
                    ScoredForecast(
                        outcome.question_type,
                        outcome.source,
                        outcome.id,
                        outcome.resolution_date,
                        outcome.resolved_to,
                        forecast,
                        is_imputed,
                        (forecast - outcome.resolved_to) ** 2,
                        difficulty.of(outcome, forecast_due_date),
                    )
                )
    return tuple(scored), unresolved, imputed


def _question_type_grade(
    question_type: QuestionType,
    scored: tuple[ScoredForecast, ...],
    unresolved: Counter[QuestionType],
    imputed: Counter[QuestionType],
    difficulty: _QuestionDifficulty,
) -> tuple[QuestionTypeGrade, float | None]:
    """Grade one question type, and return its rescaled score for the overall."""
    forecasts = [
        forecast for forecast in scored if forecast.question_type is question_type
    ]
    adjusted = [
        forecast.brier_score - forecast.question_difficulty
        for forecast in forecasts
        if forecast.question_difficulty is not None
    ]
    rescaled = (
        fmean(adjusted) + difficulty.leaderboard_shift_by_type[question_type]
        if adjusted
        else None
    )
    grade = QuestionTypeGrade(
        scored=len(forecasts),
        unresolved=unresolved[question_type],
        imputed=imputed[question_type],
        brier_score=(
            fmean(forecast.brier_score for forecast in forecasts) if forecasts else None
        ),
        with_question_difficulty=len(adjusted),
        brier_index=_brier_index(rescaled),
    )
    return grade, rescaled


def _brier_index(rescaled: float | None) -> float | None:
    if rescaled is None or rescaled < 0:
        return None
    return (1 - math.sqrt(rescaled)) * 100


def _brier_index_warnings(
    forecast_due_date: date,
    difficulty: _QuestionDifficulty,
    question_types: tuple[tuple[str, QuestionTypeGrade, float | None], ...],
    overall_rescaled: float | None,
) -> tuple[str, ...]:
    if forecast_due_date not in difficulty.rounds:
        earliest = forecast_due_date + _TOURNAMENT_LEADERBOARD_DELAY
        warning = (
            "ForecastBench has not published Question Difficulty for the "
            f"{forecast_due_date.isoformat()} round, so the Brier Index is "
            "unavailable. The round joins the tournament leaderboard no earlier "
            f"than {earliest.isoformat()}, 50 days after its forecast due date"
        )
        return (warning,)
    warnings = [
        f"The Brier Index for {label} is unavailable because no scored Forecast "
        "has Question Difficulty"
        for label, grade, _ in question_types
        if grade.scored and not grade.with_question_difficulty
    ]
    for label, rescaled in (
        *((label, rescaled) for label, _, rescaled in question_types),
        ("all questions", overall_rescaled),
    ):
        if rescaled is not None and rescaled < 0:
            warnings.append(
                f"The Brier Index for {label} is unavailable because its rescaled "
                f"score, {rescaled:.4f}, is below 0 and has no square root"
            )
    return tuple(warnings)


def _imputed_share_warnings(
    market: QuestionTypeGrade, dataset: QuestionTypeGrade
) -> tuple[str, ...]:
    shares = [
        (label, grade.imputed, grade.scored + grade.unresolved)
        for label, grade in (
            ("Market Questions", market),
            ("Dataset Questions", dataset),
        )
    ]
    shares.append(
        (
            "all questions",
            market.imputed + dataset.imputed,
            sum(total for _, _, total in shares),
        )
    )
    if all(
        imputed * 100 <= total * _IMPUTED_LIMIT_PERCENT for _, imputed, total in shares
    ):
        return ()
    rendered = ", ".join(
        f"{label} {imputed}/{total} ({imputed / total:.2%})"
        for label, imputed, total in shares
        if total
    )
    warning = (
        f"Imputed Forecasts are above ForecastBench's {_IMPUTED_LIMIT_PERCENT}% "
        f"limit: {rendered}. ForecastBench leaves this Forecast Set off the "
        "leaderboard"
    )
    return (warning,)


def _brier_score_by_source(scored: tuple[ScoredForecast, ...]) -> Mapping[str, float]:
    by_source: dict[str, list[float]] = {}
    for forecast in scored:
        by_source.setdefault(forecast.source, []).append(forecast.brier_score)
    return MappingProxyType(
        {source: fmean(by_source[source]) for source in sorted(by_source)}
    )


def _render_report(
    result: GradingResult,
    *,
    forecast_set_path: Path,
    forecast_set_sha256: str,
    question_set: str,
    forecast_due_date: date,
    resolution_set_path: Path,
    question_difficulty_path: Path,
) -> str:
    grades = (result.market, result.dataset)
    rows = "".join(
        f"| {question_type} | {grade.scored} | {grade.unresolved} | "
        f"{grade.imputed} | {_render_brier_score(grade.brier_score)} | "
        f"{grade.with_question_difficulty} | {_render_brier_index(grade.brier_index)} |\n"
        for question_type, grade in zip(QuestionType, grades, strict=True)
    )
    rows += (
        f"| Overall | {sum(grade.scored for grade in grades)} | "
        f"{sum(grade.unresolved for grade in grades)} | "
        f"{sum(grade.imputed for grade in grades)} | n/a | "
        f"{sum(grade.with_question_difficulty for grade in grades)} | "
        f"{_render_brier_index(result.overall_brier_index)} |\n"
    )
    source_rows = "".join(
        f"| {source} | {_render_brier_score(brier_score)} |\n"
        for source, brier_score in result.brier_score_by_source.items()
    )
    warnings = "".join(f"- {warning}\n" for warning in result.warnings) or "- None.\n"
    return (
        "# ForecastBench Grading\n\n"
        f"Toolkit Version: {version('forecastbench-toolkit')}\n\n"
        "## Forecast Set\n\n"
        f"- Forecast Set Path: {forecast_set_path}\n"
        f"- Forecast Set SHA-256: `{forecast_set_sha256}`\n"
        f"- Question Set: {question_set}\n"
        f"- Forecast Due Date: {forecast_due_date.isoformat()}\n\n"
        "## Data\n\n"
        f"- Resolution Set Path: {resolution_set_path}\n"
        "- Resolution Set Refresh: "
        f"{_render_refresh(result.resolution_set_refresh)}\n"
        "- Latest Resolution Date: "
        f"{_render_date(result.latest_resolution_date)}\n"
        f"- Question Difficulty Path: {question_difficulty_path}\n"
        "- Question Difficulty Refresh: "
        f"{_render_refresh(result.question_difficulty_refresh)}\n"
        "- Latest Question Difficulty Round: "
        f"{_render_date(result.latest_question_difficulty_date)}\n\n"
        "## Scores\n\n"
        "| Question type | Scored | Unresolved | Imputed | Brier Score "
        "| With Question Difficulty | Brier Index |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n"
        f"{rows}\n"
        "## Brier Score by source\n\n"
        "| Source | Brier Score |\n"
        "| --- | ---: |\n"
        f"{source_rows}\n"
        "## Warnings\n\n"
        f"{warnings}"
    )


def _render_brier_score(value: float | None) -> str:
    return "unavailable" if value is None else f"{value:.4f}"


def _render_brier_index(value: float | None) -> str:
    return "unavailable" if value is None else f"{value:.1f}"


def _render_refresh(status: RefreshStatus) -> str:
    if status is RefreshStatus.KEPT_EXISTING:
        return f"{status}. The refresh failed, so this copy may be out of date"
    if status is RefreshStatus.SKIPPED:
        return f"{status}. Grading did not refresh this copy"
    return status


def _render_date(value: date | None) -> str:
    return "unavailable" if value is None else value.isoformat()
