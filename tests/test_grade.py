from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import Any

import pytest

import forecastbench_toolkit
from forecastbench_toolkit import _download

RESOLUTIONS: list[dict[str, Any]] = [
    {
        "id": "m1",
        "source": "manifold",
        "direction": None,
        "resolution_date": "2026-08-01",
        "resolved_to": 1.0,
        "resolved": True,
    },
    {
        "id": "m2",
        "source": "polymarket",
        "direction": None,
        "resolution_date": "2026-07-30",
        "resolved_to": 0.0,
        "resolved": True,
    },
    {
        "id": "m3",
        "source": "metaculus",
        "direction": None,
        "resolution_date": "2026-09-01",
        "resolved_to": 0.3,
        "resolved": False,
    },
    {
        "id": "DATA",
        "source": "yfinance",
        "direction": None,
        "resolution_date": "2026-07-26",
        "resolved_to": 1.0,
        "resolved": True,
    },
    {
        "id": "DATA",
        "source": "yfinance",
        "direction": None,
        "resolution_date": "2026-08-18",
        "resolved_to": 0.0,
        "resolved": True,
    },
    {
        "id": "RATE",
        "source": "fred",
        "direction": None,
        "resolution_date": "2026-07-26",
        "resolved_to": 1.0,
        "resolved": True,
    },
]

FORECASTS: list[dict[str, Any]] = [
    {"id": "m1", "source": "manifold", "forecast": 0.8, "resolution_date": None},
    {"id": "m2", "source": "polymarket", "forecast": 0.3, "resolution_date": None},
    {"id": "m3", "source": "metaculus", "forecast": 0.9, "resolution_date": None},
    {
        "id": "DATA",
        "source": "yfinance",
        "forecast": 0.6,
        "resolution_date": "2026-07-26",
    },
    {
        "id": "DATA",
        "source": "yfinance",
        "forecast": 0.2,
        "resolution_date": "2026-08-18",
    },
]

FORECAST_SET: dict[str, Any] = {
    "organization": "ACME, Inc.",
    "model": "Example Model",
    "model_organization": "Example Lab",
    "question_set": "2026-07-19-llm.json",
    "forecasts": FORECASTS,
}

RESOLUTION_SET_REQUEST = "resolution set 2026-07-19_resolution_set.json"


def _resolution_set(resolutions: list[Any] = RESOLUTIONS) -> bytes:
    return json.dumps(
        {
            "forecast_due_date": "2026-07-19",
            "question_set": "2026-07-19-llm.json",
            "resolutions": resolutions,
        }
    ).encode()


class FakeSource:
    """A download source that records every request Grading makes."""

    def __init__(self, resolution_set: bytes | Exception | None = None) -> None:
        self._resolution_set = (
            _resolution_set() if resolution_set is None else resolution_set
        )
        self.requests: list[str] = []

    def get_latest_question_set_name(self) -> bytes:
        self.requests.append("latest Question Set pointer")
        raise AssertionError("unexpected request")

    def download_question_set(self, canonical_name: str) -> bytes:
        self.requests.append(f"question set {canonical_name}")
        raise AssertionError("unexpected request")

    def download_resolution_set(self, canonical_name: str) -> bytes:
        self.requests.append(f"resolution set {canonical_name}")
        if isinstance(self._resolution_set, Exception):
            raise self._resolution_set
        return self._resolution_set


def _write_forecast_set(
    tmp_path: Path,
    forecast_set: Any = FORECAST_SET,
) -> Path:
    path = tmp_path / "2026-07-19.acme_inc.1.json"
    path.write_text(json.dumps(forecast_set), encoding="utf-8")
    return path


def _grade(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    forecasts: list[Any] = FORECASTS,
    resolutions: list[Any] = RESOLUTIONS,
) -> forecastbench_toolkit.GradingResult:
    forecast_set_path = _write_forecast_set(
        tmp_path, FORECAST_SET | {"forecasts": forecasts}
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeSource(_resolution_set(resolutions)))
    return forecastbench_toolkit.grade(forecast_set_path.name)


def test_grades_a_hand_worked_forecast_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = _write_forecast_set(tmp_path)
    original_forecast_set = forecast_set_path.read_bytes()
    source = FakeSource()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", source)

    result = forecastbench_toolkit.grade(forecast_set_path.name)

    # Market Questions: m1 (0.8 - 1)² = 0.04 and m2 (0.3 - 0)² = 0.09, so the
    # mean is 0.065. m3 is unresolved, so its market price of 0.3 is not scored.
    # Dataset Questions: DATA (0.6 - 1)² = 0.16 and (0.2 - 0)² = 0.04, and RATE
    # has no Forecast, so (0.5 - 1)² = 0.25. The mean is 0.45 / 3 = 0.15.
    artifact_path = (
        tmp_path / ".forecastbench" / "grading" / "2026-07-19.acme_inc.1.grading.md"
    )
    assert result.artifact_path == artifact_path
    assert result.market.scored == 2
    assert result.market.unresolved == 1
    assert result.market.imputed == 0
    assert result.market.brier_score == pytest.approx(0.065)
    assert result.dataset.scored == 3
    assert result.dataset.unresolved == 0
    assert result.dataset.imputed == 1
    assert result.dataset.brier_score == pytest.approx(0.15)
    assert dict(result.brier_score_by_source) == pytest.approx(
        {"fred": 0.25, "manifold": 0.04, "polymarket": 0.09, "yfinance": 0.1}
    )
    assert list(result.brier_score_by_source) == [
        "fred",
        "manifold",
        "polymarket",
        "yfinance",
    ]
    assert result.warnings == ()
    with pytest.raises(FrozenInstanceError):
        setattr(result, "warnings", ())  # noqa: B010 - bypasses the static read-only check

    assert artifact_path.read_text(encoding="utf-8") == (
        "# ForecastBench Grading\n\n"
        "Toolkit Version: 0.1.0\n\n"
        "## Forecast Set\n\n"
        f"- Forecast Set Path: {forecast_set_path}\n"
        "- Forecast Set SHA-256: "
        f"`{hashlib.sha256(original_forecast_set).hexdigest()}`\n"
        "- Question Set: 2026-07-19-llm.json\n"
        "- Forecast Due Date: 2026-07-19\n\n"
        "## Brier Scores\n\n"
        "| Question type | Scored | Unresolved | Imputed | Brier Score |\n"
        "| --- | ---: | ---: | ---: | ---: |\n"
        "| Market Questions | 2 | 1 | 0 | 0.0650 |\n"
        "| Dataset Questions | 3 | 0 | 1 | 0.1500 |\n\n"
        "## Brier Score by source\n\n"
        "| Source | Brier Score |\n"
        "| --- | ---: |\n"
        "| fred | 0.2500 |\n"
        "| manifold | 0.0400 |\n"
        "| polymarket | 0.0900 |\n"
        "| yfinance | 0.1000 |\n\n"
        "## Warnings\n\n"
        "- None.\n"
    )
    assert forecast_set_path.read_bytes() == original_forecast_set
    assert (
        tmp_path
        / ".forecastbench"
        / "datasets"
        / "resolution_sets"
        / "2026-07-19_resolution_set.json"
    ).read_bytes() == _resolution_set()
    assert source.requests == [RESOLUTION_SET_REQUEST]


@pytest.mark.parametrize("resolution_date", [None, "2026-07-19", "2099-01-01", 7])
def test_market_forecast_matches_regardless_of_its_resolution_date(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    resolution_date: Any,
) -> None:
    forecasts = [
        {
            "id": "m1",
            "source": "manifold",
            "forecast": 0.8,
            "resolution_date": resolution_date,
        }
    ]

    result = _grade(
        monkeypatch, tmp_path, forecasts=forecasts, resolutions=RESOLUTIONS[:1]
    )

    assert result.market.imputed == 0
    assert result.market.brier_score == pytest.approx(0.04)


def test_regrading_replaces_the_grading_artifact(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    first = _grade(monkeypatch, tmp_path)
    second = _grade(monkeypatch, tmp_path, forecasts=[])

    assert second.artifact_path == first.artifact_path
    assert "| Market Questions | 2 | 1 | 3 | 0.2500 |" in (
        second.artifact_path.read_text(encoding="utf-8")
    )
    assert list(second.artifact_path.parent.iterdir()) == [second.artifact_path]


def test_resolution_rows_from_an_unknown_source_are_left_out_with_a_warning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    unknown = {**RESOLUTIONS[0], "source": "oracle"}

    result = _grade(monkeypatch, tmp_path, resolutions=[*RESOLUTIONS, unknown, unknown])

    assert result.market.scored == 2
    assert result.warnings == (
        (
            "The Resolution Set has 2 rows from unknown source 'oracle', "
            "which Grading leaves out"
        ),
    )
    assert "- The Resolution Set has 2 rows from unknown source 'oracle'" in (
        result.artifact_path.read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "Could not read the Forecast Set"),
        (b"{", "not readable JSON"),
        (b"[]", "must be a JSON object"),
        (json.dumps({**FORECAST_SET, "forecasts": {}}).encode(), "'forecasts' array"),
        (
            json.dumps(
                {k: v for k, v in FORECAST_SET.items() if k != "question_set"}
            ).encode(),
            "canonical Question Set",
        ),
        *(
            (
                json.dumps({**FORECAST_SET, "question_set": question_set}).encode(),
                "canonical Question Set",
            )
            for question_set in (
                "latest-llm.json",
                "2026-7-19-llm.json",
                "2026-07-19.json",
                "2026-02-30-llm.json",
                20260719,
            )
        ),
    ],
)
def test_rejects_a_forecast_set_it_cannot_grade_before_any_request(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    content: bytes | None,
    message: str,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    if content is not None:
        forecast_set_path.write_bytes(content)
    source = FakeSource()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", source)

    with pytest.raises(forecastbench_toolkit.ToolkitError, match=message):
        forecastbench_toolkit.grade(forecast_set_path)

    assert source.requests == []
    assert not (tmp_path / ".forecastbench").exists()


def test_rejects_a_resolution_set_for_another_round(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = _write_forecast_set(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        _download,
        "_source",
        FakeSource(_resolution_set().replace(b"2026-07-19", b"2026-07-12")),
    )

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="requested round"):
        forecastbench_toolkit.grade(forecast_set_path)
