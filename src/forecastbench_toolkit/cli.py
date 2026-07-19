from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import forecastbench_toolkit as toolkit


def main(arguments: Sequence[str] | None = None) -> int:
    parser = _parser()
    parser.parse_args(arguments)

    try:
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
    return parser
