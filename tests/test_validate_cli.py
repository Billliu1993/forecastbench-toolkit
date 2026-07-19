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
