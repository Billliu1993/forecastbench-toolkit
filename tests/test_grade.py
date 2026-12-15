from __future__ import annotations

import hashlib
import json
import math
from dataclasses import FrozenInstanceError, dataclass
from datetime import date
from pathlib import Path
from statistics import fmean
from typing import Any

import pytest

import forecastbench_toolkit
from forecastbench_toolkit import QuestionType, ScoredForecast, _download, cli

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

# Too large to convert to a float.
HUGE_INTEGER = 10**400
# Too deep for json.loads, which raises RecursionError.
DEEPLY_NESTED = b"[" * 100000 + b"]" * 100000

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
QUESTION_DIFFICULTY_REQUEST = "question difficulty"
QUESTION_DIFFICULTY_PATH = Path(
    ".forecastbench/datasets/question_fixed_effects/"
    "question_fixed_effects.tournament_leaderboard.json"
)


def _difficulty(
    forecast_due_date: str,
    source: str,
    identifier: str,
    horizon: float | None,
    question_fixed_effect: float,
) -> dict[str, Any]:
    return {
        "forecast_due_date": forecast_due_date,
        "source": source,
        "id": identifier,
        "horizon": horizon,
        "leaderboard_type": "tournament",
        "question_fixed_effect": question_fixed_effect,
    }


# The graded round's mean Question Difficulty differs from the file-wide mean
# for each question type. RATE has a record only for a 30-day horizon, so its
# scored 7-day Forecast has no Question Difficulty.
QUESTION_DIFFICULTY = [
    _difficulty("2026-07-12", "kalshi", "kx", None, 0.30),
    _difficulty("2026-07-12", "acled", "a1", 7.0, 0.15),
    _difficulty("2026-07-19", "manifold", "m1", None, 0.10),
    _difficulty("2026-07-19", "polymarket", "m2", None, 0.20),
    _difficulty("2026-07-19", "yfinance", "DATA", 7.0, 0.10),
    _difficulty("2026-07-19", "yfinance", "DATA", 30.0, 0.05),
    _difficulty("2026-07-19", "fred", "RATE", 30.0, 0.20),
]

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


def _question_difficulty(records: list[Any] = QUESTION_DIFFICULTY) -> bytes:
    return json.dumps(records).encode()


class FakeSource:
    """A download source that records every request Grading makes."""

    def __init__(
        self,
        resolution_set: bytes | Exception | None = None,
        question_difficulty: bytes | Exception | None = None,
    ) -> None:
        self._resolution_set = (
            _resolution_set() if resolution_set is None else resolution_set
        )
        self._question_difficulty = (
            _question_difficulty()
            if question_difficulty is None
            else question_difficulty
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

    def download_question_difficulty(self) -> bytes:
        self.requests.append(QUESTION_DIFFICULTY_REQUEST)
        if isinstance(self._question_difficulty, Exception):
            raise self._question_difficulty
        return self._question_difficulty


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
    question_difficulty: list[Any] = QUESTION_DIFFICULTY,
) -> forecastbench_toolkit.GradingResult:
    forecast_set_path = _write_forecast_set(
        tmp_path, FORECAST_SET | {"forecasts": forecasts}
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        _download,
        "_source",
        FakeSource(
            _resolution_set(resolutions), _question_difficulty(question_difficulty)
        ),
    )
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
    # Market Questions: file-wide mean Question Difficulty (0.10 + 0.20 + 0.30)
    # / 3 = 0.20. Adjusted mean (0.04 - 0.10 + 0.09 - 0.20) / 2 = -0.085, so
    # rescaled = 0.115 and the index is (1 - √0.115) × 100 ≈ 66.0884.
    assert result.market.with_question_difficulty == 2
    assert result.market.brier_index == pytest.approx(66.0884, abs=1e-4)
    # Dataset Questions: file-wide mean (0.15 + 0.10 + 0.05 + 0.20) / 4 = 0.125.
    # RATE at 7 days has no Question Difficulty, so the adjusted mean is
    # (0.16 - 0.10 + 0.04 - 0.05) / 2 = 0.025, rescaled = 0.15, and the index
    # is (1 - √0.15) × 100 ≈ 61.2702.
    assert result.dataset.with_question_difficulty == 2
    assert result.dataset.brier_index == pytest.approx(61.2702, abs=1e-4)
    # Overall: rescaled (0.115 + 0.15) / 2 = 0.1325, index (1 - √0.1325) × 100.
    assert result.overall_brier_index == pytest.approx(63.5995, abs=1e-4)
    assert dict(result.brier_score_by_source) == pytest.approx(
        {"fred": 0.25, "manifold": 0.04, "polymarket": 0.09, "yfinance": 0.1}
    )
    assert list(result.brier_score_by_source) == [
        "fred",
        "manifold",
        "polymarket",
        "yfinance",
    ]
    assert result.scored_forecasts == (
        ScoredForecast(
            question_type=QuestionType.MARKET,
            source="manifold",
            id="m1",
            resolution_date=date(2026, 8, 1),
            resolved_to=1.0,
            forecast=0.8,
            imputed=False,
            brier_score=(0.8 - 1) ** 2,
            question_difficulty=0.10,
        ),
        ScoredForecast(
            question_type=QuestionType.MARKET,
            source="polymarket",
            id="m2",
            resolution_date=date(2026, 7, 30),
            resolved_to=0.0,
            forecast=0.3,
            imputed=False,
            brier_score=0.3**2,
            question_difficulty=0.20,
        ),
        ScoredForecast(
            question_type=QuestionType.DATASET,
            source="yfinance",
            id="DATA",
            resolution_date=date(2026, 7, 26),
            resolved_to=1.0,
            forecast=0.6,
            imputed=False,
            brier_score=(0.6 - 1) ** 2,
            question_difficulty=0.10,
        ),
        ScoredForecast(
            question_type=QuestionType.DATASET,
            source="yfinance",
            id="DATA",
            resolution_date=date(2026, 8, 18),
            resolved_to=0.0,
            forecast=0.2,
            imputed=False,
            brier_score=0.2**2,
            question_difficulty=0.05,
        ),
        ScoredForecast(
            question_type=QuestionType.DATASET,
            source="fred",
            id="RATE",
            resolution_date=date(2026, 7, 26),
            resolved_to=1.0,
            forecast=0.5,
            imputed=True,
            brier_score=0.25,
            question_difficulty=None,
        ),
    )
    assert result.resolution_set_refresh is forecastbench_toolkit.RefreshStatus.UPDATED
    # m3's 2026-09-01 is later, but m3 is unresolved.
    assert result.latest_resolution_date == date(2026, 8, 18)
    assert (
        result.question_difficulty_refresh
        is forecastbench_toolkit.RefreshStatus.UPDATED
    )
    assert result.latest_question_difficulty_date == date(2026, 7, 19)
    assert result.warnings == (IMPUTED_WARNING,)
    with pytest.raises(FrozenInstanceError):
        setattr(result, "warnings", ())  # noqa: B010 - bypasses the static read-only check

    assert artifact_path.read_text(encoding="utf-8") == (
        "# ForecastBench Grading\n\n"
        "Toolkit Version: 0.1.1\n\n"
        "## Forecast Set\n\n"
        f"- Forecast Set Path: {forecast_set_path}\n"
        "- Forecast Set SHA-256: "
        f"`{hashlib.sha256(original_forecast_set).hexdigest()}`\n"
        "- Question Set: 2026-07-19-llm.json\n"
        "- Forecast Due Date: 2026-07-19\n\n"
        "## Data\n\n"
        f"- Resolution Set Path: {tmp_path / RESOLUTION_SET_PATH}\n"
        "- Resolution Set Refresh: UPDATED\n"
        "- Latest Resolution Date: 2026-08-18\n"
        f"- Question Difficulty Path: {tmp_path / QUESTION_DIFFICULTY_PATH}\n"
        "- Question Difficulty Refresh: UPDATED\n"
        "- Latest Question Difficulty Round: 2026-07-19\n\n"
        "## Scores\n\n"
        "| Question type | Scored | Unresolved | Imputed | Brier Score "
        "| With Question Difficulty | Brier Index |\n"
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n"
        "| Market Questions | 2 | 1 | 0 | 0.0650 | 2 | 66.1 |\n"
        "| Dataset Questions | 3 | 0 | 1 | 0.1500 | 2 | 61.3 |\n"
        "| Overall | 5 | 1 | 1 | n/a | 4 | 63.6 |\n\n"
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
    assert (tmp_path / QUESTION_DIFFICULTY_PATH).read_bytes() == _question_difficulty()
    assert source.requests == [RESOLUTION_SET_REQUEST, QUESTION_DIFFICULTY_REQUEST]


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
        pytest.param(
            b'{"question_set": "2026-07-19-llm.json", "forecasts": ['
            + b"1" * 5000
            + b"]}",
            "not readable JSON",
            id="integer-over-4300-digits",
        ),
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
        _dataset_forecast(HUGE_INTEGER),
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
    assert result.scored_forecasts == (
        ScoredForecast(
            question_type=QuestionType.DATASET,
            source="yfinance",
            id="DATA",
            resolution_date=date(2026, 7, 26),
            resolved_to=1.0,
            forecast=0.5,
            imputed=True,
            brier_score=0.25,
            question_difficulty=0.10,
        ),
    )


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


@pytest.mark.parametrize(
    "resolution_date",
    # 2026-10-17 is the forecast due date plus the 90-day horizon, which the
    # Resolution Set does not have. Only the Resolution Set's open row requests
    # 2029-07-18, as an older round's longer horizon would.
    ["2026-10-17", "2029-07-18"],
    ids=["horizon", "resolution-set-row"],
)
def test_duplicate_dataset_question_forecasts_on_any_requested_date_raise(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    resolution_date: str,
) -> None:
    open_row = {**RESOLUTIONS[3], "resolution_date": "2029-07-18", "resolved": False}
    duplicate = _dataset_forecast(resolution_date=resolution_date)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="Forecast rows 1 and 2 are duplicate Dataset Question Forecasts",
    ):
        _grade(
            monkeypatch,
            tmp_path,
            forecasts=[duplicate, duplicate],
            resolutions=[*RESOLUTIONS, open_row],
        )


def test_duplicate_dataset_question_forecasts_on_an_unrequested_date_are_dropped(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # ForecastBench drops a Forecast on a date that the round did not request
    # before it checks for duplicates, so the hand-worked grade stands.
    duplicate = _dataset_forecast(0.9, "2030-01-01")

    result = _grade(monkeypatch, tmp_path, forecasts=[*FORECASTS, duplicate, duplicate])

    assert (result.dataset.scored, result.dataset.imputed) == (3, 1)
    assert result.dataset.brier_score == pytest.approx(0.15)
    assert result.market.brier_score == pytest.approx(0.065)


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


def test_every_usable_market_question_forecast_is_a_row(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def market(identifier: str, source: str, probability: Any) -> dict[str, Any]:
        return {
            "id": identifier,
            "source": source,
            "forecast": probability,
            "resolution_date": None,
        }

    m4 = {**RESOLUTIONS[1], "id": "m4"}
    forecasts = [
        market("m1", "manifold", 1.5),
        market("m1", "manifold", 0.9),
        market("m1", "manifold", 0.1),
        market("m2", "polymarket", 0.3),
        market("m3", "metaculus", 0.5),
        market("m3", "metaculus", 0.6),
    ]

    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=forecasts,
        resolutions=[*RESOLUTIONS[:3], m4],
    )

    # ForecastBench joins each Market Question row with every usable Forecast.
    # m1 gives (0.9 - 1)² = 0.01 and (0.1 - 1)² = 0.81, m2 gives
    # (0.3 - 0)² = 0.09, and m4 has no Forecast, so (0.5 - 0)² = 0.25. The mean
    # is 1.16 / 4 = 0.29. m3 is open and counts twice.
    assert (result.market.scored, result.market.unresolved) == (4, 2)
    assert result.market.imputed == 1
    assert result.market.brier_score == pytest.approx(0.29)
    assert [(row.id, row.forecast, row.imputed) for row in result.scored_forecasts] == [
        ("m1", 0.9, False),
        ("m1", 0.1, False),
        ("m2", 0.3, False),
        ("m4", 0.5, True),
    ]
    # m4 has no Question Difficulty. Adjusted: 0.01 - 0.10, 0.81 - 0.10, and
    # 0.09 - 0.20, a mean of 0.17. The file-wide Market Question mean is
    # (0.30 + 0.10 + 0.20) / 3 = 0.20, so rescaled is 0.37.
    assert result.market.with_question_difficulty == 3
    assert result.market.brier_index == pytest.approx((1 - 0.37**0.5) * 100)
    assert result.warnings == (
        (
            "Imputed Forecasts are above ForecastBench's 5% limit: Market "
            "Questions 1/6 (16.67%), all questions 1/6 (16.67%). ForecastBench "
            "leaves this Forecast Set off the leaderboard"
        ),
    )


def test_the_mean_brier_score_of_the_rows_is_the_grade(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    second_m1 = {**FORECASTS[0], "forecast": 0.1}

    result = _grade(monkeypatch, tmp_path, forecasts=[*FORECASTS, second_m1])

    rows = result.scored_forecasts
    for question_type, grade in (
        (QuestionType.MARKET, result.market),
        (QuestionType.DATASET, result.dataset),
    ):
        assert fmean(
            row.brier_score for row in rows if row.question_type is question_type
        ) == pytest.approx(grade.brier_score)
    assert {
        source: fmean(row.brier_score for row in rows if row.source == source)
        for source in {row.source for row in rows}
    } == pytest.approx(dict(result.brier_score_by_source))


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


# Enough Question Difficulty that each question type has a Brier Index.
MARKET_GRID_DIFFICULTY = [
    _difficulty("2026-07-19", "polymarket", "q1", None, 0.1),
    _difficulty("2026-07-19", "yfinance", "DATA", 1.0, 0.1),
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
        question_difficulty=MARKET_GRID_DIFFICULTY,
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
        question_difficulty=MARKET_GRID_DIFFICULTY,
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


@dataclass(frozen=True)
class WorkspaceCopy:
    """A file that Grading refreshes into the Forecast Workspace."""

    name: str
    label: str
    description: str
    path: Path
    published_content: bytes
    older_content: bytes
    # (market scored, dataset scored, market with Question Difficulty) when
    # Grading uses older_content.
    older_grade: tuple[int, int, int]
    failures: tuple[bytes | Exception, ...]


RESOLUTION_SET_COPY = WorkspaceCopy(
    name="resolution_set",
    label="Resolution Set",
    description="the Resolution Set",
    path=RESOLUTION_SET_PATH,
    published_content=_resolution_set(),
    older_content=_resolution_set(RESOLUTIONS[:2]),
    older_grade=(2, 0, 2),
    failures=(
        forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503"),
        _resolution_set().replace(b"2026-07-19", b"2026-07-12"),
        _resolution_set(["not a row"]),
        _resolution_set([RESOLUTIONS[0] | {"resolved_to": HUGE_INTEGER}]),
        DEEPLY_NESTED,
    ),
)
QUESTION_DIFFICULTY_COPY = WorkspaceCopy(
    name="question_difficulty",
    label="Question Difficulty",
    description="the Question Difficulty file",
    path=QUESTION_DIFFICULTY_PATH,
    published_content=_question_difficulty(),
    older_content=_question_difficulty(QUESTION_DIFFICULTY[:3]),
    older_grade=(2, 3, 1),
    failures=(
        forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503"),
        b"{}",
        b"[1]",
        _question_difficulty(
            [QUESTION_DIFFICULTY[0] | {"question_fixed_effect": HUGE_INTEGER}]
        ),
        DEEPLY_NESTED,
    ),
)
WORKSPACE_COPIES = [
    pytest.param(RESOLUTION_SET_COPY, id="resolution-set"),
    pytest.param(QUESTION_DIFFICULTY_COPY, id="question-difficulty"),
]


def _write_copy(tmp_path: Path, copy: WorkspaceCopy, content: bytes) -> Path:
    path = tmp_path / copy.path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _grade_with_source(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    source: FakeSource,
    *,
    refresh: bool = True,
) -> forecastbench_toolkit.GradingResult:
    forecast_set_path = _write_forecast_set(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", source)
    return forecastbench_toolkit.grade(forecast_set_path, refresh=refresh)


def _other(copy: WorkspaceCopy) -> WorkspaceCopy:
    if copy is RESOLUTION_SET_COPY:
        return QUESTION_DIFFICULTY_COPY
    return RESOLUTION_SET_COPY


def _refresh_status(
    result: forecastbench_toolkit.GradingResult, copy: WorkspaceCopy
) -> forecastbench_toolkit.RefreshStatus:
    return getattr(result, f"{copy.name}_refresh")


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_an_identical_copy_is_unchanged_and_not_rewritten(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    path = _write_copy(tmp_path, copy, copy.published_content)
    original_inode = path.stat().st_ino

    result = _grade_with_source(monkeypatch, tmp_path, FakeSource())

    assert (
        _refresh_status(result, copy) is forecastbench_toolkit.RefreshStatus.UNCHANGED
    )
    assert path.stat().st_ino == original_inode
    assert f"- {copy.label} Refresh: UNCHANGED\n" in (
        result.artifact_path.read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_a_changed_copy_is_updated_and_graded(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    path = _write_copy(tmp_path, copy, copy.older_content)

    result = _grade_with_source(monkeypatch, tmp_path, FakeSource())

    assert _refresh_status(result, copy) is forecastbench_toolkit.RefreshStatus.UPDATED
    assert path.read_bytes() == copy.published_content
    assert (
        result.market.scored,
        result.dataset.scored,
        result.market.with_question_difficulty,
    ) == (2, 3, 2)


@pytest.mark.parametrize(
    ("copy", "failure"),
    [
        pytest.param(copy, failure, id=f"{copy.name}-{number}")
        for copy in (RESOLUTION_SET_COPY, QUESTION_DIFFICULTY_COPY)
        for number, failure in enumerate(copy.failures)
    ],
)
def test_a_failed_refresh_keeps_the_existing_copy(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
    failure: bytes | Exception,
) -> None:
    path = _write_copy(tmp_path, copy, copy.older_content)

    result = _grade_with_source(
        monkeypatch, tmp_path, FakeSource(**{copy.name: failure})
    )

    assert (
        _refresh_status(result, copy)
        is forecastbench_toolkit.RefreshStatus.KEPT_EXISTING
    )
    assert path.read_bytes() == copy.older_content
    assert (
        result.market.scored,
        result.dataset.scored,
        result.market.with_question_difficulty,
    ) == copy.older_grade
    assert result.warnings[0].startswith(f"Could not refresh {copy.description}: ")
    assert result.warnings[0].endswith(
        "Grading used the copy already in the Forecast Workspace, which may be out "
        "of date"
    )
    artifact = result.artifact_path.read_text(encoding="utf-8")
    assert (
        f"- {copy.label} Refresh: KEPT_EXISTING. The refresh failed, so this "
        "copy may be out of date\n"
    ) in artifact
    assert f"- {result.warnings[0]}\n" in artifact


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_a_failed_refresh_with_no_copy_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    source = FakeSource(
        **{copy.name: forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503")}
    )

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match=(
            "and the Forecast Workspace has no copy of it: GitHub returned HTTP 503"
        ),
    ):
        _grade_with_source(monkeypatch, tmp_path, source)

    assert not (tmp_path / ".forecastbench" / "grading").exists()


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_fbtk_grade_reports_an_unreadable_download_with_no_copy_as_an_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    forecast_set_path = _write_forecast_set(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeSource(**{copy.name: DEEPLY_NESTED}))

    exit_code = cli.main(["grade", str(forecast_set_path)])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert captured.out == ""
    assert captured.err.startswith(
        f"ERROR Could not refresh {copy.description}, and the Forecast Workspace "
        "has no copy of it: "
    )
    assert not (tmp_path / copy.path).exists()


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_a_failed_refresh_with_an_unusable_copy_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    _write_copy(tmp_path, copy, b"{")
    source = FakeSource(
        **{copy.name: forecastbench_toolkit.ToolkitError("GitHub returned HTTP 503")}
    )

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="is not usable"):
        _grade_with_source(monkeypatch, tmp_path, source)


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_grading_without_a_refresh_uses_the_saved_copies(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    path = _write_copy(tmp_path, copy, copy.older_content)
    other = _other(copy)
    other_path = _write_copy(tmp_path, other, other.published_content)
    source = FakeSource()

    result = _grade_with_source(monkeypatch, tmp_path, source, refresh=False)

    assert source.requests == []
    assert result.resolution_set_refresh is forecastbench_toolkit.RefreshStatus.SKIPPED
    assert (
        result.question_difficulty_refresh
        is forecastbench_toolkit.RefreshStatus.SKIPPED
    )
    assert path.read_bytes() == copy.older_content
    assert other_path.read_bytes() == other.published_content
    assert (
        result.market.scored,
        result.dataset.scored,
        result.market.with_question_difficulty,
    ) == copy.older_grade
    artifact = result.artifact_path.read_text(encoding="utf-8")
    for label in ("Resolution Set", "Question Difficulty"):
        assert (
            f"- {label} Refresh: SKIPPED. Grading did not refresh this copy\n"
        ) in artifact
    assert "Could not refresh" not in artifact


@pytest.mark.parametrize("copy", WORKSPACE_COPIES)
def test_grading_without_a_refresh_and_no_copy_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
) -> None:
    other = _other(copy)
    _write_copy(tmp_path, other, other.published_content)
    source = FakeSource()

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match=f"no copy of {copy.description} .*Grade once with a refresh",
    ):
        _grade_with_source(monkeypatch, tmp_path, source, refresh=False)

    assert source.requests == []
    assert not (tmp_path / copy.path).exists()
    assert not (tmp_path / ".forecastbench" / "grading").exists()


@pytest.mark.parametrize(
    ("copy", "unusable"),
    [
        pytest.param(copy, unusable, id=f"{copy.name}-{number}")
        for copy in (RESOLUTION_SET_COPY, QUESTION_DIFFICULTY_COPY)
        for number, unusable in enumerate(copy.failures)
        if isinstance(unusable, bytes)
    ],
)
def test_grading_without_a_refresh_and_an_unusable_copy_raises(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    copy: WorkspaceCopy,
    unusable: bytes,
) -> None:
    path = _write_copy(tmp_path, copy, unusable)
    other = _other(copy)
    _write_copy(tmp_path, other, other.published_content)
    source = FakeSource()

    with pytest.raises(forecastbench_toolkit.ToolkitError) as raised:
        _grade_with_source(monkeypatch, tmp_path, source, refresh=False)

    assert str(path) in str(raised.value)
    assert source.requests == []
    assert path.read_bytes() == unusable
    assert not (tmp_path / ".forecastbench" / "grading").exists()


def test_a_forecast_set_of_all_0_5_gets_a_brier_index_of_exactly_50(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Every Brier Score is (0.5 - outcome)² = 0.25. For each question type, the
    # graded round's mean Question Difficulty equals the mean over every round,
    # 0.25, so rescaled = 0.25 - 0.25 + 0.25 = 0.25 and the index is
    # (1 - √0.25) × 100 = 50. The values are exact in binary floating point.
    question_difficulty = [
        _difficulty("2026-07-05", "kalshi", "kx", None, 0.25),
        _difficulty("2026-07-12", "acled", "a1", 7.0, 0.0625),
        _difficulty("2026-07-12", "acled", "a1", 30.0, 0.4375),
        _difficulty("2026-07-19", "manifold", "m1", None, 0.125),
        _difficulty("2026-07-19", "polymarket", "m2", None, 0.375),
        _difficulty("2026-07-19", "yfinance", "DATA", 7.0, 0.125),
        _difficulty("2026-07-19", "yfinance", "DATA", 30.0, 0.375),
        _difficulty("2026-07-19", "fred", "RATE", 7.0, 0.25),
    ]
    forecasts = [forecast | {"forecast": 0.5} for forecast in FORECASTS]

    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=forecasts,
        question_difficulty=question_difficulty,
    )

    assert result.market.with_question_difficulty == 2
    assert result.dataset.with_question_difficulty == 3
    assert result.market.brier_index == 50.0
    assert result.dataset.brier_index == 50.0
    assert result.overall_brier_index == 50.0


def test_a_round_without_question_difficulty_reports_raw_brier_scores_only(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # The same questions have Question Difficulty, but for another round.
    earlier_round = [
        record | {"forecast_due_date": "2026-07-12"} for record in QUESTION_DIFFICULTY
    ]

    result = _grade(monkeypatch, tmp_path, question_difficulty=earlier_round)

    assert result.market.brier_score == pytest.approx(0.065)
    assert result.dataset.brier_score == pytest.approx(0.15)
    assert result.market.with_question_difficulty == 0
    assert result.dataset.with_question_difficulty == 0
    assert result.market.brier_index is None
    assert result.dataset.brier_index is None
    assert result.overall_brier_index is None
    assert result.latest_question_difficulty_date == date(2026, 7, 12)
    warning = (
        "ForecastBench has not published Question Difficulty for the 2026-07-19 "
        "round, so the Brier Index is unavailable. The round joins the tournament "
        "leaderboard no earlier than 2026-09-07, 50 days after its forecast due date"
    )
    assert result.warnings == (IMPUTED_WARNING, warning)
    artifact = result.artifact_path.read_text(encoding="utf-8")
    assert "| Market Questions | 2 | 1 | 0 | 0.0650 | 0 | unavailable |\n" in artifact
    assert "| Overall | 5 | 1 | 1 | n/a | 0 | unavailable |\n" in artifact
    assert "- Latest Question Difficulty Round: 2026-07-12\n" in artifact
    assert f"- {warning}\n" in artifact


def test_a_rescaled_score_below_0_makes_the_brier_index_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Market Questions: both Brier Scores are 0, so the adjusted mean is
    # -0.9. The file-wide mean is (0.9 + 0.9 + 0.0) / 3 = 0.6, so rescaled is
    # -0.3. No Dataset Question has Question Difficulty for this round.
    question_difficulty = [
        _difficulty("2026-07-12", "kalshi", "kx", None, 0.0),
        _difficulty("2026-07-12", "acled", "a1", 7.0, 0.1),
        _difficulty("2026-07-19", "manifold", "m1", None, 0.9),
        _difficulty("2026-07-19", "polymarket", "m2", None, 0.9),
    ]
    forecasts = [
        {"id": "m1", "source": "manifold", "forecast": 1.0, "resolution_date": None},
        {"id": "m2", "source": "polymarket", "forecast": 0.0, "resolution_date": None},
        *FORECASTS[2:],
    ]

    result = _grade(
        monkeypatch,
        tmp_path,
        forecasts=forecasts,
        question_difficulty=question_difficulty,
    )

    assert result.market.with_question_difficulty == 2
    assert result.market.brier_index is None
    assert result.dataset.brier_index is None
    assert result.overall_brier_index is None
    assert result.warnings[1:] == (
        (
            "The Brier Index for Dataset Questions is unavailable because no "
            "scored Forecast has Question Difficulty"
        ),
        (
            "The Brier Index for Market Questions is unavailable because its "
            "rescaled score, -0.3000, is below 0 and has no square root"
        ),
    )


def test_a_record_with_no_question_difficulty_counts_as_no_record(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    question_difficulty = [
        record | {"question_fixed_effect": None} if record["id"] == "m1" else record
        for record in QUESTION_DIFFICULTY
    ]

    result = _grade(monkeypatch, tmp_path, question_difficulty=question_difficulty)

    market_rescaled = 0.3**2 - 0.20 + fmean([0.30, 0.20])
    dataset_rescaled = 0.15
    assert result.market.scored == 2
    assert result.market.brier_score == pytest.approx(fmean([(0.8 - 1) ** 2, 0.3**2]))
    assert result.market.with_question_difficulty == 1
    assert result.market.brier_index == pytest.approx(
        (1 - math.sqrt(market_rescaled)) * 100
    )
    assert result.dataset.brier_index == pytest.approx(
        (1 - math.sqrt(dataset_rescaled)) * 100
    )
    assert result.overall_brier_index == pytest.approx(
        (1 - math.sqrt(fmean([market_rescaled, dataset_rescaled]))) * 100
    )
    assert result.latest_question_difficulty_date == date(2026, 7, 19)
    assert result.warnings == (IMPUTED_WARNING,)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"{", "not readable JSON"),
        (b"[NaN]", "not readable JSON"),
        (b"{}", "must be a JSON array"),
        (b"[1]", "record 1 must be an object"),
        *(
            (
                _question_difficulty([QUESTION_DIFFICULTY[0], record]),
                f"record 2 has invalid or missing fields: {field}",
            )
            for record, field in (
                (
                    {
                        k: v
                        for k, v in QUESTION_DIFFICULTY[0].items()
                        if k != "leaderboard_type"
                    },
                    "leaderboard_type",
                ),
                (
                    QUESTION_DIFFICULTY[0] | {"forecast_due_date": "2026-7-12"},
                    "forecast_due_date",
                ),
                (QUESTION_DIFFICULTY[0] | {"source": None}, "source"),
                (QUESTION_DIFFICULTY[0] | {"id": ["a", "b"]}, "id"),
                (QUESTION_DIFFICULTY[0] | {"horizon": "7"}, "horizon"),
                (QUESTION_DIFFICULTY[0] | {"horizon": True}, "horizon"),
                (QUESTION_DIFFICULTY[0] | {"horizon": HUGE_INTEGER}, "horizon"),
                (
                    QUESTION_DIFFICULTY[0] | {"question_fixed_effect": HUGE_INTEGER},
                    "question_fixed_effect",
                ),
                (
                    QUESTION_DIFFICULTY[0] | {"question_fixed_effect": "0.3"},
                    "question_fixed_effect",
                ),
                (
                    QUESTION_DIFFICULTY[0] | {"question_fixed_effect": True},
                    "question_fixed_effect",
                ),
                (
                    QUESTION_DIFFICULTY[0]
                    | {"question_fixed_effect": None, "source": None},
                    "source",
                ),
                (
                    {
                        k: v
                        for k, v in QUESTION_DIFFICULTY[0].items()
                        if k != "question_fixed_effect"
                    },
                    "question_fixed_effect",
                ),
            )
        ),
    ],
)
def test_rejects_a_question_difficulty_file_of_the_wrong_shape(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    content: bytes,
    message: str,
) -> None:
    with pytest.raises(forecastbench_toolkit.ToolkitError, match=message):
        _grade_with_source(
            monkeypatch, tmp_path, FakeSource(question_difficulty=content)
        )

    assert not (tmp_path / QUESTION_DIFFICULTY_PATH).exists()
