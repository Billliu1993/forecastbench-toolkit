from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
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


class RefreshStatus(StrEnum):
    UNCHANGED = "UNCHANGED"
    UPDATED = "UPDATED"
    KEPT_EXISTING = "KEPT_EXISTING"


class _QuestionType(StrEnum):
    MARKET = "Market Questions"
    DATASET = "Dataset Questions"


# ForecastBench's source registry, src/sources/_metadata.py at commit 6409c5a.
_SOURCE_TYPES: Mapping[str, _QuestionType] = MappingProxyType(
    {
        "infer": _QuestionType.MARKET,
        "kalshi": _QuestionType.MARKET,
        "manifold": _QuestionType.MARKET,
        "metaculus": _QuestionType.MARKET,
        "polymarket": _QuestionType.MARKET,
        "acled": _QuestionType.DATASET,
        "dbnomics": _QuestionType.DATASET,
        "fred": _QuestionType.DATASET,
        "serpapi": _QuestionType.DATASET,
        "wikipedia": _QuestionType.DATASET,
        "yfinance": _QuestionType.DATASET,
    }
)

# (source, id, resolution date); the resolution date is None for Market Questions.
_MatchKey = tuple[str, str, str | None]


@dataclass(frozen=True, slots=True)
class QuestionTypeGrade:
    scored: int
    unresolved: int
    imputed: int
    brier_score: float | None


@dataclass(frozen=True, slots=True)
class GradingResult:
    artifact_path: Path
    market: QuestionTypeGrade
    dataset: QuestionTypeGrade
    brier_score_by_source: Mapping[str, float]
    resolution_set_refresh: RefreshStatus
    latest_resolution_date: date | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Outcome:
    question_type: _QuestionType
    source: str
    id: str
    resolution_date: date
    resolved_to: float | None

    @property
    def key(self) -> _MatchKey:
        if self.question_type is _QuestionType.MARKET:
            return (self.source, self.id, None)
        return (self.source, self.id, self.resolution_date.isoformat())


@dataclass(frozen=True, slots=True)
class _ResolutionSet:
    outcomes: tuple[_Outcome, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _Refreshed[T]:
    value: T
    path: Path
    status: RefreshStatus
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _ScoredForecast:
    outcome: _Outcome
    brier_score: float


def grade(path: str | Path) -> GradingResult:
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
        download=lambda: _download._source.download_resolution_set(canonical_name),
        parse=lambda content: _parse_resolution_set(content, forecast_due_date),
    )
    resolution_set = refreshed_resolution_set.value

    usable_forecasts = _usable_forecasts(forecast_set["forecasts"])
    scored, unresolved, imputed = _score(resolution_set.outcomes, usable_forecasts)
    market = _question_type_grade(_QuestionType.MARKET, scored, unresolved, imputed)
    dataset = _question_type_grade(_QuestionType.DATASET, scored, unresolved, imputed)
    result = GradingResult(
        artifact_path=(
            workspace / _GRADING_STORE / f"{forecast_set_path.stem}.grading.md"
        ),
        market=market,
        dataset=dataset,
        brier_score_by_source=_brier_score_by_source(scored),
        resolution_set_refresh=refreshed_resolution_set.status,
        latest_resolution_date=max(
            (forecast.outcome.resolution_date for forecast in scored), default=None
        ),
        warnings=(
            *refreshed_resolution_set.warnings,
            *resolution_set.warnings,
            *_imputed_share_warnings(market, dataset),
        ),
    )
    report = _render_report(
        result,
        forecast_set_path=forecast_set_path,
        forecast_set_sha256=hashlib.sha256(forecast_set_content).hexdigest(),
        question_set=forecast_set["question_set"],
        forecast_due_date=forecast_due_date,
        resolution_set_path=refreshed_resolution_set.path,
    )
    replace_atomically(
        report, result.artifact_path, action="write the Grading Artifact"
    )
    return result


def _refresh[T](
    path: Path,
    description: str,
    *,
    download: Callable[[], bytes],
    parse: Callable[[bytes], T],
) -> _Refreshed[T]:
    """Download a workspace copy again, or fall back to the copy already there."""
    try:
        existing = path.read_bytes()
    except FileNotFoundError:
        existing = None
    except OSError as error:
        raise ToolkitError(f"Could not read {description} at {path}") from error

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
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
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
        forecast_due_date = question_set.removesuffix(suffix)
        try:
            parsed = date.fromisoformat(forecast_due_date)
        except ValueError:
            pass
        else:
            if parsed.isoformat() == forecast_due_date:
                return parsed
    raise ToolkitError(
        "The Forecast Set's 'question_set' must name a canonical Question Set, "
        "<forecast_due_date>-llm.json"
    )


def _parse_resolution_set(content: bytes, forecast_due_date: date) -> _ResolutionSet:
    _download._verify_resolution_set_round(content, forecast_due_date)
    rows = json.loads(content)["resolutions"]
    outcomes: list[_Outcome] = []
    unknown_sources = Counter[str]()
    for row_number, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ToolkitError(f"Resolution Set row {row_number} must be an object")
        identifier = row.get("id")
        if isinstance(identifier, list):
            continue  # Combination questions, which ForecastBench no longer scores.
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
        if not resolved:
            if question_type is _QuestionType.MARKET:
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
    return _ResolutionSet(tuple(outcomes), warnings)


def _parse_resolution_date(value: Any) -> date | None:
    if type(value) is not str:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _is_finite_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _usable_forecasts(forecasts: list[Any]) -> dict[_MatchKey, float]:
    """Keep the Forecasts that ForecastBench's preparation step keeps.

    Follows src/resolve/_prepare.py at ForecastBench commit 6409c5a.
    """
    usable: dict[_MatchKey, float] = {}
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
        if question_type is _QuestionType.MARKET:
            usable.setdefault((source, identifier, None), float(probability))
            continue
        resolution_date = forecast.get("resolution_date")
        if type(resolution_date) is not str:
            continue
        key = (source, identifier, resolution_date[:10])
        if key in dataset_rows:
            raise ToolkitError(
                f"Forecast rows {dataset_rows[key]} and {row_number} are duplicate "
                f"Dataset Question Forecasts for source {source!r}, id "
                f"{identifier!r}, resolution date {key[2]!r}. ForecastBench rejects "
                "a Forecast Set with duplicate Dataset Question Forecasts"
            )
        dataset_rows[key] = row_number
        usable[key] = float(probability)
    return usable


def _is_probability(value: Any) -> bool:
    return _is_finite_number(value) and 0 <= value <= 1


def _score(
    outcomes: tuple[_Outcome, ...],
    usable_forecasts: dict[_MatchKey, float],
) -> tuple[list[_ScoredForecast], Counter[_QuestionType], Counter[_QuestionType]]:
    scored: list[_ScoredForecast] = []
    unresolved = Counter[_QuestionType]()
    imputed = Counter[_QuestionType]()
    for outcome in outcomes:
        forecast = usable_forecasts.get(outcome.key)
        if forecast is None:
            imputed[outcome.question_type] += 1
            forecast = _IMPUTED_FORECAST
        if outcome.resolved_to is None:
            unresolved[outcome.question_type] += 1
        else:
            scored.append(
                _ScoredForecast(outcome, (forecast - outcome.resolved_to) ** 2)
            )
    return scored, unresolved, imputed


def _question_type_grade(
    question_type: _QuestionType,
    scored: list[_ScoredForecast],
    unresolved: Counter[_QuestionType],
    imputed: Counter[_QuestionType],
) -> QuestionTypeGrade:
    brier_scores = [
        forecast.brier_score
        for forecast in scored
        if forecast.outcome.question_type is question_type
    ]
    return QuestionTypeGrade(
        scored=len(brier_scores),
        unresolved=unresolved[question_type],
        imputed=imputed[question_type],
        brier_score=fmean(brier_scores) if brier_scores else None,
    )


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


def _brier_score_by_source(scored: list[_ScoredForecast]) -> Mapping[str, float]:
    by_source: dict[str, list[float]] = {}
    for forecast in scored:
        by_source.setdefault(forecast.outcome.source, []).append(forecast.brier_score)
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
) -> str:
    rows = "".join(
        f"| {question_type} | {grade.scored} | {grade.unresolved} | "
        f"{grade.imputed} | {_render_brier_score(grade.brier_score)} |\n"
        for question_type, grade in (
            (_QuestionType.MARKET, result.market),
            (_QuestionType.DATASET, result.dataset),
        )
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
        f"{_render_date(result.latest_resolution_date)}\n\n"
        "## Brier Scores\n\n"
        "| Question type | Scored | Unresolved | Imputed | Brier Score |\n"
        "| --- | ---: | ---: | ---: | ---: |\n"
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


def _render_refresh(status: RefreshStatus) -> str:
    if status is RefreshStatus.KEPT_EXISTING:
        return f"{status}. The refresh failed, so this copy may be out of date"
    return status


def _render_date(value: date | None) -> str:
    return "unavailable" if value is None else value.isoformat()
