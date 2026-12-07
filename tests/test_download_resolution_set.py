from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import date
from importlib.metadata import version
from pathlib import Path
from typing import Self
from urllib.request import Request

import pytest

import forecastbench_toolkit
from forecastbench_toolkit import _download

RESOLUTION_SET = b"""{
  "forecast_due_date": "2026-07-19",
  "question_set": "2026-07-19-llm.json",
  "resolutions": []
}
"""


def _resolution_set_path(workspace: Path) -> Path:
    return (
        workspace
        / ".forecastbench"
        / "datasets"
        / "resolution_sets"
        / "2026-07-19_resolution_set.json"
    )


class FakeGitHubSource:
    def __init__(self, content: bytes) -> None:
        self._content = content
        self.requested_resolution_set: str | None = None

    def get_latest_question_set_name(self) -> bytes:
        raise AssertionError("unexpected latest Question Set request")

    def download_question_set(self, canonical_name: str) -> bytes:
        raise AssertionError(f"unexpected Question Set request: {canonical_name}")

    def download_resolution_set(self, canonical_name: str) -> bytes:
        self.requested_resolution_set = canonical_name
        return self._content


class FailingGitHubSource:
    def get_latest_question_set_name(self) -> bytes:
        raise AssertionError("unexpected latest Question Set request")

    def download_question_set(self, canonical_name: str) -> bytes:
        raise AssertionError(f"unexpected Question Set request: {canonical_name}")

    def download_resolution_set(self, canonical_name: str) -> bytes:
        raise forecastbench_toolkit.ToolkitError(
            f"GitHub returned HTTP 503 while downloading Resolution Set {canonical_name}"
        )


def test_downloads_requested_resolution_set_to_current_forecast_workspace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    source = FakeGitHubSource(RESOLUTION_SET)
    monkeypatch.setattr(_download, "_source", source)

    result = forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    expected_path = _resolution_set_path(tmp_path)
    assert isinstance(result, forecastbench_toolkit.ResolutionSetDownload)
    assert result.status is forecastbench_toolkit.DownloadStatus.DOWNLOADED
    assert result.path == expected_path
    assert expected_path.read_bytes() == RESOLUTION_SET
    assert source.requested_resolution_set == "2026-07-19_resolution_set.json"
    with pytest.raises(FrozenInstanceError):
        setattr(result, "path", tmp_path)  # noqa: B010 - bypasses the static read-only check


def test_rejects_a_different_round_before_replacing_resolution_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = _resolution_set_path(tmp_path)
    existing_content = b"existing managed Resolution Set"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(existing_content)
    mismatched_content = RESOLUTION_SET.replace(b"2026-07-19", b"2026-07-20")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(mismatched_content))

    with pytest.raises(
        forecastbench_toolkit.ToolkitError,
        match="does not match the requested round",
    ):
        forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    assert destination.read_bytes() == existing_content


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"{", "readable JSON"),
        pytest.param(
            b"[" * 100000 + b"]" * 100000, "readable JSON", id="deeply-nested"
        ),
        (
            RESOLUTION_SET.replace(b'"resolutions": []', b'"resolutions": [NaN]'),
            "readable JSON",
        ),
        (b"[]", "JSON object"),
        (
            RESOLUTION_SET.replace(
                b'"forecast_due_date": "2026-07-19",\n  ',
                b"",
            ),
            "forecast_due_date metadata",
        ),
        (
            RESOLUTION_SET.replace(b"2026-07-19", b"not-a-date"),
            "invalid forecast due date",
        ),
        (
            RESOLUTION_SET.replace(b"2026-07-19", b"20260719"),
            "non-canonical forecast due date",
        ),
        (
            RESOLUTION_SET.replace(
                b'"question_set": "2026-07-19-llm.json"',
                b'"question_set": "other.json"',
            ),
            "question_set metadata",
        ),
        (
            RESOLUTION_SET.replace(b'"resolutions": []', b'"resolutions": {}'),
            "resolutions metadata",
        ),
    ],
)
def test_rejects_invalid_envelope_before_replacing_resolution_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    content: bytes,
    message: str,
) -> None:
    destination = _resolution_set_path(tmp_path)
    existing_content = b"existing managed Resolution Set"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(existing_content)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(content))

    with pytest.raises(forecastbench_toolkit.ToolkitError, match=message):
        forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    assert destination.read_bytes() == existing_content


def test_accepts_opaque_resolution_rows_and_additional_envelope_fields(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    content = b"""{
  "forecast_due_date": "2026-07-19",
  "question_set": "2026-07-19-llm.json",
  "resolutions": [
    null,
    17,
    {"resolved": false, "resolution": null, "future_field": "accepted"},
    ["arbitrary", "row"]
  ],
  "additional_envelope_field": {"compatible": true}
}
"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(content))

    result = forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    assert result.path.read_bytes() == content


@pytest.mark.parametrize(
    "existing_content", [b"older published content", RESOLUTION_SET]
)
def test_success_always_replaces_existing_resolution_set(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    existing_content: bytes,
) -> None:
    destination = _resolution_set_path(tmp_path)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(existing_content)
    original_inode = destination.stat().st_ino
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(RESOLUTION_SET))

    result = forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    assert result.status is forecastbench_toolkit.DownloadStatus.DOWNLOADED
    assert destination.read_bytes() == RESOLUTION_SET
    assert destination.stat().st_ino != original_inode


@pytest.mark.parametrize("existing_content", [None, b"existing managed Resolution Set"])
def test_source_failure_preserves_existing_resolution_set_or_creates_nothing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    existing_content: bytes | None,
) -> None:
    destination = _resolution_set_path(tmp_path)
    if existing_content is not None:
        destination.parent.mkdir(parents=True)
        destination.write_bytes(existing_content)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FailingGitHubSource())

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="HTTP 503"):
        forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    if existing_content is None:
        assert not (tmp_path / ".forecastbench").exists()
    else:
        assert destination.read_bytes() == existing_content


def test_atomic_replace_failure_preserves_resolution_set_and_leaves_no_partial(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = _resolution_set_path(tmp_path)
    existing_content = b"existing managed Resolution Set"
    destination.parent.mkdir(parents=True)
    destination.write_bytes(existing_content)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(_download, "_source", FakeGitHubSource(RESOLUTION_SET))

    def fail_replace(source: Path, destination: Path) -> None:
        raise OSError(f"could not replace {source} with {destination}")

    monkeypatch.setattr(_download.os, "replace", fail_replace)

    with pytest.raises(forecastbench_toolkit.ToolkitError, match="Could not install"):
        forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    assert destination.read_bytes() == existing_content
    assert list(destination.parent.iterdir()) == [destination]


def test_github_download_identifies_the_installed_toolkit_version(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    requests: list[Request] = []

    class CannedResponse:
        status = 200

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *exc_info: object) -> None:
            return None

        def read(self) -> bytes:
            return RESOLUTION_SET

    def fake_urlopen(request: Request, timeout: float) -> CannedResponse:
        requests.append(request)
        return CannedResponse()

    monkeypatch.setattr(_download, "urlopen", fake_urlopen)

    forecastbench_toolkit.download_resolution_set(date(2026, 7, 19))

    [request] = requests
    assert request.full_url.startswith("https://raw.githubusercontent.com/")
    assert request.full_url.endswith(
        "/forecastbench-datasets/main/datasets/resolution_sets/"
        "2026-07-19_resolution_set.json"
    )
    assert request.get_header("User-agent") == (
        f"forecastbench-toolkit/{version('forecastbench-toolkit')}"
    )
