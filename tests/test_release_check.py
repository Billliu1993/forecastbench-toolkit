from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest


def test_release_check_requires_an_explicit_version(tmp_path: Path) -> None:
    result, build_marker = _run_release_check(tmp_path)

    assert result.returncode != 0
    assert "RELEASE_VERSION is required" in result.stderr
    assert not build_marker.exists()


def test_release_check_rejects_a_version_that_differs_from_the_package(
    tmp_path: Path,
) -> None:
    result, build_marker = _run_release_check(tmp_path, release_version="9.9.9")

    assert result.returncode != 0
    assert "RELEASE_VERSION 9.9.9 does not match package version 0.1.0" in result.stderr
    assert "uv version 9.9.9" in result.stderr
    assert not build_marker.exists()


def test_release_check_preserves_a_package_version_read_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    executable_directory = tmp_path / "bin"
    executable_directory.mkdir()
    uv = executable_directory / "uv"
    uv.write_text(
        '#!/bin/sh\necho "error: simulated locked package metadata failure" >&2\nexit 2\n',
        encoding="utf-8",
    )
    uv.chmod(0o755)
    monkeypatch.setenv(
        "PATH",
        f"{executable_directory}{os.pathsep}{os.environ['PATH']}",
    )

    result, build_marker = _run_release_check(
        tmp_path,
        release_version="0.1.0",
    )

    assert result.returncode != 0
    assert "error: simulated locked package metadata failure" in result.stderr
    assert "does not match package version" not in result.stderr
    assert not build_marker.exists()


def test_release_check_runs_the_build_for_the_matching_package_version() -> None:
    project_root = Path(__file__).parents[1]
    make = shutil.which("make")
    assert make is not None
    environment = _make_environment()
    environment["PYTEST_ADDOPTS"] = f"--ignore={Path(__file__).resolve()}"

    result = subprocess.run(
        [make, "release-check", "RELEASE_VERSION=0.1.0"],
        cwd=project_root,
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def _run_release_check(
    tmp_path: Path,
    release_version: str | None = None,
) -> tuple[subprocess.CompletedProcess[str], Path]:
    project_root = Path(__file__).parents[1]
    make = shutil.which("make")
    assert make is not None
    build_marker = tmp_path / "build-invocation"
    make_stub = tmp_path / "make"
    make_stub.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" > "$BUILD_MARKER"\n',
        encoding="utf-8",
    )
    make_stub.chmod(0o755)
    environment = _make_environment()
    environment["BUILD_MARKER"] = str(build_marker)
    command = [make, "release-check", f"MAKE={make_stub}"]
    if release_version is not None:
        command.append(f"RELEASE_VERSION={release_version}")

    result = subprocess.run(
        command,
        cwd=project_root,
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )
    return result, build_marker


def _make_environment() -> dict[str, str]:
    environment = os.environ.copy()
    for variable in (
        "GNUMAKEFLAGS",
        "MAKEFLAGS",
        "MAKEOVERRIDES",
        "MFLAGS",
        "RELEASE_VERSION",
    ):
        environment.pop(variable, None)
    return environment
