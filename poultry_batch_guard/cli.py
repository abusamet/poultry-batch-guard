# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Command line interface for poultry-batch-guard."""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .core import audit, load_batches, load_daily
from .report import render_csv, render_json, render_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="poultry-batch-guard",
        description="Offline poultry batch audit from your own CSV records. "
                    "No veterinary advice; thresholds are operator settings.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("audit", help="audit batches against daily rows")
    run.add_argument("--batches", required=True)
    run.add_argument("--daily", required=True)
    run.add_argument("--as-of", default=date.today().isoformat())
    run.add_argument("--format", choices=["text", "json", "csv"], default="text")
    run.add_argument("--lang", choices=["en", "bn"], default="en")
    run.add_argument("--mortality-warn-pct", type=float, default=5.0)
    run.add_argument("--mortality-limit-pct", type=float, default=10.0)
    run.add_argument("--strict", action="store_true",
                     help="exit 2 when any batch verdict is CRITICAL")
    args = parser.parse_args(argv)

    batches = load_batches(args.batches)
    daily = load_daily(args.daily)
    results = audit(batches, daily, date.fromisoformat(args.as_of),
                    mortality_warn_pct=args.mortality_warn_pct,
                    mortality_limit_pct=args.mortality_limit_pct)
    if args.format == "json":
        print(render_json(results, daily))
    elif args.format == "csv":
        print(render_csv(results, daily))
    else:
        print(render_text(results, daily, args.lang))
    if args.strict and any(r.verdict == "CRITICAL" for r in results):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
