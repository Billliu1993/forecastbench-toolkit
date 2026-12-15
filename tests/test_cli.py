from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

import forecastbench_toolkit
from forecastbench_toolkit import cli


def test_download_question_prints_status_and_path(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    question_set_path = tmp_path / "2026-07-19-llm.json"

    def download_question_set(
        forecast_due_date: date | None = None,
    ) -> forecastbench_toolkit.QuestionSetDownload:
        assert forecast_due_date is None
        return forecastbench_toolkit.QuestionSetDownload(
            forecastbench_toolkit.DownloadStatus.DOWNLOADED,
            question_set_path,
        )

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_question_set",
        download_question_set,
    )

    exit_code = cli.main(["download", "question"])

    assert exit_code == 0
    assert capsys.readouterr().out == f"DOWNLOADED {question_set_path}\n"


def test_download_question_accepts_historical_forecast_due_date(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    question_set_path = tmp_path / "2024-03-15-llm.json"
    requested_dates: list[date | None] = []

    def download_question_set(
        forecast_due_date: date | None = None,
    ) -> forecastbench_toolkit.QuestionSetDownload:
        requested_dates.append(forecast_due_date)
        return forecastbench_toolkit.QuestionSetDownload(
            forecastbench_toolkit.DownloadStatus.DOWNLOADED,
            question_set_path,
        )

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_question_set",
        download_question_set,
    )

    exit_code = cli.main(["download", "question", "--date", "2024-03-15"])

    assert exit_code == 0
    assert requested_dates == [date(2024, 3, 15)]
    assert capsys.readouterr().out == f"DOWNLOADED {question_set_path}\n"


@pytest.mark.parametrize("value", ["not-a-date", "20240315", "2024-02-30"])
def test_download_question_rejects_invalid_date_syntax(
    value: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as error:
        cli.main(["download", "question", "--date", value])

    assert error.value.code == 2
    assert "date must use YYYY-MM-DD syntax" in capsys.readouterr().err


def test_download_question_reports_already_present_as_success(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    question_set_path = tmp_path / "2026-07-19-llm.json"

    def download_question_set(
        forecast_due_date: date | None = None,
    ) -> forecastbench_toolkit.QuestionSetDownload:
        assert forecast_due_date is None
        return forecastbench_toolkit.QuestionSetDownload(
            forecastbench_toolkit.DownloadStatus.ALREADY_PRESENT,
            question_set_path,
        )

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_question_set",
        download_question_set,
    )

    exit_code = cli.main(["download", "question"])

    assert exit_code == 0
    assert capsys.readouterr().out == f"ALREADY_PRESENT {question_set_path}\n"


def test_download_question_reports_operational_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail_download(
        forecast_due_date: date | None = None,
    ) -> forecastbench_toolkit.QuestionSetDownload:
        assert forecast_due_date is None
        raise forecastbench_toolkit.ToolkitError("GitHub is unavailable")

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_question_set",
        fail_download,
    )

    exit_code = cli.main(["download", "question"])

    assert exit_code == 2
    assert capsys.readouterr().err == "ERROR GitHub is unavailable\n"


def test_download_resolution_requires_and_delegates_canonical_date(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    resolution_set_path = tmp_path / "2024-03-15_resolution_set.json"
    requested_dates: list[date] = []

    def download_resolution_set(
        forecast_due_date: date,
    ) -> forecastbench_toolkit.ResolutionSetDownload:
        requested_dates.append(forecast_due_date)
        return forecastbench_toolkit.ResolutionSetDownload(
            forecastbench_toolkit.DownloadStatus.DOWNLOADED,
            resolution_set_path,
        )

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_resolution_set",
        download_resolution_set,
    )

    exit_code = cli.main(["download", "resolution", "--date", "2024-03-15"])

    assert exit_code == 0
    assert requested_dates == [date(2024, 3, 15)]
    assert capsys.readouterr().out == f"DOWNLOADED {resolution_set_path}\n"


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["download", "resolution"], "the following arguments are required: --date"),
        (
            ["download", "resolution", "--date", "not-a-date"],
            "date must use YYYY-MM-DD syntax",
        ),
    ],
)
def test_download_resolution_rejects_missing_or_invalid_date_before_download(
    arguments: list[str],
    message: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    requested_dates: list[date | None] = []

    def download_resolution_set(
        forecast_due_date: date | None,
    ) -> forecastbench_toolkit.ResolutionSetDownload:
        requested_dates.append(forecast_due_date)
        return forecastbench_toolkit.ResolutionSetDownload(
            forecastbench_toolkit.DownloadStatus.DOWNLOADED,
            tmp_path / "unexpected-resolution-set.json",
        )

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_resolution_set",
        download_resolution_set,
    )

    with pytest.raises(SystemExit) as error:
        cli.main(arguments)

    assert error.value.code == 2
    assert message in capsys.readouterr().err
    assert requested_dates == []


def test_download_resolution_reports_operational_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail_download(
        forecast_due_date: date,
    ) -> forecastbench_toolkit.ResolutionSetDownload:
        assert forecast_due_date == date(2024, 3, 15)
        raise forecastbench_toolkit.ToolkitError("GitHub is unavailable")

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_resolution_set",
        fail_download,
    )

    exit_code = cli.main(["download", "resolution", "--date", "2024-03-15"])

    assert exit_code == 2
    assert capsys.readouterr().err == "ERROR GitHub is unavailable\n"


def _grading_result(artifact_path: Path) -> forecastbench_toolkit.GradingResult:
    no_forecasts = forecastbench_toolkit.QuestionTypeGrade(
        scored=0,
        unresolved=0,
        imputed=0,
        brier_score=None,
        with_question_difficulty=0,
        brier_index=None,
    )
    return forecastbench_toolkit.GradingResult(
        artifact_path=artifact_path,
        market=no_forecasts,
        dataset=no_forecasts,
        overall_brier_index=None,
        brier_score_by_source={},
        resolution_set_refresh=forecastbench_toolkit.RefreshStatus.UPDATED,
        latest_resolution_date=None,
        question_difficulty_refresh=forecastbench_toolkit.RefreshStatus.UPDATED,
        latest_question_difficulty_date=None,
        warnings=("Imputed Forecasts exceed ForecastBench's 5% limit",),
        scored_forecasts=(),
    )


@pytest.mark.parametrize(("flags", "refresh"), [([], True), (["--no-refresh"], False)])
def test_grade_prints_graded_and_artifact_path_even_with_warnings(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    flags: list[str],
    refresh: bool,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    artifact_path = tmp_path / "2026-07-19.acme_inc.1.grading.md"
    graded: list[tuple[str | Path, bool]] = []

    def grade(
        path: str | Path, *, refresh: bool
    ) -> forecastbench_toolkit.GradingResult:
        graded.append((path, refresh))
        return _grading_result(artifact_path)

    monkeypatch.setattr(forecastbench_toolkit, "grade", grade)

    exit_code = cli.main(["grade", *flags, str(forecast_set_path)])

    assert exit_code == 0
    assert graded == [(forecast_set_path, refresh)]
    assert capsys.readouterr().out == f"GRADED {artifact_path}\n"


def test_grade_reports_operational_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail_grade(
        path: str | Path, *, refresh: bool
    ) -> forecastbench_toolkit.GradingResult:
        raise forecastbench_toolkit.ToolkitError("GitHub is unavailable")

    monkeypatch.setattr(forecastbench_toolkit, "grade", fail_grade)

    exit_code = cli.main(["grade", "2026-07-19.acme_inc.1.json"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert captured.out == ""
    assert captured.err == "ERROR GitHub is unavailable\n"
