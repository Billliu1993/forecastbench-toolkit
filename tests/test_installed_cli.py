from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

QUESTION_SET = {
    "forecast_due_date": "2026-07-19",
    "question_set": "2026-07-19-llm.json",
    "questions": [
        {
            "id": "market-1",
            "source": "manifold",
            "resolution_dates": "N/A",
        },
        {
            "id": "DATA",
            "source": "yfinance",
            "resolution_dates": ["2026-07-26", "2026-08-18"],
        },
    ],
}

RESOLUTION_SET = {
    "forecast_due_date": "2026-07-19",
    "question_set": "2026-07-19-llm.json",
    "resolutions": [],
}

QUESTION_DIFFICULTY = [
    {
        "forecast_due_date": "2026-07-12",
        "source": "manifold",
        "id": "market-0",
        "horizon": None,
        "leaderboard_type": "tournament",
        "question_fixed_effect": 0.2,
    }
]

FORECAST_SET = {
    "organization": "ACME, Inc.",
    "model": "Example Model",
    "model_organization": "Example Lab",
    "question_set": "2026-07-19-llm.json",
    "forecasts": [
        {
            "id": "market-1",
            "source": "manifold",
            "forecast": 0.4,
            "resolution_date": None,
        },
        {
            "id": "DATA",
            "source": "yfinance",
            "forecast": 0.6,
            "resolution_date": "2026-07-26",
        },
        {
            "id": "DATA",
            "source": "yfinance",
            "forecast": 0.7,
            "resolution_date": "2026-08-18",
        },
    ],
}


@dataclass(frozen=True)
class InstalledToolkit:
    fbtk: Path
    python: Path
    prefix: Path


@pytest.fixture(scope="session")
def installed_toolkit(tmp_path_factory: pytest.TempPathFactory) -> InstalledToolkit:
    project_root = Path(__file__).parents[1]
    temporary_root = tmp_path_factory.mktemp("installed-toolkit")
    distribution_store = temporary_root / "dist"
    prefix = temporary_root / "environment"
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("The installation smoke test requires uv")

    _run(
        [
            uv,
            "build",
            "--wheel",
            "--no-build-logs",
            "--out-dir",
            str(distribution_store),
            str(project_root),
        ]
    )
    wheels = list(distribution_store.glob("forecastbench_toolkit-*.whl"))
    assert len(wheels) == 1

    _run(
        [
            uv,
            "venv",
            "--python",
            sys.executable,
            "--no-python-downloads",
            str(prefix),
        ]
    )
    python = prefix / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    fbtk = prefix / ("Scripts/fbtk.exe" if os.name == "nt" else "bin/fbtk")
    _run(
        [
            uv,
            "pip",
            "install",
            "--python",
            str(python),
            "--no-index",
            "--no-deps",
            str(wheels[0]),
        ]
    )
    return InstalledToolkit(fbtk=fbtk, python=python, prefix=prefix)


def test_installed_command_uses_only_the_current_forecast_workspace(
    installed_toolkit: InstalledToolkit,
    tmp_path: Path,
) -> None:
    project_root = Path(__file__).parents[1]
    forecast_repository = tmp_path / "unrelated-forecasting-repository"
    forecast_repository.mkdir()
    (forecast_repository / "pyproject.toml").write_text(
        '[project]\nname = "example-forecaster"\nversion = "0.0.0"\n',
        encoding="utf-8",
    )
    network_stub = tmp_path / "network-stub"
    _write_network_stub(network_stub)
    environment = os.environ.copy()
    environment.pop("PYTHONHOME", None)
    environment.pop("VIRTUAL_ENV", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = str(network_stub)

    assert not (project_root / ".forecastbench").exists()
    assert not (installed_toolkit.prefix / ".forecastbench").exists()

    latest_download = _run(
        [str(installed_toolkit.fbtk), "download", "question"],
        cwd=forecast_repository,
        env=environment,
    )
    question_set_path = (
        forecast_repository
        / ".forecastbench"
        / "datasets"
        / "question_sets"
        / "2026-07-19-llm.json"
    )
    assert latest_download.stdout == f"DOWNLOADED {question_set_path}\n"
    assert json.loads(question_set_path.read_bytes()) == QUESTION_SET

    historical_download = _run(
        [
            str(installed_toolkit.fbtk),
            "download",
            "question",
            "--date",
            "2026-07-19",
        ],
        cwd=forecast_repository,
        env=environment,
    )
    assert historical_download.stdout == f"ALREADY_PRESENT {question_set_path}\n"

    resolution_download = _run(
        [
            str(installed_toolkit.fbtk),
            "download",
            "resolution",
            "--date",
            "2026-07-19",
        ],
        cwd=forecast_repository,
        env=environment,
    )
    resolution_set_path = (
        forecast_repository
        / ".forecastbench"
        / "datasets"
        / "resolution_sets"
        / "2026-07-19_resolution_set.json"
    )
    assert resolution_download.stdout == f"DOWNLOADED {resolution_set_path}\n"
    assert json.loads(resolution_set_path.read_bytes()) == RESOLUTION_SET

    forecast_set_path = forecast_repository / "2026-07-19.acme_inc.1.json"
    forecast_set_path.write_text(json.dumps(FORECAST_SET), encoding="utf-8")
    validation = _run(
        [str(installed_toolkit.fbtk), "validate", forecast_set_path.name],
        cwd=forecast_repository,
        env=environment,
    )
    artifact_path = (
        forecast_repository
        / ".forecastbench"
        / "validation"
        / "2026-07-19.acme_inc.1.validation.md"
    )
    assert validation.stdout == f"PASS {artifact_path}\n"
    artifact = artifact_path.read_text(encoding="utf-8")
    assert "Status: PASS" in artifact
    assert f"- Forecast Set Path: {forecast_set_path}" in artifact
    assert f"- Question Set Path: {question_set_path}" in artifact

    grading = _run(
        [str(installed_toolkit.fbtk), "grade", forecast_set_path.name],
        cwd=forecast_repository,
        env=environment,
    )
    grading_artifact_path = (
        forecast_repository
        / ".forecastbench"
        / "grading"
        / "2026-07-19.acme_inc.1.grading.md"
    )
    assert grading.stdout == f"GRADED {grading_artifact_path}\n"
    question_difficulty_path = (
        forecast_repository
        / ".forecastbench"
        / "datasets"
        / "question_fixed_effects"
        / "question_fixed_effects.tournament_leaderboard.json"
    )
    assert json.loads(question_difficulty_path.read_bytes()) == QUESTION_DIFFICULTY
    assert "- Question Difficulty Refresh: UPDATED" in (
        grading_artifact_path.read_text(encoding="utf-8")
    )

    assert not (project_root / ".forecastbench").exists()
    assert not (installed_toolkit.prefix / ".forecastbench").exists()


def test_installed_distribution_has_the_supported_public_surface_and_no_dependencies(
    installed_toolkit: InstalledToolkit,
) -> None:
    verification = _run(
        [
            str(installed_toolkit.python),
            "-c",
            (
                "import importlib.metadata as metadata; import sys; "
                "import forecastbench_toolkit as toolkit; "
                "distribution = metadata.distribution('forecastbench-toolkit'); "
                "assert sys.version_info >= (3, 12); "
                "assert distribution.requires is None; "
                "assert sorted(d.metadata['Name'] for d in metadata.distributions()) "
                "== ['forecastbench-toolkit']; "
                "assert toolkit.__all__ == "
                "['DownloadStatus', 'GradingResult', 'QuestionSetDownload', "
                "'QuestionType', 'QuestionTypeGrade', 'RefreshStatus', "
                "'ResolutionSetDownload', 'ScoredForecast', 'ToolkitError', "
                "'ValidationResult', 'ValidationStatus', "
                "'download_question_set', 'download_resolution_set', 'grade', "
                "'validate']; "
                "print(distribution.version)"
            ),
        ]
    )

    assert verification.stdout == "0.2.0\n"


def _write_network_stub(path: Path) -> None:
    path.mkdir()
    question_set = json.dumps(QUESTION_SET).encode()
    resolution_set = json.dumps(RESOLUTION_SET).encode()
    question_difficulty = json.dumps(QUESTION_DIFFICULTY).encode()
    (path / "sitecustomize.py").write_text(
        "from urllib import request\n"
        "\n"
        "class Response:\n"
        "    status = 200\n"
        "\n"
        "    def __init__(self, content):\n"
        "        self.content = content\n"
        "\n"
        "    def __enter__(self):\n"
        "        return self\n"
        "\n"
        "    def __exit__(self, *args):\n"
        "        return False\n"
        "\n"
        "    def read(self):\n"
        "        return self.content\n"
        "\n"
        "def urlopen(resource, timeout):\n"
        "    if resource.full_url.endswith('/latest-llm.json'):\n"
        "        return Response(b'2026-07-19-llm.json')\n"
        "    if resource.full_url.endswith('/2026-07-19_resolution_set.json'):\n"
        f"        return Response({resolution_set!r})\n"
        "    if resource.full_url == (\n"
        "        'https://raw.githubusercontent.com/forecastingresearch/'\n"
        "        'forecastbench-datasets/main/datasets/question_fixed_effects/'\n"
        "        'question_fixed_effects.tournament_leaderboard.json'\n"
        "    ):\n"
        f"        return Response({question_difficulty!r})\n"
        f"    return Response({question_set!r})\n"
        "\n"
        "request.urlopen = urlopen\n",
        encoding="utf-8",
    )


def _run(
    command: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
