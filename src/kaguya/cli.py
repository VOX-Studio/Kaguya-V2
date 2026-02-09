"""Command-line interface for Kaguya."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from kaguya.doctor import main as doctor_main


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kaguya", description="Kaguya V2 utilities")
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Run the environment diagnostic report.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.doctor:
        return doctor_main()

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
