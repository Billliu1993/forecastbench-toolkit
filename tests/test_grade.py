from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError
from datetime import date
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
RESOLUTION_SET_PATH = Path(
    ".forecastbench/datasets/resolution_sets/2026-07-19_resolution_set.json"
)
IMPUTED_WARNING = (
    "Imputed Forecasts are above ForecastBench's 5% limit: Market Questions 0/3 "
    "(0.00%), Dataset Questions 1/3 (33.33%), all questions 1/6 (16.67%). "
    "ForecastBench leaves this Forecast Set off the leaderboard"
)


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
    assert result.resolution_set_refresh is forecastbench_toolkit.RefreshStatus.UPDATED
    # m3's 2026-09-01 is later, but m3 is unresolved.
    assert result.latest_resolution_date == date(2026, 8, 18)
    assert result.warnings == (IMPUTED_WARNING,)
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
        "## Data\n\n"
        f"- Resolution Set Path: {tmp_path / RESOLUTION_SET_PATH}\n"
        "- Resolution Set Refresh: UPDATED\n"
        "- Latest Resolution Date: 2026-08-18\n\n"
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
        f"- {IMPUTED_WARNING}\n"
    )
    assert forecast_set_path.read_bytes() == original_forecast_set
    assert (tmp_path / RESOLUTION_SET_PATH).read_bytes() == _resolution_set()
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
        IMPUTED_WARNING,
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


def _dataset_forecast(
    probability: Any = 0.6,
    resolution_date: Any = "2026-07-26",
    *,
    source: Any = "yfinance",
) -> dict[str, Any]:
    return {
        "id": "DATA",
        "source": source,
        "forecast": probability,
        "resolution_date": resolution_date,
    }


def test_compares_source_in_lowercase(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [
        {"id": "m1", "source": "Manifold", "forecast": 0.8, "resolution_date": None},
        _dataset_forecast(source="YFINANCE"),
    ]

    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=forecasts,
        resolutions=[RESOLUTIONS[0], RESOLUTIONS[3]],
    )

    assert result.market.imputed == 0
    assert result.dataset.imputed == 0
    assert dict(result.brier_score_by_source) == pytest.approx(
        {"manifold": 0.04, "yfinance": 0.16}
    )


@pytest.mark.parametrize(
    "forecast",
    [
        {"id": "DATA", "source": "yfinance", "resolution_date": "2026-07-26"},
        _dataset_forecast(None),
        _dataset_forecast("0.6"),
        _dataset_forecast(True),
        _dataset_forecast(float("nan")),
        _dataset_forecast(float("inf")),
        _dataset_forecast(-0.1),
        _dataset_forecast(1.1),
        _dataset_forecast(resolution_date="2026-07-27"),
        _dataset_forecast(resolution_date=None),
        _dataset_forecast(source="unknown-source"),
        {"id": ["DATA", "RATE"], "source": "yfinance", "forecast": 0.6},
        "not an object",
    ],
)
def test_an_unusable_forecast_gets_an_imputed_forecast(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    forecast: Any,
) -> None:
    result = _grade(
        monkeypatch, tmp_path, forecasts=[forecast], resolutions=[RESOLUTIONS[3]]
    )

    # The Imputed Forecast of 0.5 against a resolution of 1 scores (0.5 - 1)².
    assert result.dataset.imputed == 1
    assert result.dataset.brier_score == pytest.approx(0.25)


@pytest.mark.parametrize(
    "probability", [0, 1, 0.0, 1.0], ids=["int-0", "int-1", "float-0", "float-1"]
)
def test_probabilities_at_the_bounds_are_usable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    probability: float,
) -> None:
    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=[_dataset_forecast(probability)],
        resolutions=[RESOLUTIONS[3]],
    )

    assert result.dataset.imputed == 0
    assert result.dataset.brier_score == pytest.approx((probability - 1) ** 2)


def test_compares_dataset_resolution_dates_on_their_first_ten_characters(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=[_dataset_forecast(resolution_date="2026-07-26T00:00:00Z")],
        resolutions=[RESOLUTIONS[3]],
    )

    assert result.dataset.imputed == 0
    assert result.dataset.brier_score == pytest.approx(0.16)


def test_leaves_combination_questions_out_of_scoring_and_counts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    combination = {
        "id": ["m1", "m2"],
        "source": "manifold",
        "direction": [1, -1],
        "resolution_date": "2026-08-01",
        "resolved_to": 1.0,
        "resolved": True,
    }
    forecasts = [
        *FORECASTS,
        {"id": ["m1", "m2"], "source": "manifold", "forecast": 0.1},
    ]

    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=forecasts,
        resolutions=[*RESOLUTIONS, combination],
    )

    assert (result.market.scored, result.market.unresolved) == (2, 1)
    assert result.market.imputed == 0
    assert result.market.brier_score == pytest.approx(0.065)


@pytest.mark.parametrize(
    "duplicate",
    [
        _dataset_forecast(0.9),
        _dataset_forecast(0.9, source="YFinance"),
        _dataset_forecast(0.9, "2026-07-26T12:00:00"),
    ],
)
def test_duplicate_dataset_question_forecasts_raise(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    duplicate: dict[str, Any],
) -> None:
    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match=(
            "Forecast rows 1 and 3 are duplicate Dataset Question Forecasts for "
            "source 'yfinance', id 'DATA', resolution date '2026-07-26'"
        ),
    ):
        _grade(
            monkeypatch,
            tmp_path,
            forecasts=[_dataset_forecast(), FORECASTS[0], duplicate],
        )

    assert not (tmp_path / ".forecastbench" / "grading").exists()


def test_an_unusable_duplicate_dataset_question_forecast_is_dropped_first(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=[_dataset_forecast(1.5), _dataset_forecast(0.6)],
        resolutions=[RESOLUTIONS[3]],
    )

    assert result.dataset.imputed == 0
    assert result.dataset.brier_score == pytest.approx(0.16)


def test_the_first_usable_market_question_forecast_is_scored(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecasts = [
        {"id": "m1", "source": "manifold", "forecast": 1.5, "resolution_date": None},
        {"id": "m1", "source": "manifold", "forecast": 0.8, "resolution_date": None},
        {"id": "m1", "source": "manifold", "forecast": 0.1, "resolution_date": None},
    ]

    result = _grade(
        monkeypatch, tmp_path, forecasts=forecasts, resolutions=[RESOLUTIONS[0]]
    )

    assert result.market.brier_score == pytest.approx(0.04)


def _market_resolutions(resolved: int, unresolved: int = 0) -> list[dict[str, Any]]:
    return [
        {
            "id": f"q{number}",
            "source": "polymarket",
            "direction": None,
            "resolution_date": "2026-08-01",
            "resolved_to": 1.0,
            "resolved": number < resolved,
        }
        for number in range(resolved + unresolved)
    ]


def _market_forecasts(count: int, *, skip: int = 0) -> list[dict[str, Any]]:
    return [
        {
            "id": f"q{number}",
            "source": "polymarket",
            "forecast": 0.9,
            "resolution_date": None,
        }
        for number in range(skip, count)
    ]


def test_imputed_forecasts_at_the_5_percent_limit_give_no_warning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # 1 Imputed Forecast in 20 Market Question rows is exactly 5%. The open
    # question counts toward the 20.
    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=_market_forecasts(20, skip=1),
        resolutions=_market_resolutions(resolved=19, unresolved=1),
    )

    assert (result.market.scored, result.market.unresolved) == (19, 1)
    assert result.market.imputed == 1
    assert result.warnings == ()
    assert "## Warnings\n\n- None.\n" in result.artifact_path.read_text(
        encoding="utf-8"
    )


def test_imputed_forecasts_above_the_5_percent_limit_give_a_warning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # The second omitted Forecast is on an open Market Question, which
    # ForecastBench still counts toward the limit.
    forecasts = _market_forecasts(19, skip=1)
    resolutions = _market_resolutions(resolved=19, unresolved=1)
    dataset_rows = [
        {**RESOLUTIONS[3], "resolution_date": f"2026-07-{day}"} for day in range(20, 31)
    ]
    dataset_forecasts = [
        _dataset_forecast(resolution_date=f"2026-07-{day}") for day in range(20, 31)
    ]

    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=[*forecasts, *dataset_forecasts],
        resolutions=[*resolutions, *dataset_rows],
    )

    warning = (
        "Imputed Forecasts are above ForecastBench's 5% limit: Market Questions "
        "2/20 (10.00%), Dataset Questions 0/11 (0.00%), all questions 2/31 "
        "(6.45%). ForecastBench leaves this Forecast Set off the leaderboard"
    )
    assert result.warnings == (warning,)
    assert f"- {warning}\n" in result.artifact_path.read_text(encoding="utf-8")


def test_grades_a_forecast_set_that_fails_submission_preflight(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "my forecasts.json"
    forecast_set_path.write_text(
        json.dumps(
            {
                "question_set": "2026-07-19-llm.json",
                "forecasts": FORECASTS,
                "unexpected_field": True,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeSource())

    result = forecastbench_toolkit.grade(forecast_set_path)

    assert result.artifact_path.name == "my forecasts.grading.md"
    assert result.market.brier_score == pytest.approx(0.065)


def _write_resolution_set_copy(tmp_path: Path, content: bytes) -> Path:
    path = tmp_path / RESOLUTION_SET_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _grade_with_source(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    source: FakeSource,
) -> forecastbench_toolkit.GradingResult:
    forecast_set_path = _write_forecast_set(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", source)
    return forecastbench_toolkit.grade(forecast_set_path)


def test_an_identical_resolution_set_is_unchanged_and_not_rewritten(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    copy = _write_resolution_set_copy(tmp_path, _resolution_set())
    original_inode = copy.stat().st_ino

    result = _grade_with_source(monkeypatch, tmp_path, FakeSource())

    assert (
        result.resolution_set_refresh is forecastbench_toolkit.RefreshStatus.UNCHANGED
    )
    assert copy.stat().st_ino == original_inode
    assert "- Resolution Set Refresh: UNCHANGED\n" in result.artifact_path.read_text(
        encoding="utf-8"
    )


def test_a_changed_resolution_set_is_updated_and_graded(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    copy = _write_resolution_set_copy(tmp_path, _resolution_set(RESOLUTIONS[:1]))

    result = _grade_with_source(monkeypatch, tmp_path, FakeSource())

    assert result.resolution_set_refresh is forecastbench_toolkit.RefreshStatus.UPDATED
    assert copy.read_bytes() == _resolution_set()
    assert (result.market.scored, result.dataset.scored) == (2, 3)


@pytest.mark.parametrize(
    "failing_source",
    [
        FakeSource(forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503")),
        FakeSource(_resolution_set().replace(b"2026-07-19", b"2026-07-12")),
        FakeSource(_resolution_set(["not a row"])),
    ],
    ids=["download-fails", "wrong-round", "malformed-row"],
)
def test_a_failed_refresh_keeps_the_existing_resolution_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    failing_source: FakeSource,
) -> None:
    existing = _resolution_set(RESOLUTIONS[:2])
    copy = _write_resolution_set_copy(tmp_path, existing)

    result = _grade_with_source(monkeypatch, tmp_path, failing_source)

    assert (
        result.resolution_set_refresh
        is forecastbench_toolkit.RefreshStatus.KEPT_EXISTING
    )
    assert copy.read_bytes() == existing
    assert (result.market.scored, result.dataset.scored) == (2, 0)
    assert result.latest_resolution_date == date(2026, 8, 1)
    assert result.warnings[0].startswith("Could not refresh the Resolution Set: ")
    assert result.warnings[0].endswith(
        "Grading used the copy already in the Forecast Workspace, which may be out "
        "of date"
    )
    artifact = result.artifact_path.read_text(encoding="utf-8")
    assert (
        "- Resolution Set Refresh: KEPT_EXISTING. The refresh failed, so this copy "
        "may be out of date\n"
    ) in artifact
    assert f"- {result.warnings[0]}\n" in artifact


def test_a_failed_refresh_with_no_copy_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    source = FakeSource(forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503"))

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match=(
            "Could not refresh the Resolution Set, and the Forecast Workspace has no "
            "copy of it: GitHub returned HTTP 503"
        ),
    ):
        _grade_with_source(monkeypatch, tmp_path, source)

    assert not (tmp_path / ".forecastbench").exists()


def test_a_failed_refresh_with_an_unusable_copy_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _write_resolution_set_copy(tmp_path, b"{")
    source = FakeSource(forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503"))

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="is not usable"):
        _grade_with_source(monkeypatch, tmp_path, source)
