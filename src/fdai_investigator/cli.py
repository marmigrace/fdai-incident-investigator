"""Command line: list scenarios, replay one, print the report."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from datetime import datetime

from .investigator import investigate
from .models import parse_ts
from .scenarios import SCENARIOS, load_scenario
from .telemetry import QueryError


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fdai-investigate", description="Read-only replay of a recorded scenario.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list the fixed scenarios")
    run = sub.add_parser("investigate", help="investigate one recorded scenario")
    run.add_argument("scenario", choices=SCENARIOS)
    run.add_argument("--start", help="window start, ISO-8601 with offset (default: the alert window)")
    run.add_argument("--end", help="window end, ISO-8601 with offset")
    run.add_argument("--format", choices=("text", "json"), default="text")
    args = p.parse_args(argv)

    if args.cmd == "list":
        print("\n".join(SCENARIOS))
        return 0
    try:
        alert, telemetry = load_scenario(args.scenario)
        start: datetime = parse_ts(args.start) if args.start else alert.start
        end: datetime = parse_ts(args.end) if args.end else alert.end
        report = investigate(replace(alert, start=start, end=end), telemetry)
    except (QueryError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report.to_dict(), indent=2, sort_keys=True) if args.format == "json" else report.render())
    return 0
