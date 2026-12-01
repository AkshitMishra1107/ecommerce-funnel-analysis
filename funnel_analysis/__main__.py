"""Command-line entry point for the ecommerce funnel."""

import argparse
from pathlib import Path

import duckdb

from . import analyze, write_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze an ecommerce event funnel.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Analyze a canonical event CSV and write aggregate reports.")
    run.add_argument("--input", required=True, type=Path, help="Path to the canonical event CSV.")
    run.add_argument("--output", required=True, type=Path, help="Directory for the aggregate reports.")
    arguments = parser.parse_args()

    try:
        summary = analyze(arguments.input)
        write_report(summary, arguments.output)
    except (ValueError, OSError, duckdb.Error) as error:
        parser.exit(1, f"Funnel analysis failed: {error}\n")
    print(f"Wrote funnel analysis to {arguments.output.resolve()}")


if __name__ == "__main__":
    main()
