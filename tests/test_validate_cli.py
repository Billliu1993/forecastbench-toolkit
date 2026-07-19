from __future__ import annotations

from pathlib import Path

import pytest

import forecastbench_toolkit
from forecastbench_toolkit import cli


def test_validate_prints_passing_status_and_artifact_path(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    forecast_set_path = tmp_path / "2026-07-19.acme_inc.1.json"
    artifact_path = tmp_path / "2026-07-19.acme_inc.1.validation.md"
    validated_paths: list[str | Path] = []

    def validate(path: str | Path) -> forecastbench_toolkit.ValidationResult:
        validated_paths.append(path)
        return forecastbench_toolkit.ValidationResult(
            forecastbench_toolkit.ValidationStatus.PASS,
            artifact_path,
        )

    monkeypatch.setattr(forecastbench_toolkit, "validate", validate)

    exit_code = cli.main(["validate", str(forecast_set_path)])

    assert exit_code == 0
    assert validated_paths == [forecast_set_path]
    assert capsys.readouterr().out == f"PASS {artifact_path}\n"


@pytest.mark.parametrize(
    ("status", "expected_exit_code"),
    [
        (forecastbench_toolkit.ValidationStatus.PASS_WITH_WARNINGS, 0),
        (forecastbench_toolkit.ValidationStatus.FAIL, 1),
    ],
)
def test_validate_maps_completed_status_to_exit_code(
    status: forecastbench_toolkit.ValidationStatus,
    expected_exit_code: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    artifact_path = tmp_path / "forecast.validation.md"

    def validate(path: str | Path) -> forecastbench_toolkit.ValidationResult:
        assert path == Path("forecast.json")
        return forecastbench_toolkit.ValidationResult(status, artifact_path)

    monkeypatch.setattr(forecastbench_toolkit, "validate", validate)

    exit_code = cli.main(["validate", "forecast.json"])

    assert exit_code == expected_exit_code
    assert capsys.readouterr().out == f"{status} {artifact_path}\n"


def test_validate_maps_operational_failure_to_exit_code_two(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def validate(path: str | Path) -> forecastbench_toolkit.ValidationResult:
        assert path == Path("forecast.json")
        raise forecastbench_toolkit.ToolkitError("artifact store is unavailable")

    monkeypatch.setattr(forecastbench_toolkit, "validate", validate)

    exit_code = cli.main(["validate", "forecast.json"])

    assert exit_code == 2
    assert capsys.readouterr().err == "ERROR artifact store is unavailable\n"
