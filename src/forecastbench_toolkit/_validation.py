from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import version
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
class _QuestionIdentity:
    source: str
    identifier: str


@dataclass(frozen=True, slots=True)
class _ForecastIdentity:
    question: _QuestionIdentity
    resolution_date: str | None

    @property
    def rendered_resolution_date(self) -> str:
        return "null" if self.resolution_date is None else repr(self.resolution_date)


@dataclass(frozen=True, slots=True)
class _ForecastRow:
    row_number: int
    identity: _ForecastIdentity
    counts_toward_coverage: bool


@dataclass(frozen=True, slots=True)
class _Coverage:
    covered: int
    expected: int

    @property
    def percentage(self) -> float:
        return 100.0 if self.expected == 0 else self.covered / self.expected * 100

    @property
    def is_below_threshold(self) -> bool:
        return self.expected > 0 and self.covered * 100 < self.expected * 95


@dataclass(frozen=True, slots=True)
class _CompatibilityResult:
    errors: list[str]
    warnings: list[str]
    market: _Coverage
    dataset: _Coverage
    coverage_available: bool = True


class _CheckStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIPPED = "SKIPPED"


@dataclass(frozen=True, slots=True)
class _CheckResult:
    status: _CheckStatus
    reason: str | None = None


_PASSED_CHECK = _CheckResult(_CheckStatus.PASS)
_FAILED_CHECK = _CheckResult(_CheckStatus.FAIL)


@dataclass(slots=True)
class _ArtifactState:
    artifact_path: Path
    forecast_set_path: Path
    header: _CheckResult
    filename: _CheckResult
    forecast_rows: _CheckResult
    compatibility: _CheckResult
    forecast_set_sha256: str | None = None
    question_set_path: Path | None = None
    question_set_sha256: str | None = None
    coverage: _CompatibilityResult | None = None
    coverage_skipped_reason: str = "Question Set compatibility was not run"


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
    artifact = _ArtifactState(
        artifact_path=artifact_path,
        forecast_set_path=forecast_set_path,
        header=_skipped_check("Forecast Set was unavailable"),
        filename=_skipped_check("Forecast Set header was unavailable"),
        forecast_rows=_skipped_check("Forecast Set header was unavailable"),
        compatibility=_skipped_check("Question Set was unavailable"),
    )
    try:
        forecast_set_content = _read_forecast_set_content(forecast_set_path)
    except _ForecastSetIncompatibility as error:
        return _write_validation_result(
            artifact, ValidationStatus.FAIL, [str(error)], []
        )

    artifact.forecast_set_sha256 = _sha256(forecast_set_content)
    try:
        forecast_set = _parse_forecast_set(forecast_set_content)
    except _ForecastSetIncompatibility as error:
        artifact.header = _skipped_check("Forecast Set JSON could not be parsed")
        return _write_validation_result(
            artifact, ValidationStatus.FAIL, [str(error)], []
        )

    question_set_name = forecast_set.get("question_set")
    question_set_path = (
        _question_set_path(workspace, question_set_name)
        if type(question_set_name) is str
        else None
    )
    question_set_content: bytes | None = None
    if question_set_path is not None:
        artifact.question_set_path = question_set_path
        artifact.filename = _skipped_check("Question Set was unavailable")
        question_set_content = _read_question_set_content(question_set_path)
        if question_set_content is not None:
            artifact.question_set_sha256 = _sha256(question_set_content)

    warnings = _unknown_field_warnings(forecast_set)
    top_level_errors = _top_level_field_errors(forecast_set)
    if top_level_errors:
        artifact.header = _FAILED_CHECK
        artifact.filename = _skipped_check("Forecast Set header failed")
        artifact.forecast_rows = _skipped_check("Forecast Set header failed")
        artifact.compatibility = _skipped_check("Forecast Set header failed")
        artifact.coverage_skipped_reason = "Forecast Set header failed"
        return _write_validation_result(
            artifact,
            ValidationStatus.FAIL,
            top_level_errors,
            warnings,
        )
    artifact.header = _PASSED_CHECK

    forecast_errors, forecast_rows = _forecast_field_errors(forecast_set["forecasts"])
    artifact.forecast_rows = _FAILED_CHECK if forecast_errors else _PASSED_CHECK

    if type(question_set_name) is not str or question_set_path is None:
        artifact.header = _FAILED_CHECK
        return _write_validation_result(
            artifact,
            ValidationStatus.FAIL,
            [
                *forecast_errors,
                "The Forecast Set must name a cached Question Set filename",
            ],
            warnings,
        )
    if question_set_content is None:
        return _write_validation_result(
            artifact,
            ValidationStatus.FAIL,
            [
                *forecast_errors,
                (
                    f"The exact Question Set {question_set_name!r} is not cached; "
                    "download it before rerunning Submission Preflight"
                ),
            ],
            warnings,
        )
    question_set = _parse_json_object(
        question_set_content, question_set_path, "Question Set"
    )

    filename_errors = _filename_errors(
        forecast_set_path.name,
        forecast_set["organization"],
        question_set,
    )
    artifact.filename = _FAILED_CHECK if filename_errors else _PASSED_CHECK
    compatibility = _compatibility_result(
        forecast_rows,
        question_set,
        question_set_name,
    )
    artifact.compatibility = _FAILED_CHECK if compatibility.errors else _PASSED_CHECK
    artifact.coverage = compatibility
    if not compatibility.coverage_available:
        artifact.coverage_skipped_reason = (
            "Question Set format does not support Coverage"
        )
    warnings.extend(compatibility.warnings)
    errors = [*forecast_errors, *filename_errors, *compatibility.errors]
    status = (
        ValidationStatus.FAIL
        if errors
        else ValidationStatus.PASS_WITH_WARNINGS
        if warnings
        else ValidationStatus.PASS
    )
    return _write_validation_result(artifact, status, errors, warnings)


def _read_forecast_set_content(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except FileNotFoundError as error:
        raise _ForecastSetIncompatibility(
            f"The Forecast Set does not exist at {path}"
        ) from error
    except OSError as error:
        raise ToolkitError(f"Could not read the Forecast Set at {path}") from error


def _parse_forecast_set(content: bytes) -> dict[str, Any]:
    try:
        document = json.loads(
            content,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_standard_numeric_constant,
        )
    except _ForecastSetIncompatibility:
        raise
    # ValueError covers JSONDecodeError, UnicodeDecodeError, and an integer of
    # more than 4300 digits.
    except (ValueError, RecursionError) as error:
        raise _ForecastSetIncompatibility(
            "The Forecast Set contains malformed JSON"
        ) from error
    if not isinstance(document, dict):
        raise _ForecastSetIncompatibility("The Forecast Set must be a JSON object")
    return document


def _question_set_path(workspace: Path, question_set_name: str) -> Path | None:
    question_set_component = Path(question_set_name)
    if (
        question_set_name in {"", ".", ".."}
        or question_set_component.name != question_set_name
    ):
        return None
    question_set_store = workspace / _QUESTION_SET_STORE
    question_set_path = question_set_store / question_set_component
    try:
        contained_in_store = question_set_path.resolve().is_relative_to(
            question_set_store.resolve()
        )
    except (OSError, RuntimeError) as error:
        raise ToolkitError(
            f"Could not locate the cached Question Set at {question_set_path}"
        ) from error
    return question_set_path if contained_in_store else None


def _read_question_set_content(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise ToolkitError(f"Could not read the Question Set at {path}") from error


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


def _forecast_field_errors(
    forecasts: list[Any],
) -> tuple[list[str], list[_ForecastRow]]:
    errors: list[str] = []
    forecast_rows: list[_ForecastRow] = []
    for row_number, forecast in enumerate(forecasts, start=1):
        if type(forecast) is not dict:
            errors.append(f"Forecast row {row_number} must be an object")
            continue
        error_count = len(errors)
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
        source = forecast.get("source")
        identifier = forecast.get("id")
        resolution_date = forecast.get("resolution_date")
        if (
            type(source) is str
            and source != ""
            and type(identifier) is str
            and identifier != ""
            and "resolution_date" in forecast
            and (resolution_date is None or type(resolution_date) is str)
        ):
            forecast_rows.append(
                _ForecastRow(
                    row_number=row_number,
                    identity=_ForecastIdentity(
                        question=_QuestionIdentity(source, identifier),
                        resolution_date=resolution_date,
                    ),
                    counts_toward_coverage=len(errors) == error_count,
                )
            )
    return errors, forecast_rows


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
            (
                "The Forecast Set filename must exactly follow "
                "<forecast_due_date>.<organization_slug>.<N>.json"
            )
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


def _skipped_check(reason: str) -> _CheckResult:
    return _CheckResult(_CheckStatus.SKIPPED, reason)


def _write_validation_result(
    artifact: _ArtifactState,
    status: ValidationStatus,
    errors: list[str],
    warnings: list[str],
) -> ValidationResult:
    question_set_path = (
        str(artifact.question_set_path)
        if artifact.question_set_path is not None
        else "unavailable"
    )
    report = (
        "# ForecastBench Submission Preflight\n\n"
        f"Status: {status}\n"
        f"Toolkit Version: {version('forecastbench-toolkit')}\n\n"
        "## Inputs\n\n"
        f"- Forecast Set Path: {artifact.forecast_set_path}\n"
        f"- Forecast Set SHA-256: {_render_hash(artifact.forecast_set_sha256)}\n"
        f"- Question Set Path: {question_set_path}\n"
        f"- Question Set SHA-256: {_render_hash(artifact.question_set_sha256)}\n\n"
        "## Checks\n\n"
        f"- Header: {_render_check(artifact.header)}\n"
        f"- Filename: {_render_check(artifact.filename)}\n"
        f"- Forecast rows: {_render_check(artifact.forecast_rows)}\n"
        "- Question Set compatibility: "
        f"{_render_check(artifact.compatibility)}\n"
    )
    report += _render_coverage(
        artifact.coverage,
        artifact.coverage_skipped_reason,
    )
    report += _render_findings("Errors", errors)
    report += _render_findings("Warnings", warnings)
    _write_validation_artifact(artifact.artifact_path, report)
    return ValidationResult(status, artifact.artifact_path)


def _render_hash(digest: str | None) -> str:
    return "unavailable" if digest is None else f"`{digest}`"


def _render_check(check: _CheckResult) -> str:
    if check.reason is None:
        return check.status
    return f"{check.status} — {check.reason}"


def _render_findings(heading: str, messages: list[str]) -> str:
    if not messages:
        return f"\n## {heading}\n\n- None.\n"
    rendered_messages = "".join(f"- {message}\n" for message in messages)
    return f"\n## {heading}\n\n{rendered_messages}"


def _render_coverage(
    compatibility: _CompatibilityResult | None,
    skipped_reason: str,
) -> str:
    if compatibility is None or not compatibility.coverage_available:
        return (
            "\n## Coverage\n\n"
            f"- Market Questions: SKIPPED — {skipped_reason}\n"
            f"- Dataset Questions: SKIPPED — {skipped_reason}\n"
        )
    return (
        "\n## Coverage\n\n"
        f"- Market Questions: {compatibility.market.covered}/"
        f"{compatibility.market.expected} ({compatibility.market.percentage:.2f}%)\n"
        f"- Dataset Questions: {compatibility.dataset.covered}/"
        f"{compatibility.dataset.expected} ({compatibility.dataset.percentage:.2f}%)\n"
    )


def _write_validation_artifact(artifact_path: Path, report: str) -> None:
    temporary_path: Path | None = None
    try:
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=artifact_path.parent,
            prefix=f".{artifact_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(report.encode("utf-8"))
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, artifact_path)
        temporary_path = None
    except (OSError, UnicodeError) as error:
        raise ToolkitError(
            f"Could not write the Validation Artifact at {artifact_path}"
        ) from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _parse_json_object(
    content: bytes,
    path: Path,
    description: str,
) -> dict[str, Any]:
    try:
        document = json.loads(content)
    except (ValueError, RecursionError) as error:
        raise ToolkitError(f"Could not read the {description} at {path}") from error
    if not isinstance(document, dict):
        raise ToolkitError(f"The {description} must be a JSON object")
    return document


def _compatibility_result(
    forecasts: list[_ForecastRow],
    question_set: dict[str, Any],
    question_set_name: str,
) -> _CompatibilityResult:
    if question_set.get("question_set") != question_set_name:
        raise ToolkitError(
            "The cached Question Set identity does not match its filename"
        )

    expected = Counter[_ForecastIdentity]()
    questions = question_set.get("questions")
    if not isinstance(questions, list):
        raise ToolkitError("The cached Question Set has invalid questions metadata")
    for question_number, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            raise ToolkitError("The cached Question Set contains an invalid question")
        identifier = question.get("id")
        source = question.get("source")
        resolution_dates = question.get("resolution_dates")
        if isinstance(identifier, list):
            return _CompatibilityResult(
                errors=[
                    (
                        f"Question Set question {question_number} uses an unsupported "
                        "legacy combination identifier; current Forecast identities "
                        "require string ids"
                    )
                ],
                warnings=[],
                market=_Coverage(covered=0, expected=0),
                dataset=_Coverage(covered=0, expected=0),
                coverage_available=False,
            )
        if type(identifier) is not str or type(source) is not str:
            raise ToolkitError(
                "The cached Question Set contains invalid question identity metadata"
            )
        if resolution_dates == "N/A":
            expected[
                _ForecastIdentity(_QuestionIdentity(source, identifier), None)
            ] += 1
        elif isinstance(resolution_dates, list):
            for resolution_date in resolution_dates:
                if type(resolution_date) is not str:
                    raise ToolkitError(
                        "The cached Question Set has invalid resolution dates"
                    )
                expected[
                    _ForecastIdentity(
                        _QuestionIdentity(source, identifier), resolution_date
                    )
                ] += 1
        else:
            raise ToolkitError("The cached Question Set has invalid resolution dates")

    coverage_eligible = Counter[_ForecastIdentity]()
    expected_questions = {identity.question for identity in expected}
    market_questions = {
        identity.question for identity in expected if identity.resolution_date is None
    }
    dataset_questions = {
        identity.question
        for identity in expected
        if identity.resolution_date is not None
    }
    errors: list[str] = []
    rows_by_identity: dict[_ForecastIdentity, list[int]] = {}
    for forecast in forecasts:
        identity = forecast.identity
        if forecast.counts_toward_coverage:
            coverage_eligible[identity] += 1
        rows_by_identity.setdefault(identity, []).append(forecast.row_number)
        if identity.question not in expected_questions:
            errors.append(
                f"Forecast row {forecast.row_number} has unknown identity source "
                f"{identity.question.source!r} and id {identity.question.identifier!r} "
                f"[pointer: row {forecast.row_number}; fields 'source', 'id', "
                "'resolution_date']"
            )
        elif identity in expected:
            continue
        elif (
            identity.resolution_date is not None
            and identity.question in market_questions
            and identity.question not in dataset_questions
        ):
            errors.append(
                f"Forecast row {forecast.row_number} field 'resolution_date' must be "
                f"null for Market Question source {identity.question.source!r} and id "
                f"{identity.question.identifier!r}; found "
                f"{identity.rendered_resolution_date}"
            )
        else:
            requested_dates = ", ".join(
                repr(expected_identity.resolution_date)
                for expected_identity in expected
                if expected_identity.question == identity.question
                and expected_identity.resolution_date is not None
            )
            errors.append(
                f"Forecast row {forecast.row_number} field 'resolution_date' must be "
                f"one of {requested_dates} for Dataset Question source "
                f"{identity.question.source!r} and id "
                f"{identity.question.identifier!r}; found "
                f"{identity.rendered_resolution_date}"
            )

    for identity, row_numbers in rows_by_identity.items():
        if identity not in expected or len(row_numbers) == 1:
            continue
        rendered_rows = ", ".join(str(row_number) for row_number in row_numbers)
        errors.append(
            f"Forecast rows {rendered_rows} duplicate expected identity source "
            f"{identity.question.source!r}, id {identity.question.identifier!r}, "
            f"resolution_date {identity.rendered_resolution_date} "
            f"[pointer: rows {rendered_rows}; fields 'source', 'id', "
            "'resolution_date']"
        )

    matched = expected & coverage_eligible
    market_expected = sum(
        count
        for identity, count in expected.items()
        if identity.resolution_date is None
    )
    market_covered = sum(
        count for identity, count in matched.items() if identity.resolution_date is None
    )
    market_coverage = _Coverage(covered=market_covered, expected=market_expected)
    dataset_coverage = _Coverage(
        covered=matched.total() - market_covered,
        expected=expected.total() - market_expected,
    )
    for category, coverage in (
        ("Market Question", market_coverage),
        ("Dataset Question", dataset_coverage),
    ):
        if coverage.is_below_threshold:
            errors.append(
                f"{category} Coverage is {coverage.percentage:.2f}% "
                f"({coverage.covered}/{coverage.expected}), below required 95%"
            )

    warnings: list[str] = []
    for identity in (expected - coverage_eligible).elements():
        category = (
            "Market Question"
            if identity.resolution_date is None
            else "Dataset Question"
        )
        warnings.append(
            f"Missing {category} Forecast for source {identity.question.source!r}, id "
            f"{identity.question.identifier!r}, resolution_date "
            f"{identity.rendered_resolution_date} [pointer: row missing; fields "
            "'source', 'id', 'resolution_date']"
        )

    return _CompatibilityResult(
        errors=errors,
        warnings=warnings,
        market=market_coverage,
        dataset=dataset_coverage,
    )
