from __future__ import annotations

import json
from pathlib import Path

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

FORECAST_SET = {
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


def test_validates_complete_forecast_set_against_exact_cached_question_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    question_set_path = (
        tmp_path
        / ".forecastbench"
        / "datasets"
        / "question_sets"
        / "2026-07-19-llm.json"
    )
    question_set_path.parent.mkdir(parents=True)
    question_set_path.write_text(json.dumps(QUESTION_SET), encoding="utf-8")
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
        "Status: PASS\n\n"
        f"Forecast Set: {forecast_set_path}\n\n"
        f"Question Set: {question_set_path}\n"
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

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="cached Question Set filename",
    ):
        forecastbench_toolkit.validate(forecast_set_path)
