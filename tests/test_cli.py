from __future__ import annotations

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

    def download_question_set() -> forecastbench_toolkit.QuestionSetDownload:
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


def test_download_question_reports_operational_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail_download() -> forecastbench_toolkit.QuestionSetDownload:
        raise forecastbench_toolkit.ToolkitError("GitHub is unavailable")

    monkeypatch.setattr(
        forecastbench_toolkit,
        "download_question_set",
        fail_download,
    )

    exit_code = cli.main(["download", "question"])

    assert exit_code == 2
    assert capsys.readouterr().err == "ERROR GitHub is unavailable\n"
