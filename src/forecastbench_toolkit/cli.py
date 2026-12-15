from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import forecastbench_toolkit as toolkit


def main(arguments: Sequence[str] | None = None) -> int:
    parser = _parser()
    options = parser.parse_args(arguments)

    try:
        if options.command == "validate":
            result = toolkit.validate(options.forecast_set)
            print(result.status, result.artifact_path)
            return 1 if result.status is toolkit.ValidationStatus.FAIL else 0
        elif options.command == "grade":
            graded = toolkit.grade(options.forecast_set, refresh=options.refresh)
            print("GRADED", graded.artifact_path)
            return 0
        elif options.artifact == "resolution":
            result = toolkit.download_resolution_set(options.forecast_due_date)
        else:
            result = toolkit.download_question_set(options.forecast_due_date)
    except toolkit.ToolkitError as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(result.status, result.path)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fbtk")
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser("download")
    artifacts = download.add_subparsers(dest="artifact", required=True)
    question = artifacts.add_parser("question")
    question.add_argument("--date", dest="forecast_due_date", type=_forecast_due_date)
    resolution = artifacts.add_parser("resolution")
    resolution.add_argument(
        "--date",
        dest="forecast_due_date",
        type=_forecast_due_date,
        required=True,
    )
    validate = commands.add_parser("validate")
    validate.add_argument("forecast_set", type=Path)
    grade = commands.add_parser("grade")
    grade.add_argument("--no-refresh", dest="refresh", action="store_false")
    grade.add_argument("forecast_set", type=Path)
    return parser


def _forecast_due_date(value: str) -> date:
    try:
        forecast_due_date = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD syntax") from error
    if forecast_due_date.isoformat() != value:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD syntax")
    return forecast_due_date
