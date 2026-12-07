from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

import forecastbench_toolkit

QUESTION_SET = {
    "forecast_due_date": "2026-07-19",
    "question_set": "2026-07-19-llm.json",
    "questions": [
        {
            "id": "market-1",
            "source": "manifold",
            "resolution_dates": "N/A",
        },
        {
            "id": "DATA",
            "source": "yfinance",
            "resolution_dates": ["2026-07-26", "2026-08-18"],
        },
    ],
}

FORECAST_SET: dict[str, Any] = {
    "organization": "ACME, Inc.",
    "model": "Example Model",
    "model_organization": "Example Lab",
    "question_set": "2026-07-19-llm.json",
    "forecasts": [
        {
            "id": "market-1",
            "source": "manifold",
            "forecast": 0.4,
            "resolution_date": None,
        },
        {
            "id": "DATA",
            "source": "yfinance",
            "forecast": 0.6,
            "resolution_date": "2026-07-26",
        },
        {
            "id": "DATA",
            "source": "yfinance",
            "forecast": 0.7,
            "resolution_date": "2026-08-18",
            "reasoning": "Multiple requested dates are separate Forecasts.",
        },
    ],
}


def _cache_question_set(
    tmp_path: Path,
    question_set: dict[str, Any] = QUESTION_SET,
) -> Path:
    question_set_path = (
        tmp_path
        / ".forecastbench"
        / "datasets"
        / "question_sets"
        / "2026-07-19-llm.json"
    )
    question_set_path.parent.mkdir(parents=True)
    question_set_path.write_text(json.dumps(question_set), encoding="utf-8")
    return question_set_path


def _validate_forecasts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    forecasts: list[Any],
    question_set: dict[str, Any] = QUESTION_SET,
) -> forecastbench_toolkit.ValidationResult:
    _cache_question_set(tmp_path, question_set)
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"forecasts": forecasts}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    return forecastbench_toolkit.validate(forecast_set_path)


def test_validates_complete_forecast_set_against_exact_cached_question_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    question_set_path = _cache_question_set(tmp_path)
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(FORECAST_SET), encoding="utf-8")
    original_forecast = forecast_set_path.read_bytes()
    original_question_set = question_set_path.read_bytes()
    original_forecast_mtime = forecast_set_path.stat().st_mtime_ns
    original_question_set_mtime = question_set_path.stat().st_mtime_ns
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    artifact_path = (
        tmp_path
        / ".forecastbench"
        / "validation"
        / "2026-07-19.acme_inc.1.validation.md"
    )
    assert result == forecastbench_toolkit.ValidationResult(
        status=forecastbench_toolkit.ValidationStatus.PASS,
        artifact_path=artifact_path,
    )
    assert artifact_path.read_text(encoding="utf-8") == (
        "# ForecastBench Submission Preflight\n\n"
        "Status: PASS\n"
        "Toolkit Version: 0.1.0\n\n"
        "## Inputs\n\n"
        f"- Forecast Set Path: {forecast_set_path}\n"
        f"- Forecast Set SHA-256: `{hashlib.sha256(original_forecast).hexdigest()}`\n"
        f"- Question Set Path: {question_set_path}\n"
        f"- Question Set SHA-256: `{hashlib.sha256(original_question_set).hexdigest()}`\n\n"
        "## Checks\n\n"
        "- Header: PASS\n"
        "- Filename: PASS\n"
        "- Forecast rows: PASS\n"
        "- Question Set compatibility: PASS\n\n"
        "## Coverage\n\n"
        "- Market Questions: 1/1 (100.00%)\n"
        "- Dataset Questions: 2/2 (100.00%)\n\n"
        "## Errors\n\n"
        "- None.\n\n"
        "## Warnings\n\n"
        "- None.\n"
    )
    assert "Multiple requested dates are separate Forecasts." not in (
        artifact_path.read_text(encoding="utf-8")
    )
    assert forecast_set_path.read_bytes() == original_forecast
    assert question_set_path.read_bytes() == original_question_set
    assert forecast_set_path.stat().st_mtime_ns == original_forecast_mtime
    assert question_set_path.stat().st_mtime_ns == original_question_set_mtime
    assert [status.value for status in forecastbench_toolkit.ValidationStatus] == [
        "PASS",
        "PASS_WITH_WARNINGS",
        "FAIL",
    ]


def test_does_not_use_question_set_outside_current_forecast_workspace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    external_question_set_path = tmp_path / "external-question-set.json"
    external_question_set = QUESTION_SET | {
        "question_set": str(external_question_set_path)
    }
    external_question_set_path.write_text(
        json.dumps(external_question_set), encoding="utf-8"
    )
    forecast_set_path = workspace / "2026-07-19.acme_inc.1.json"
    forecast_set = FORECAST_SET | {"question_set": str(external_question_set_path)}
    forecast_set_path.write_text(json.dumps(forecast_set), encoding="utf-8")
    monkeypatch.chdir(workspace)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert (
        "Forecast Set must name a cached Question Set filename"
        in result.artifact_path.read_text(encoding="utf-8")
    )


UNREADABLE_JSON = [
    pytest.param(b'{"organization": "ACME, Inc.",', id="truncated"),
    pytest.param(
        b'{"organization": ' + b"1" * 5000 + b"}",
        id="5000-digit-integer",
        marks=pytest.mark.xfail(strict=True, raises=ValueError),
    ),
    pytest.param(
        b'{"forecasts": ' + b"[" * 100000 + b"]" * 100000 + b"}",
        id="deeply-nested",
        marks=pytest.mark.xfail(strict=True, raises=RecursionError),
    ),
]


@pytest.mark.parametrize("malformed_content", UNREADABLE_JSON)
def test_malformed_forecast_set_returns_fail_artifact_without_rewriting_input(
    malformed_content: bytes,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_bytes(malformed_content)
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert result.artifact_path == (
        tmp_path
        / ".forecastbench"
        / "validation"
        / "2026-07-19.acme_inc.1.validation.md"
    )
    report = result.artifact_path.read_text(encoding="utf-8")
    assert f"- Forecast Set Path: {forecast_set_path}" in report
    assert (
        f"- Forecast Set SHA-256: `{hashlib.sha256(malformed_content).hexdigest()}`"
        in report
    )
    assert "- Question Set Path: unavailable" in report
    assert "- Question Set SHA-256: unavailable" in report
    assert "- Header: SKIPPED — Forecast Set JSON could not be parsed" in report
    assert "- Filename: SKIPPED — Forecast Set header was unavailable" in report
    assert "- Forecast rows: SKIPPED — Forecast Set header was unavailable" in report
    assert (
        "- Question Set compatibility: SKIPPED — Question Set was unavailable" in report
    )
    assert (
        "- Market Questions: SKIPPED — Question Set compatibility was not run" in report
    )
    assert (
        "- Dataset Questions: SKIPPED — Question Set compatibility was not run"
        in report
    )
    assert "## Errors\n\n- The Forecast Set contains malformed JSON" in report
    assert "## Warnings\n\n- None." in report
    assert forecast_set_path.read_bytes() == malformed_content


@pytest.mark.parametrize("document", [None, [], "Forecast Set"])
def test_forecast_set_document_must_be_a_json_object(
    document: object,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert "Forecast Set must be a JSON object" in result.artifact_path.read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize(
    ("content", "expected_finding"),
    [
        (
            b'{"organization": "first", "organization": "second"}',
            "duplicate object key 'organization'",
        ),
        (b'{"forecast": NaN}', "non-standard numeric constant 'NaN'"),
        (b'{"forecast": Infinity}', "non-standard numeric constant 'Infinity'"),
        (b'{"forecast": -Infinity}', "non-standard numeric constant '-Infinity'"),
    ],
)
def test_strict_json_findings_are_reported_without_changing_forecast_set(
    content: bytes,
    expected_finding: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_bytes(content)
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert expected_finding in result.artifact_path.read_text(encoding="utf-8")
    assert forecast_set_path.read_bytes() == content


def test_missing_required_top_level_fields_are_reported_together(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    for field in (
        "organization",
        "model",
        "model_organization",
        "question_set",
        "forecasts",
    ):
        assert f"required top-level field '{field}' is missing" in report


def test_available_question_set_identity_is_reported_when_header_check_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    question_set_path = _cache_question_set(tmp_path)
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    incomplete_forecast_set = {
        field: value for field, value in FORECAST_SET.items() if field != "model"
    }
    forecast_set_path.write_text(
        json.dumps(incomplete_forecast_set),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert f"- Question Set Path: {question_set_path}" in report
    assert (
        f"- Question Set SHA-256: `{hashlib.sha256(question_set_path.read_bytes()).hexdigest()}`"
        in report
    )
    assert "- Header: FAIL" in report
    assert "- Filename: SKIPPED — Forecast Set header failed" in report
    assert "required top-level field 'model' is missing" in report


@pytest.mark.parametrize(
    ("field", "value", "expected_finding"),
    [
        ("organization", 9, "field 'organization' must be a non-empty string"),
        ("organization", "", "field 'organization' must be a non-empty string"),
        ("model", None, "field 'model' must be a non-empty string"),
        ("model", "", "field 'model' must be a non-empty string"),
        (
            "model_organization",
            [],
            "field 'model_organization' must be a non-empty string",
        ),
        (
            "model_organization",
            "",
            "field 'model_organization' must be a non-empty string",
        ),
        ("question_set", True, "field 'question_set' must be a non-empty string"),
        ("question_set", "", "field 'question_set' must be a non-empty string"),
        ("forecasts", {}, "field 'forecasts' must be an array"),
    ],
)
def test_top_level_fields_require_exact_types_without_coercion(
    field: str,
    value: object,
    expected_finding: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {field: value}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert expected_finding in result.artifact_path.read_text(encoding="utf-8")


def test_forecast_rows_are_objects_with_all_required_fields(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"forecasts": [None, {}]}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert "Forecast row 1 must be an object" in report
    for field in ("id", "source", "forecast", "resolution_date"):
        assert f"Forecast row 2 required field '{field}' is missing" in report


@pytest.mark.parametrize(
    "probability",
    [True, False, "0.4", None, [], -0.01, 1.01, 10**400],
)
def test_probabilities_require_exact_json_numbers_in_the_closed_unit_interval(
    probability: object,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    invalid_forecast = FORECAST_SET["forecasts"][0] | {"forecast": probability}
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"forecasts": [invalid_forecast]}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert (
        "Forecast row 1 field 'forecast' must be a finite JSON number in [0,1]"
        in result.artifact_path.read_text(encoding="utf-8")
    )


def test_overflowing_standard_json_number_is_not_a_finite_probability(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    content = json.dumps(FORECAST_SET | {"forecasts": [FORECAST_SET["forecasts"][0]]})
    content = content.replace('"forecast": 0.4', '"forecast": 1e400')
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert (
        "field 'forecast' must be a finite JSON number in [0,1]"
        in result.artifact_path.read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("reasoning", [True, 0, [], {}])
def test_reasoning_accepts_only_strings_or_null(
    reasoning: object,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    invalid_forecast = FORECAST_SET["forecasts"][0] | {"reasoning": reasoning}
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"forecasts": [invalid_forecast]}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert (
        "Forecast row 1 optional field 'reasoning' must be a string or null"
        in result.artifact_path.read_text(encoding="utf-8")
    )


def test_probability_boundaries_and_all_reasoning_forms_are_accepted(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _cache_question_set(tmp_path)
    forecasts = [dict(forecast) for forecast in FORECAST_SET["forecasts"]]
    forecasts[0]["forecast"] = 0
    forecasts[0]["reasoning"] = None
    forecasts[1]["forecast"] = 1
    forecasts[2]["forecast"] = 0.5
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"forecasts": forecasts}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.PASS


@pytest.mark.parametrize(
    ("field", "value", "expected_finding"),
    [
        ("id", 1, "field 'id' must be a non-empty string"),
        ("id", "", "field 'id' must be a non-empty string"),
        ("source", True, "field 'source' must be a non-empty string"),
        ("source", "", "field 'source' must be a non-empty string"),
        (
            "resolution_date",
            20260719,
            "field 'resolution_date' must be a string or null",
        ),
    ],
)
def test_forecast_identity_fields_are_not_coerced(
    field: str,
    value: object,
    expected_finding: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    invalid_forecast = FORECAST_SET["forecasts"][0] | {field: value}
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"forecasts": [invalid_forecast]}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert expected_finding in result.artifact_path.read_text(encoding="utf-8")


def test_unknown_forecast_identity_returns_row_specific_fail_finding(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [dict(forecast) for forecast in FORECAST_SET["forecasts"]]
    forecasts[0]["source"] = "Manifold"
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    report = result.artifact_path.read_text(encoding="utf-8")
    assert (
        "Forecast row 1 has unknown identity source 'Manifold' and id 'market-1'"
        in report
    )
    assert "Market Questions: 0/1 (0.00%)" in report
    assert "Dataset Questions: 2/2 (100.00%)" in report


def test_market_question_requires_null_resolution_date(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [dict(forecast) for forecast in FORECAST_SET["forecasts"]]
    forecasts[0]["resolution_date"] = "2026-07-26"
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    report = result.artifact_path.read_text(encoding="utf-8")
    assert (
        "Forecast row 1 field 'resolution_date' must be null for Market Question "
        "source 'manifold' and id 'market-1'; found '2026-07-26'" in report
    )
    assert "Market Questions: 0/1 (0.00%)" in report
    assert "Dataset Questions: 2/2 (100.00%)" in report
    assert "Missing Market Question Forecast" in report


def test_dataset_question_requires_exact_requested_resolution_date(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [dict(forecast) for forecast in FORECAST_SET["forecasts"]]
    forecasts[1]["resolution_date"] = "2026-07-27"
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    report = result.artifact_path.read_text(encoding="utf-8")
    assert (
        "Forecast row 2 field 'resolution_date' must be one of '2026-07-26', "
        "'2026-08-18' for Dataset Question source 'yfinance' and id 'DATA'; "
        "found '2026-07-27'" in report
    )
    assert "Market Questions: 1/1 (100.00%)" in report
    assert "Dataset Questions: 1/2 (50.00%)" in report
    assert "Missing Dataset Question Forecast" in report


def test_duplicate_expected_forecast_identity_is_an_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [dict(forecast) for forecast in FORECAST_SET["forecasts"]]
    forecasts.append(dict(forecasts[0]) | {"forecast": 0.8})
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    report = result.artifact_path.read_text(encoding="utf-8")
    assert (
        "Forecast rows 1, 4 duplicate expected identity source 'manifold', id "
        "'market-1', resolution_date null" in report
    )
    assert "[pointer: rows 1, 4; fields 'source', 'id', 'resolution_date']" in report
    assert "Market Questions: 1/1 (100.00%)" in report
    assert "Dataset Questions: 2/2 (100.00%)" in report


def test_missing_dataset_forecast_is_reported_and_reduces_only_dataset_coverage(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [FORECAST_SET["forecasts"][0], FORECAST_SET["forecasts"][2]]
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert "Market Questions: 1/1 (100.00%)" in report
    assert "Dataset Questions: 1/2 (50.00%)" in report
    assert "Dataset Question Coverage is 50.00% (1/2), below required 95%" in report
    assert (
        "Missing Dataset Question Forecast for source 'yfinance', id 'DATA', "
        "resolution_date '2026-07-26'" in report
    )
    assert "[pointer: row missing; fields 'source', 'id', 'resolution_date']" in report


def test_only_structurally_valid_forecasts_count_toward_coverage(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    invalid_market_forecast = FORECAST_SET["forecasts"][0] | {"forecast": "0.4"}
    forecasts = [invalid_market_forecast, FORECAST_SET["forecasts"][1]]
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert "Forecast row 1 field 'forecast' must be a finite JSON number" in report
    assert "Market Questions: 0/1 (0.00%)" in report
    assert "Dataset Questions: 1/2 (50.00%)" in report
    assert "Market Question Coverage is 0.00% (0/1), below required 95%" in report
    assert "Missing Market Question Forecast" in report
    assert "resolution_date null" in report
    assert (
        "Missing Dataset Question Forecast for source 'yfinance', id 'DATA', "
        "resolution_date '2026-08-18'" in report
    )
    assert report.count("Missing ") == 2


def test_legacy_combination_identifier_returns_clear_unsupported_format_fail(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    legacy_question_set = QUESTION_SET | {
        "questions": [
            {
                "id": ["legacy-left", "legacy-right"],
                "source": "legacy-combination",
                "resolution_dates": "N/A",
            }
        ]
    }
    result = _validate_forecasts(
        monkeypatch,
        tmp_path,
        forecasts=[],
        question_set=legacy_question_set,
    )

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert (
        "Question Set question 1 uses an unsupported legacy combination identifier; "
        "current Forecast identities require string ids"
        in result.artifact_path.read_text(encoding="utf-8")
    )
    assert (
        "- Market Questions: SKIPPED — Question Set format does not support Coverage"
        in result.artifact_path.read_text(encoding="utf-8")
    )


def test_exact_95_percent_coverage_in_each_category_passes_with_all_missing_warnings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    market_questions = [
        {"id": f"market-{number}", "source": "manifold", "resolution_dates": "N/A"}
        for number in range(20)
    ]
    dataset_dates = [
        *[f"2026-08-{day:02d}" for day in range(1, 32)],
        *[f"2026-09-{day:02d}" for day in range(1, 10)],
    ]
    dataset_questions = [
        {
            "id": "DATA-ONE",
            "source": "yfinance",
            "resolution_dates": dataset_dates[:1],
        },
        {
            "id": "DATA-MANY",
            "source": "yfinance",
            "resolution_dates": dataset_dates[1:],
        },
    ]
    question_set = QUESTION_SET | {"questions": [*market_questions, *dataset_questions]}
    market_forecasts = [
        {
            "id": question["id"],
            "source": question["source"],
            "forecast": 0.5,
            "resolution_date": None,
        }
        for question in market_questions
    ]
    dataset_forecasts = [
        {
            "id": question["id"],
            "source": question["source"],
            "forecast": 0.5,
            "resolution_date": resolution_date,
        }
        for question in dataset_questions
        for resolution_date in question["resolution_dates"]
    ]
    eligible_forecasts = [*market_forecasts[:-1], *dataset_forecasts[:-2]]
    result = _validate_forecasts(
        monkeypatch,
        tmp_path,
        eligible_forecasts,
        question_set,
    )

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.PASS_WITH_WARNINGS
    assert "Market Questions: 19/20 (95.00%)" in report
    assert "Dataset Questions: 38/40 (95.00%)" in report
    assert "## Errors\n\n- None." in report
    assert report.count("Missing ") == 3


def test_market_and_dataset_questions_may_share_source_and_identifier(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    shared_identity_question_set = QUESTION_SET | {
        "questions": [
            {
                "id": "shared",
                "source": "shared-source",
                "resolution_dates": "N/A",
            },
            {
                "id": "shared",
                "source": "shared-source",
                "resolution_dates": ["2026-08-18"],
            },
        ]
    }
    forecasts = [
        {
            "id": "shared",
            "source": "shared-source",
            "forecast": 0.4,
            "resolution_date": None,
        },
        {
            "id": "shared",
            "source": "shared-source",
            "forecast": 0.6,
            "resolution_date": "2026-08-18",
        },
    ]
    result = _validate_forecasts(
        monkeypatch,
        tmp_path,
        forecasts,
        shared_identity_question_set,
    )

    assert result.status is forecastbench_toolkit.ValidationStatus.PASS
    report = result.artifact_path.read_text(encoding="utf-8")
    assert "Market Questions: 1/1 (100.00%)" in report
    assert "Dataset Questions: 1/1 (100.00%)" in report


def test_structural_defects_do_not_suppress_identity_findings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    invalid_market = FORECAST_SET["forecasts"][0] | {"forecast": "0.4"}
    duplicate_market = FORECAST_SET["forecasts"][0] | {"forecast": 0.8}
    invalid_unknown = FORECAST_SET["forecasts"][0] | {
        "id": "unknown",
        "reasoning": [],
    }
    invalid_dataset_date = FORECAST_SET["forecasts"][1] | {
        "forecast": "0.6",
        "resolution_date": "2026-07-27",
    }
    forecasts = [
        invalid_market,
        duplicate_market,
        invalid_unknown,
        invalid_dataset_date,
    ]
    result = _validate_forecasts(monkeypatch, tmp_path, forecasts)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert "Forecast row 1 field 'forecast' must be a finite JSON number" in report
    assert (
        "Forecast row 3 optional field 'reasoning' must be a string or null" in report
    )
    assert "Forecast row 4 field 'forecast' must be a finite JSON number" in report
    assert "Forecast rows 1, 2 duplicate expected identity" in report
    assert "Forecast row 3 has unknown identity" in report
    assert "[pointer: rows 1, 2; fields 'source', 'id', 'resolution_date']" in report
    assert "[pointer: row 3; fields 'source', 'id', 'resolution_date']" in report
    assert "Forecast row 4 field 'resolution_date' must be one of" in report
    assert "Market Questions: 1/1 (100.00%)" in report
    assert "Dataset Questions: 0/2 (0.00%)" in report


def test_unknown_top_level_and_forecast_fields_produce_warnings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _cache_question_set(tmp_path)
    forecasts = [dict(forecast) for forecast in FORECAST_SET["forecasts"]]
    forecasts[0]["confidence_label"] = "medium"
    forecast_set = FORECAST_SET | {
        "forecasts": forecasts,
        "submission_note": "extra metadata",
    }
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(forecast_set), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.PASS_WITH_WARNINGS
    assert "Unknown top-level field 'submission_note'" in report
    assert "Forecast row 1 has unknown field 'confidence_label'" in report
    assert "extra metadata" not in report
    assert "medium" not in report


def test_errors_determine_fail_while_unknown_fields_remain_warnings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    invalid_forecast = FORECAST_SET["forecasts"][0] | {
        "forecast": "0.4",
        "confidence_label": "medium",
    }
    forecast_set = FORECAST_SET | {
        "forecasts": [invalid_forecast],
        "submission_note": "extra metadata",
    }
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(forecast_set), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    report = result.artifact_path.read_text(encoding="utf-8")
    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert "## Errors" in report
    assert "field 'forecast' must be a finite JSON number" in report
    assert "## Warnings" in report
    assert "Unknown top-level field 'submission_note'" in report
    assert "Forecast row 1 has unknown field 'confidence_label'" in report


def test_missing_forecast_set_returns_actionable_fail_artifact(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "missing.json"
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    report = result.artifact_path.read_text(encoding="utf-8")
    assert f"- Forecast Set Path: {forecast_set_path}" in report
    assert "- Forecast Set SHA-256: unavailable" in report
    assert "- Question Set Path: unavailable" in report
    assert "- Question Set SHA-256: unavailable" in report
    assert "- Header: SKIPPED — Forecast Set was unavailable" in report
    assert "- Filename: SKIPPED — Forecast Set header was unavailable" in report
    assert "- Forecast rows: SKIPPED — Forecast Set header was unavailable" in report
    assert (
        "- Question Set compatibility: SKIPPED — Question Set was unavailable" in report
    )
    assert f"Forecast Set does not exist at {forecast_set_path}" in report


def test_failure_to_read_forecast_set_raises_public_toolkit_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "forecast.json"
    forecast_set_path.mkdir()
    monkeypatch.chdir(tmp_path)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="Could not read the Forecast Set",
    ):
        forecastbench_toolkit.validate(forecast_set_path)


def test_failure_to_write_validation_artifact_raises_public_toolkit_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    validation_store = tmp_path / ".forecastbench" / "validation"
    validation_store.parent.mkdir()
    validation_store.write_text("not a directory", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="Could not write the Validation Artifact",
    ):
        forecastbench_toolkit.validate(tmp_path / "missing.json")


def test_artifact_serialization_failure_raises_public_toolkit_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / os.fsdecode(b"missing-\xff.json")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="Could not write the Validation Artifact",
    ):
        forecastbench_toolkit.validate(forecast_set_path)


def test_failed_atomic_replacement_preserves_previous_complete_artifact(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _cache_question_set(tmp_path)
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(FORECAST_SET), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    first_result = forecastbench_toolkit.validate(forecast_set_path)
    previous_artifact = first_result.artifact_path.read_bytes()
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"submission_note": "new report"}),
        encoding="utf-8",
    )

    def fail_replace(source: str | bytes, destination: str | bytes) -> None:
        raise OSError("simulated atomic replacement failure")

    monkeypatch.setattr(os, "replace", fail_replace)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="Could not write the Validation Artifact",
    ):
        forecastbench_toolkit.validate(forecast_set_path)

    assert first_result.artifact_path.read_bytes() == previous_artifact
    assert list(first_result.artifact_path.parent.iterdir()) == [
        first_result.artifact_path
    ]


def test_revalidation_replaces_one_stably_named_artifact(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _cache_question_set(tmp_path)
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(FORECAST_SET), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    first_result = forecastbench_toolkit.validate(forecast_set_path)
    first_result.artifact_path.write_text("stale report", encoding="utf-8")
    second_result = forecastbench_toolkit.validate(forecast_set_path)

    assert second_result.artifact_path == first_result.artifact_path
    assert second_result.artifact_path.name == ("2026-07-19.acme_inc.1.validation.md")
    assert second_result.artifact_path.read_text(encoding="utf-8").startswith(
        "# ForecastBench Submission Preflight\n"
    )
    assert list(second_result.artifact_path.parent.iterdir()) == [
        second_result.artifact_path
    ]


def test_missing_exact_question_set_returns_actionable_fail_artifact(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_content = json.dumps(FORECAST_SET).encode()
    forecast_set_path.write_bytes(forecast_set_content)
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    report = result.artifact_path.read_text(encoding="utf-8")
    question_set_path = (
        tmp_path
        / ".forecastbench"
        / "datasets"
        / "question_sets"
        / "2026-07-19-llm.json"
    )
    assert f"- Forecast Set Path: {forecast_set_path}" in report
    assert (
        f"- Forecast Set SHA-256: `{hashlib.sha256(forecast_set_content).hexdigest()}`"
        in report
    )
    assert f"- Question Set Path: {question_set_path}" in report
    assert "- Question Set SHA-256: unavailable" in report
    assert "- Header: PASS" in report
    assert "- Forecast rows: PASS" in report
    assert "- Filename: SKIPPED — Question Set was unavailable" in report
    assert (
        "- Question Set compatibility: SKIPPED — Question Set was unavailable" in report
    )
    assert (
        "- Market Questions: SKIPPED — Question Set compatibility was not run" in report
    )
    assert (
        "- Dataset Questions: SKIPPED — Question Set compatibility was not run"
        in report
    )
    assert "exact Question Set '2026-07-19-llm.json' is not cached" in report
    assert "download it before rerunning Submission Preflight" in report
    assert "## Warnings\n\n- None." in report


@pytest.mark.parametrize("unreadable_content", UNREADABLE_JSON)
def test_unreadable_cached_question_set_is_an_operational_error(
    unreadable_content: bytes,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    question_set_path = _cache_question_set(tmp_path)
    question_set_path.write_bytes(unreadable_content)
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(FORECAST_SET), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError, match="Could not read the Question Set"
    ):
        forecastbench_toolkit.validate(forecast_set_path)


@pytest.mark.parametrize(
    ("filename", "organization", "expected_finding"),
    [
        (
            "forecast.json",
            "ACME, Inc.",
            "must exactly follow <forecast_due_date>.<organization_slug>.<N>.json",
        ),
        (
            "2026-07-20.acme_inc.1.json",
            "ACME, Inc.",
            (
                "Filename date '2026-07-20' must match Question Set forecast due date "
                "'2026-07-19'"
            ),
        ),
        (
            "2026-07-19.anonymous-9.1.json",
            "Anonymous 9",
            "Filename Organization Slug 'anonymous-9' must match 'anonymous_9'",
        ),
        (
            "2026-07-19.acme_inc.0.json",
            "ACME, Inc.",
            "Filename submission number '0' must be 1, 2, or 3",
        ),
        (
            "2026-07-19.acme_inc.4.json",
            "ACME, Inc.",
            "Filename submission number '4' must be 1, 2, or 3",
        ),
        (
            "2026-07-19.acme_inc.01.json",
            "ACME, Inc.",
            "Filename submission number '01' must be 1, 2, or 3",
        ),
    ],
)
def test_filename_structure_date_slug_and_submission_number_are_reported(
    filename: str,
    organization: str,
    expected_finding: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _cache_question_set(tmp_path)
    forecast_set_path = tmp_path / filename
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"organization": organization}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.FAIL
    assert expected_finding in result.artifact_path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("organization", "slug", "submission_number"),
    [
        ("Anonymous 9", "anonymous_9", "1"),
        ("ACME, Inc.", "acme_inc", "2"),
        ("__Example / Lab!!", "example_lab", "3"),
        ("Co-op 42", "co-op_42", "1"),
    ],
)
def test_organization_slug_normalization_and_submission_numbers_are_accepted(
    organization: str,
    slug: str,
    submission_number: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _cache_question_set(tmp_path)
    forecast_set_path = tmp_path / f"2026-07-19.{slug}.{submission_number}.json"
    forecast_set_path.write_text(
        json.dumps(FORECAST_SET | {"organization": organization}),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    result = forecastbench_toolkit.validate(forecast_set_path)

    assert result.status is forecastbench_toolkit.ValidationStatus.PASS
