from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from ._errors import ToolkitError

_QUESTION_SET_STORE = Path(".forecastbench/datasets/question_sets")
_VALIDATION_STORE = Path(".forecastbench/validation")


class ValidationStatus(StrEnum):
    PASS = "PASS"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    FAIL = "FAIL"


@dataclass(frozen=True, slots=True)
class ValidationResult:
    status: ValidationStatus
    artifact_path: Path


@dataclass(frozen=True, slots=True)
class _ForecastIdentity:
    source: str
    identifier: str
    resolution_date: str | None


def validate(path: str | Path) -> ValidationResult:
    """Run Submission Preflight in the current Forecast Workspace."""
    try:
        workspace = Path.cwd()
    except OSError as error:
        raise ToolkitError(
            "Could not determine the current Forecast Workspace"
        ) from error

    forecast_set_path = Path(path)
    if not forecast_set_path.is_absolute():
        forecast_set_path = workspace / forecast_set_path
    forecast_set = _read_json_object(forecast_set_path, "Forecast Set")

    question_set_name = forecast_set.get("question_set")
    if not isinstance(question_set_name, str):
        raise ToolkitError("The Forecast Set does not name a Question Set")
    question_set_store = workspace / _QUESTION_SET_STORE
    question_set_component = Path(question_set_name)
    if (
        question_set_name in {"", ".", ".."}
        or question_set_component.name != question_set_name
    ):
        raise ToolkitError("The Forecast Set must name a cached Question Set filename")
    question_set_path = question_set_store / question_set_component
    try:
        contained_in_store = question_set_path.resolve().is_relative_to(
            question_set_store.resolve()
        )
    except (OSError, RuntimeError) as error:
        raise ToolkitError(
            f"Could not locate the cached Question Set at {question_set_path}"
        ) from error
    if not contained_in_store:
        raise ToolkitError("The Forecast Set must name a cached Question Set filename")
    question_set = _read_json_object(question_set_path, "Question Set")

    _verify_complete_compatibility(forecast_set, question_set, question_set_name)

    artifact_path = (
        workspace / _VALIDATION_STORE / f"{forecast_set_path.stem}.validation.md"
    )
    report = (
        "# ForecastBench Submission Preflight\n\n"
        "Status: PASS\n\n"
        f"Forecast Set: {forecast_set_path}\n\n"
        f"Question Set: {question_set_path}\n"
    )
    try:
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_text(report, encoding="utf-8")
    except OSError as error:
        raise ToolkitError(
            f"Could not write the Validation Artifact at {artifact_path}"
        ) from error
    return ValidationResult(ValidationStatus.PASS, artifact_path)


def _read_json_object(path: Path, description: str) -> dict[str, Any]:
    try:
        document = json.loads(path.read_bytes())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ToolkitError(f"Could not read the {description} at {path}") from error
    if not isinstance(document, dict):
        raise ToolkitError(f"The {description} must be a JSON object")
    return document


def _verify_complete_compatibility(
    forecast_set: dict[str, Any],
    question_set: dict[str, Any],
    question_set_name: str,
) -> None:
    if question_set.get("question_set") != question_set_name:
        raise ToolkitError(
            "The cached Question Set identity does not match its filename"
        )

    expected = Counter[_ForecastIdentity]()
    questions = question_set.get("questions")
    if not isinstance(questions, list):
        raise ToolkitError("The cached Question Set has invalid questions metadata")
    for question in questions:
        if not isinstance(question, dict):
            raise ToolkitError("The cached Question Set contains an invalid question")
        identifier = question.get("id")
        source = question.get("source")
        resolution_dates = question.get("resolution_dates")
        if resolution_dates == "N/A":
            expected[_ForecastIdentity(source, identifier, None)] += 1
        elif isinstance(resolution_dates, list):
            for resolution_date in resolution_dates:
                expected[_ForecastIdentity(source, identifier, resolution_date)] += 1
        else:
            raise ToolkitError("The cached Question Set has invalid resolution dates")

    actual = Counter[_ForecastIdentity]()
    forecasts = forecast_set.get("forecasts")
    if not isinstance(forecasts, list):
        raise ToolkitError("The Forecast Set has invalid forecasts metadata")
    for forecast in forecasts:
        if not isinstance(forecast, dict):
            raise ToolkitError("The Forecast Set contains an invalid Forecast")
        identity = _ForecastIdentity(
            source=forecast.get("source"),
            identifier=forecast.get("id"),
            resolution_date=forecast.get("resolution_date"),
        )
        actual[identity] += 1

    if actual != expected:
        raise ToolkitError("The Forecast Set is not complete and compatible")
