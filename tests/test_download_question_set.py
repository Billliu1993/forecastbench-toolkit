from __future__ import annotations

import os
from pathlib import Path

import forecastbench_toolkit
import pytest
from forecastbench_toolkit import DownloadStatus
from forecastbench_toolkit import _download


QUESTION_SET = b"""{
  "forecast_due_date": "2026-07-19",
  "question_set": "2026-07-19-llm.json",
  "questions": []
}
"""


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


def test_downloads_latest_question_set_to_current_forecast_workspace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    source = FakeGitHubSource(QUESTION_SET)
    monkeypatch.setattr(_download, "_source", source)

    result = forecastbench_toolkit.download_question_set()

    expected_path = (
        tmp_path
        / ".forecastbench"
        / "datasets"
        / "question_sets"
        / "2026-07-19-llm.json"
    )
    assert result.status is DownloadStatus.DOWNLOADED
    assert result.path == expected_path
    assert expected_path.read_bytes() == QUESTION_SET
    assert source.requested_question_set == "2026-07-19-llm.json"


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


def test_atomic_install_failure_leaves_no_partial_question_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(QUESTION_SET))

    def fail_replace(source: os.PathLike[str], destination: os.PathLike[str]) -> None:
        raise OSError("simulated interrupted install")

    monkeypatch.setattr(_download.os, "replace", fail_replace)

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
