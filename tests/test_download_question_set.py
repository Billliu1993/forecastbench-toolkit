from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest

import forecastbench_toolkit
from forecastbench_toolkit import DownloadStatus, _download

QUESTION_SET = b"""{
  "forecast_due_date": "2026-07-19",
  "question_set": "2026-07-19-llm.json",
  "questions": []
}
"""


def _question_set_path(workspace: Path) -> Path:
    return (
        workspace
        / ".forecastbench"
        / "datasets"
        / "question_sets"
        / "2026-07-19-llm.json"
    )


class FakeGitHubSource:
    def __init__(
        self,
        content: bytes,
        latest_pointer: bytes = b"2026-07-19-llm.json",
    ) -> None:
        self._content = content
        self._latest_pointer = latest_pointer
        self.requested_question_set: str | None = None

    def get_latest_question_set_name(self) -> bytes:
        return self._latest_pointer

    def download_question_set(self, canonical_name: str) -> bytes:
        self.requested_question_set = canonical_name
        return self._content


class FailingGitHubSource:
    def get_latest_question_set_name(self) -> bytes:
        raise forecastbench_toolkit.ToolkitError(
            "GitHub returned HTTP 503 while downloading the latest Question Set"
        )

    def download_question_set(self, canonical_name: str) -> bytes:
        raise AssertionError(f"unexpected canonical download: {canonical_name}")


class FailingQuestionSetSource:
    def get_latest_question_set_name(self) -> bytes:
        raise AssertionError("unexpected latest Question Set request")

    def download_question_set(self, canonical_name: str) -> bytes:
        raise forecastbench_toolkit.ToolkitError(
            f"GitHub returned HTTP 404 while downloading Question Set {canonical_name}"
        )


def test_downloads_latest_question_set_to_current_forecast_workspace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    source = FakeGitHubSource(QUESTION_SET)
    monkeypatch.setattr(_download, "_source", source)

    result = forecastbench_toolkit.download_question_set()

    expected_path = _question_set_path(tmp_path)
    assert result.status is DownloadStatus.DOWNLOADED
    assert result.path == expected_path
    assert expected_path.read_bytes() == QUESTION_SET
    assert source.requested_question_set == "2026-07-19-llm.json"


def test_downloads_historical_question_set_for_requested_forecast_due_date(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    source = FakeGitHubSource(QUESTION_SET)
    monkeypatch.setattr(_download, "_source", source)

    result = forecastbench_toolkit.download_question_set(date(2026, 7, 19))

    expected_path = _question_set_path(tmp_path)
    assert result.status is DownloadStatus.DOWNLOADED
    assert result.path == expected_path
    assert expected_path.read_bytes() == QUESTION_SET
    assert source.requested_question_set == "2026-07-19-llm.json"


def test_rejects_historical_question_set_for_a_different_round(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    requested_date = date(2026, 7, 18)
    source = FakeGitHubSource(QUESTION_SET)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", source)

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="does not match the requested round",
    ):
        forecastbench_toolkit.download_question_set(requested_date)

    assert source.requested_question_set == "2026-07-18-llm.json"
    assert not (tmp_path / ".forecastbench").exists()


def test_downloads_historical_question_set_with_legacy_combination_identifier(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    content = QUESTION_SET.replace(
        b'"questions": []',
        b'"questions": [{"id": ["legacy-left", "legacy-right"]}]',
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(content))

    result = forecastbench_toolkit.download_question_set(date(2026, 7, 19))

    assert result.status is DownloadStatus.DOWNLOADED
    assert result.path.read_bytes() == content


def test_identical_question_set_is_already_present_without_rewriting(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = _question_set_path(tmp_path)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(QUESTION_SET)
    original_stat = destination.stat()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(QUESTION_SET))

    result = forecastbench_toolkit.download_question_set()

    current_stat = destination.stat()
    assert result.status is DownloadStatus.ALREADY_PRESENT
    assert result.path == destination
    assert destination.read_bytes() == QUESTION_SET
    assert current_stat.st_ino == original_stat.st_ino
    assert current_stat.st_mtime_ns == original_stat.st_mtime_ns


def test_conflicting_question_set_is_preserved(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = _question_set_path(tmp_path)
    conflicting_content = b"locally modified Question Set"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(conflicting_content)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(QUESTION_SET))

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="already exists with different content",
    ):
        forecastbench_toolkit.download_question_set()

    assert destination.read_bytes() == conflicting_content


def test_rejects_non_standard_json_before_installing_question_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    content = QUESTION_SET.replace(b'"questions": []', b'"questions": [NaN]')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(content))

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="readable JSON"):
        forecastbench_toolkit.download_question_set()

    assert not (tmp_path / ".forecastbench").exists()


def test_rejects_invalid_latest_pointer_before_downloading_question_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    source = FakeGitHubSource(QUESTION_SET, latest_pointer=b"../latest-llm.json")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", source)

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="latest pointer"):
        forecastbench_toolkit.download_question_set()

    assert source.requested_question_set is None
    assert not (tmp_path / ".forecastbench").exists()


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"{", "readable JSON"),
        pytest.param(
            b"[" * 100000 + b"]" * 100000, "readable JSON", id="deeply-nested"
        ),
        (
            QUESTION_SET.replace(
                b'"forecast_due_date": "2026-07-19",\n  ',
                b"",
            ),
            "forecast_due_date metadata",
        ),
        (
            QUESTION_SET.replace(b"2026-07-19-llm.json", b"latest-llm.json"),
            "canonical filename",
        ),
        (
            QUESTION_SET.replace(b'"questions": []', b'"questions": {}'),
            "questions metadata",
        ),
    ],
)
def test_rejects_unverified_content_before_it_becomes_visible(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    content: bytes,
    message: str,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(content))

    with pytest.raises(forecastbench_toolkit.ToolkitError, match=message):
        forecastbench_toolkit.download_question_set()

    assert not (tmp_path / ".forecastbench").exists()


def test_http_failure_is_a_toolkit_error_and_installs_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FailingGitHubSource())

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="HTTP 503"):
        forecastbench_toolkit.download_question_set()

    assert not (tmp_path / ".forecastbench").exists()


def test_historical_http_failure_is_a_toolkit_error_and_installs_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FailingQuestionSetSource())

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="HTTP 404"):
        forecastbench_toolkit.download_question_set(date(2026, 7, 19))

    assert not (tmp_path / ".forecastbench").exists()


def test_filesystem_failure_preserves_existing_destination(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = _question_set_path(tmp_path)
    destination.mkdir(parents=True)
    marker = destination / "existing-content"
    marker.write_bytes(b"preserve me")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(QUESTION_SET))

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="Could not install"):
        forecastbench_toolkit.download_question_set()

    assert destination.is_dir()
    assert marker.read_bytes() == b"preserve me"


def test_destination_created_during_install_is_not_overwritten(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = _question_set_path(tmp_path)
    competing_content = b"Question Set installed by another process"
    real_mkstemp = _download.tempfile.mkstemp

    def create_temporary_file_after_competing_install(
        *,
        dir: Path,
        prefix: str,
        suffix: str,
    ) -> tuple[int, str]:
        descriptor, temporary_name = real_mkstemp(
            dir=dir,
            prefix=prefix,
            suffix=suffix,
        )
        destination.write_bytes(competing_content)
        return descriptor, temporary_name

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(QUESTION_SET))
    monkeypatch.setattr(
        _download.tempfile,
        "mkstemp",
        create_temporary_file_after_competing_install,
    )

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="already exists with different content",
    ):
        forecastbench_toolkit.download_question_set()

    assert destination.read_bytes() == competing_content


def test_atomic_install_failure_leaves_no_partial_question_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(QUESTION_SET))

    def fail_publish(source: os.PathLike[str], destination: os.PathLike[str]) -> None:
        raise OSError("simulated interrupted install")

    monkeypatch.setattr(_download.os, "link", fail_publish)

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="Could not install"):
        forecastbench_toolkit.download_question_set()

    store = tmp_path / ".forecastbench" / "datasets" / "question_sets"
    assert not (store / "2026-07-19-llm.json").exists()
    assert list(store.iterdir()) == []


def test_forecast_workspace_is_captured_before_downloading(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "workspace"
    other_directory = tmp_path / "other"
    workspace.mkdir()
    other_directory.mkdir()
    monkeypatch.chdir(workspace)

    class MovingGitHubSource:
        def get_latest_question_set_name(self) -> bytes:
            os.chdir(other_directory)
            return b"2026-07-19-llm.json"

        def download_question_set(self, canonical_name: str) -> bytes:
            assert canonical_name == "2026-07-19-llm.json"
            return QUESTION_SET

    monkeypatch.setattr(_download, "_source", MovingGitHubSource())

    result = forecastbench_toolkit.download_question_set()

    assert result.path.is_relative_to(workspace)
    assert not (other_directory / ".forecastbench").exists()
