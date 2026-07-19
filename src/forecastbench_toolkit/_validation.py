from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from ._errors import ToolkitError

_QUESTION_SET_STORE = Path(".forecastbench/datasets/question_sets")
_VALIDATION_STORE = Path(".forecastbench/validation")
_REQUIRED_TOP_LEVEL_FIELDS = (
    "organization",
    "model",
    "model_organization",
    "question_set",
    "forecasts",
)
_REQUIRED_FORECAST_FIELDS = ("id", "source", "forecast", "resolution_date")
_KNOWN_TOP_LEVEL_FIELDS = frozenset(_REQUIRED_TOP_LEVEL_FIELDS)
_KNOWN_FORECAST_FIELDS = frozenset((*_REQUIRED_FORECAST_FIELDS, "reasoning"))
_FORECAST_SET_FILENAME = re.compile(
    r"^(?P<date>[^.]+)\.(?P<slug>[^.]*)\.(?P<submission>[^.]+)\.json$"
)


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


class _ForecastSetIncompatibility(ValueError):
    pass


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
    artifact_path = (
        workspace / _VALIDATION_STORE / f"{forecast_set_path.stem}.validation.md"
    )
    try:
        forecast_set = _read_forecast_set(forecast_set_path)
    except _ForecastSetIncompatibility as error:
        return _write_failure_result(artifact_path, forecast_set_path, str(error))
    warnings = _unknown_field_warnings(forecast_set)
    top_level_errors = _top_level_field_errors(forecast_set)
    if top_level_errors:
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            top_level_errors,
            warnings,
        )
    forecast_errors = _forecast_field_errors(forecast_set["forecasts"])
    if forecast_errors:
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            forecast_errors,
            warnings,
        )

    question_set_name = forecast_set.get("question_set")
    if not isinstance(question_set_name, str):
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            "The Forecast Set does not name a Question Set",
            warnings,
        )
    question_set_store = workspace / _QUESTION_SET_STORE
    question_set_component = Path(question_set_name)
    if (
        question_set_name in {"", ".", ".."}
        or question_set_component.name != question_set_name
    ):
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            "The Forecast Set must name a cached Question Set filename",
            warnings,
        )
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
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            "The Forecast Set must name a cached Question Set filename",
            warnings,
        )
    try:
        question_set_path.stat()
    except FileNotFoundError:
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            f"The exact Question Set {question_set_name!r} is not cached; download "
            "it before rerunning Submission Preflight",
            warnings,
        )
    except OSError as error:
        raise ToolkitError(
            f"Could not locate the cached Question Set at {question_set_path}"
        ) from error
    question_set = _read_json_object(question_set_path, "Question Set")

    filename_errors = _filename_errors(
        forecast_set_path.name,
        forecast_set["organization"],
        question_set,
    )
    if filename_errors:
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            filename_errors,
            warnings,
        )

    compatibility_errors = _complete_compatibility_errors(
        forecast_set,
        question_set,
        question_set_name,
    )
    if compatibility_errors:
        return _write_failure_result(
            artifact_path,
            forecast_set_path,
            compatibility_errors,
            warnings,
        )

    status = ValidationStatus.PASS_WITH_WARNINGS if warnings else ValidationStatus.PASS
    report = (
        "# ForecastBench Submission Preflight\n\n"
        f"Status: {status}\n\n"
        f"Forecast Set: {forecast_set_path}\n\n"
        f"Question Set: {question_set_path}\n"
    )
    report += _render_findings("Warnings", warnings)
    _write_validation_artifact(artifact_path, report)
    return ValidationResult(status, artifact_path)


def _read_forecast_set(path: Path) -> dict[str, Any]:
    try:
        content = path.read_bytes()
    except FileNotFoundError as error:
        raise _ForecastSetIncompatibility(
            f"The Forecast Set does not exist at {path}"
        ) from error
    except OSError as error:
        raise ToolkitError(f"Could not read the Forecast Set at {path}") from error
    try:
        document = json.loads(
            content,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_standard_numeric_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _ForecastSetIncompatibility(
            "The Forecast Set contains malformed JSON"
        ) from error
    if not isinstance(document, dict):
        raise _ForecastSetIncompatibility("The Forecast Set must be a JSON object")
    return document


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    document: dict[str, Any] = {}
    for key, value in pairs:
        if key in document:
            raise _ForecastSetIncompatibility(
                f"The Forecast Set contains duplicate object key {key!r}"
            )
        document[key] = value
    return document


def _reject_non_standard_numeric_constant(value: str) -> Any:
    raise _ForecastSetIncompatibility(
        f"The Forecast Set contains non-standard numeric constant {value!r}"
    )


def _top_level_field_errors(forecast_set: dict[str, Any]) -> list[str]:
    errors = [
        f"The required top-level field {field!r} is missing"
        for field in _REQUIRED_TOP_LEVEL_FIELDS
        if field not in forecast_set
    ]
    for field in ("organization", "model", "model_organization", "question_set"):
        if field in forecast_set and (
            type(forecast_set[field]) is not str or forecast_set[field] == ""
        ):
            errors.append(f"The top-level field {field!r} must be a non-empty string")
    if "forecasts" in forecast_set and type(forecast_set["forecasts"]) is not list:
        errors.append("The top-level field 'forecasts' must be an array")
    return errors


def _forecast_field_errors(forecasts: list[Any]) -> list[str]:
    errors: list[str] = []
    for row_number, forecast in enumerate(forecasts, start=1):
        if type(forecast) is not dict:
            errors.append(f"Forecast row {row_number} must be an object")
            continue
        errors.extend(
            f"Forecast row {row_number} required field {field!r} is missing"
            for field in _REQUIRED_FORECAST_FIELDS
            if field not in forecast
        )
        for field in ("id", "source"):
            if field in forecast and (
                type(forecast[field]) is not str or forecast[field] == ""
            ):
                errors.append(
                    f"Forecast row {row_number} field {field!r} must be a non-empty "
                    "string"
                )
        if "resolution_date" in forecast:
            resolution_date = forecast["resolution_date"]
            if resolution_date is not None and type(resolution_date) is not str:
                errors.append(
                    f"Forecast row {row_number} field 'resolution_date' must be a "
                    "string or null"
                )
        if "forecast" in forecast:
            probability = forecast["forecast"]
            if not _is_valid_probability(probability):
                errors.append(
                    f"Forecast row {row_number} field 'forecast' must be a finite "
                    "JSON number in [0,1]"
                )
        if "reasoning" in forecast:
            reasoning = forecast["reasoning"]
            if reasoning is not None and type(reasoning) is not str:
                errors.append(
                    f"Forecast row {row_number} optional field 'reasoning' must be "
                    "a string or null"
                )
    return errors


def _is_valid_probability(value: Any) -> bool:
    if type(value) is int:
        return 0 <= value <= 1
    if type(value) is float:
        return math.isfinite(value) and 0 <= value <= 1
    return False


def _unknown_field_warnings(forecast_set: dict[str, Any]) -> list[str]:
    warnings = [
        f"Unknown top-level field {field!r}"
        for field in sorted(forecast_set.keys() - _KNOWN_TOP_LEVEL_FIELDS)
    ]
    forecasts = forecast_set.get("forecasts")
    if not isinstance(forecasts, list):
        return warnings
    for row_number, forecast in enumerate(forecasts, start=1):
        if not isinstance(forecast, dict):
            continue
        warnings.extend(
            f"Forecast row {row_number} has unknown field {field!r}"
            for field in sorted(forecast.keys() - _KNOWN_FORECAST_FIELDS)
        )
    return warnings


def _filename_errors(
    filename: str,
    organization: str,
    question_set: dict[str, Any],
) -> list[str]:
    match = _FORECAST_SET_FILENAME.fullmatch(filename)
    if match is None:
        return [
            "The Forecast Set filename must exactly follow "
            "<forecast_due_date>.<organization_slug>.<N>.json"
        ]

    forecast_due_date = question_set.get("forecast_due_date")
    if not isinstance(forecast_due_date, str) or forecast_due_date == "":
        raise ToolkitError(
            "The cached Question Set has invalid forecast due date metadata"
        )

    errors: list[str] = []
    filename_date = match.group("date")
    if filename_date != forecast_due_date:
        errors.append(
            f"Filename date {filename_date!r} must match Question Set forecast due "
            f"date {forecast_due_date!r}"
        )

    filename_slug = match.group("slug")
    expected_slug = _organization_slug(organization)
    if filename_slug != expected_slug:
        errors.append(
            f"Filename Organization Slug {filename_slug!r} must match "
            f"{expected_slug!r} derived from organization"
        )

    submission_number = match.group("submission")
    if submission_number not in {"1", "2", "3"}:
        errors.append(
            f"Filename submission number {submission_number!r} must be 1, 2, or 3"
        )
    return errors


def _organization_slug(organization: str) -> str:
    characters: list[str] = []
    in_separator_run = False
    for character in organization.lower():
        if character.isalnum() or character == "-":
            characters.append(character)
            in_separator_run = False
        elif not in_separator_run:
            characters.append("_")
            in_separator_run = True
    return "".join(characters).strip("_")


def _write_failure_result(
    artifact_path: Path,
    forecast_set_path: Path,
    error_messages: str | list[str],
    warnings: list[str] | None = None,
) -> ValidationResult:
    if isinstance(error_messages, str):
        error_messages = [error_messages]
    report = (
        "# ForecastBench Submission Preflight\n\n"
        "Status: FAIL\n\n"
        f"Forecast Set: {forecast_set_path}\n"
    )
    report += _render_findings("Errors", error_messages)
    report += _render_findings("Warnings", warnings or [])
    _write_validation_artifact(artifact_path, report)
    return ValidationResult(ValidationStatus.FAIL, artifact_path)


def _render_findings(heading: str, messages: list[str]) -> str:
    if not messages:
        return ""
    rendered_messages = "".join(f"- {message}\n" for message in messages)
    return f"\n## {heading}\n\n{rendered_messages}"


def _write_validation_artifact(artifact_path: Path, report: str) -> None:
    try:
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_text(report, encoding="utf-8")
    except OSError as error:
        raise ToolkitError(
            f"Could not write the Validation Artifact at {artifact_path}"
        ) from error


def _read_json_object(path: Path, description: str) -> dict[str, Any]:
    try:
        document = json.loads(path.read_bytes())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ToolkitError(f"Could not read the {description} at {path}") from error
    if not isinstance(document, dict):
        raise ToolkitError(f"The {description} must be a JSON object")
    return document


def _complete_compatibility_errors(
    forecast_set: dict[str, Any],
    question_set: dict[str, Any],
    question_set_name: str,
) -> list[str]:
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
        return [
            "The Forecast Set is not complete and compatible with the referenced "
            "Question Set"
        ]
    return []
