from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

import forecastbench_toolkit as toolkit


def main(arguments: Sequence[str] | None = None) -> int:
    parser = _parser()
    options = parser.parse_args(arguments)

    try:
        if options.command == "validate":
            result = toolkit.validate(options.forecast_set)
            print(result.status, result.artifact_path)
            return 0
        else:
            result = toolkit.download_question_set()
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
    artifacts.add_parser("question")
    validate = commands.add_parser("validate")
    validate.add_argument("forecast_set", type=Path)
    return parser
