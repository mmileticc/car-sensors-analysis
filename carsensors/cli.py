"""Command line entry: python analyze_session.py <session folder> [--out DIR] [--no-plots] [--lang sr|en]."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import i18n, plots, report
from .pipeline import analyze


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze one CarSensorsTestApp session.")
    parser.add_argument("session", type=Path, help="session folder (contains session.json)")
    parser.add_argument("--out", type=Path, default=None,
                        help="output folder (default: output/<session name> next to this project)")
    parser.add_argument("--no-plots", action="store_true", help="skip the figures")
    parser.add_argument("--lang", choices=i18n.LANGUAGES, default="sr", help="language of the report and figures")
    args = parser.parse_args(argv)
    i18n.set_language(args.lang)

    try:
        result = analyze(args.session)
    except ValueError as error:
        print(f"Analysis not possible: {error}")
        return 1
    out = args.out or Path(__file__).resolve().parent.parent / "output" / result.session.name
    figures = [] if args.no_plots else plots.make_all(result, out)
    path = report.write_report(result, out, figures)
    print(f"Report: {path}")
    return 0
