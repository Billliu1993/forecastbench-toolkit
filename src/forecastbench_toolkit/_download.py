from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from http.client import HTTPException
from pathlib import Path
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ._errors import ToolkitError

_QUESTION_SET_BASE_URL = (
    "https://raw.githubusercontent.com/forecastingresearch/"
    "forecastbench-datasets/main/datasets/question_sets/"
)
_LATEST_QUESTION_SET_URL = f"{_QUESTION_SET_BASE_URL}latest-llm.json"
_QUESTION_SET_STORE = Path(".forecastbench/datasets/question_sets")
_RESOLUTION_SET_BASE_URL = (
    "https://raw.githubusercontent.com/forecastingresearch/"
    "forecastbench-datasets/main/datasets/resolution_sets/"
)
_RESOLUTION_SET_STORE = Path(".forecastbench/datasets/resolution_sets")
_INVALID_LATEST_POINTER = (
    "The GitHub latest pointer does not identify a canonical Question Set"
)


class DownloadStatus(StrEnum):
    DOWNLOADED = "DOWNLOADED"
    ALREADY_PRESENT = "ALREADY_PRESENT"


@dataclass(frozen=True, slots=True)
class QuestionSetDownload:
    status: DownloadStatus
    path: Path


@dataclass(frozen=True, slots=True)
class ResolutionSetDownload:
    status: DownloadStatus
    path: Path


class _ArtifactSource(Protocol):
    def get_latest_question_set_name(self) -> bytes: ...

    def download_question_set(self, canonical_name: str) -> bytes: ...

    def download_resolution_set(self, canonical_name: str) -> bytes: ...


class _GitHubSource:
    def get_latest_question_set_name(self) -> bytes:
        return self._download(
            _LATEST_QUESTION_SET_URL,
            description="the latest Question Set pointer",
        )

    def download_question_set(self, canonical_name: str) -> bytes:
        return self._download(
            f"{_QUESTION_SET_BASE_URL}{canonical_name}",
            description=f"Question Set {canonical_name}",
        )

    def download_resolution_set(self, canonical_name: str) -> bytes:
        return self._download(
            f"{_RESOLUTION_SET_BASE_URL}{canonical_name}",
            description=f"Resolution Set {canonical_name}",
        )

    def _download(self, url: str, *, description: str) -> bytes:
        request = Request(url, headers={"User-Agent": "forecastbench-toolkit/0.1.0"})
        try:
            with urlopen(request, timeout=30) as response:
                if response.status != 200:
                    raise ToolkitError(
                        f"GitHub returned HTTP {response.status} while downloading "
                        f"{description}"
                    )
                return response.read()
        except ToolkitError:
            raise
        except HTTPError as error:
            raise ToolkitError(
                f"GitHub returned HTTP {error.code} while downloading {description}"
            ) from error
        except (HTTPException, URLError, OSError) as error:
            raise ToolkitError(
                f"Could not download {description} from GitHub"
            ) from error


_source: _ArtifactSource = _GitHubSource()


def download_question_set(
    forecast_due_date: date | None = None,
) -> QuestionSetDownload:
    """Download a Question Set into the current Forecast Workspace."""
    try:
        workspace = Path.cwd()
    except OSError as error:
        raise ToolkitError(
            "Could not determine the current Forecast Workspace"
        ) from error

    if forecast_due_date is None:
        latest_pointer = _source.get_latest_question_set_name()
        canonical_name = _verified_latest_pointer(latest_pointer)
    else:
        canonical_name = f"{forecast_due_date.isoformat()}-llm.json"
    content = _source.download_question_set(canonical_name)
    embedded_name = _verified_canonical_name(content)
    if embedded_name != canonical_name:
        raise ToolkitError(
            "The downloaded Question Set identity does not match the requested round"
        )
    destination = workspace / _QUESTION_SET_STORE / canonical_name
    status = _install_atomically(content, destination)
    return QuestionSetDownload(status, destination)


def download_resolution_set(forecast_due_date: date) -> ResolutionSetDownload:
    """Download a Resolution Set into the current Forecast Workspace."""
    try:
        workspace = Path.cwd()
    except OSError as error:
        raise ToolkitError(
            "Could not determine the current Forecast Workspace"
        ) from error

    canonical_name = f"{forecast_due_date.isoformat()}_resolution_set.json"
    content = _source.download_resolution_set(canonical_name)
    _verify_resolution_set_round(content, forecast_due_date)
    destination = workspace / _RESOLUTION_SET_STORE / canonical_name
    _replace_atomically(content, destination)
    return ResolutionSetDownload(DownloadStatus.DOWNLOADED, destination)


def _verified_latest_pointer(content: bytes) -> str:
    suffix = "-llm.json"
    try:
        canonical_name = content.decode("utf-8").strip()
        forecast_due_date = canonical_name.removesuffix(suffix)
        parsed_due_date = date.fromisoformat(forecast_due_date)
    except (UnicodeDecodeError, ValueError) as error:
        raise ToolkitError(_INVALID_LATEST_POINTER) from error
    if (
        not canonical_name.endswith(suffix)
        or not forecast_due_date
        or parsed_due_date.isoformat() != forecast_due_date
        or canonical_name != f"{forecast_due_date}{suffix}"
    ):
        raise ToolkitError(_INVALID_LATEST_POINTER)
    return canonical_name


def _verified_canonical_name(content: bytes) -> str:
    try:
        document = json.loads(content, parse_constant=_reject_non_standard_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise ToolkitError(
            "The downloaded Question Set is not readable JSON"
        ) from error

    if not isinstance(document, dict):
        raise ToolkitError("The downloaded Question Set must be a JSON object")

    forecast_due_date = document.get("forecast_due_date")
    question_set = document.get("question_set")
    questions = document.get("questions")
    if not isinstance(forecast_due_date, str) or not forecast_due_date:
        raise ToolkitError(
            "The downloaded Question Set has invalid forecast_due_date metadata"
        )
    if not isinstance(question_set, str) or not question_set:
        raise ToolkitError(
            "The downloaded Question Set has invalid question_set metadata"
        )
    if not isinstance(questions, list):
        raise ToolkitError("The downloaded Question Set has invalid questions metadata")

    try:
        parsed_due_date = date.fromisoformat(forecast_due_date)
    except ValueError as error:
        raise ToolkitError(
            "The downloaded Question Set has an invalid forecast due date"
        ) from error
    if parsed_due_date.isoformat() != forecast_due_date:
        raise ToolkitError(
            "The downloaded Question Set has a non-canonical forecast due date"
        )

    expected_name = f"{forecast_due_date}-llm.json"
    if question_set != expected_name:
        raise ToolkitError(
            "The downloaded Question Set metadata does not identify its canonical filename"
        )
    return expected_name


def _verify_resolution_set_round(content: bytes, requested_due_date: date) -> None:
    try:
        document = json.loads(content, parse_constant=_reject_non_standard_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise ToolkitError(
            "The downloaded Resolution Set is not readable JSON"
        ) from error

    if not isinstance(document, dict):
        raise ToolkitError("The downloaded Resolution Set must be a JSON object")

    forecast_due_date = document.get("forecast_due_date")
    if not isinstance(forecast_due_date, str) or not forecast_due_date:
        raise ToolkitError(
            "The downloaded Resolution Set has invalid forecast_due_date metadata"
        )
    try:
        parsed_due_date = date.fromisoformat(forecast_due_date)
    except ValueError as error:
        raise ToolkitError(
            "The downloaded Resolution Set has an invalid forecast due date"
        ) from error
    if parsed_due_date.isoformat() != forecast_due_date:
        raise ToolkitError(
            "The downloaded Resolution Set has a non-canonical forecast due date"
        )
    if parsed_due_date != requested_due_date:
        raise ToolkitError(
            "The downloaded Resolution Set identity does not match the requested round"
        )
    expected_question_set = f"{forecast_due_date}-llm.json"
    if document.get("question_set") != expected_question_set:
        raise ToolkitError(
            "The downloaded Resolution Set has invalid question_set metadata"
        )
    if not isinstance(document.get("resolutions"), list):
        raise ToolkitError(
            "The downloaded Resolution Set has invalid resolutions metadata"
        )


def _reject_non_standard_constant(value: str) -> object:
    raise ValueError(f"Non-standard JSON constant: {value}")


def _install_atomically(content: bytes, destination: Path) -> DownloadStatus:
    temporary_path: Path | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "wb") as temporary_file:
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        while True:
            try:
                os.link(temporary_path, destination)
            except FileExistsError:
                try:
                    existing_content = destination.read_bytes()
                except FileNotFoundError as error:
                    try:
                        destination.lstat()
                    except FileNotFoundError:
                        continue
                    raise ToolkitError(
                        f"Could not install the Question Set at {destination}"
                    ) from error
                if existing_content == content:
                    return DownloadStatus.ALREADY_PRESENT
                raise ToolkitError(
                    "A Question Set already exists with different content at "
                    f"{destination}"
                )
            else:
                return DownloadStatus.DOWNLOADED
    except OSError as error:
        raise ToolkitError(
            f"Could not install the Question Set at {destination}"
        ) from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass


def _replace_atomically(content: bytes, destination: Path) -> None:
    temporary_path: Path | None = None
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "wb") as temporary_file:
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, destination)
        temporary_path = None
    except OSError as error:
        raise ToolkitError(
            f"Could not install the Resolution Set at {destination}"
        ) from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
