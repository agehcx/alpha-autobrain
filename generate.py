#!/usr/bin/env python3
"""
generate.py — Generate many alpha expressions to feed into automate.py.

It expands a set of TEMPLATES over a list of FIELDS and lookback windows (DAYS).
Placeholders in a template:
    {f}   -> a data field        (e.g. close, volume, returns)
    {f2}  -> a second data field (for 2-field templates)
    {d}   -> a lookback window   (e.g. 5, 10, 20, 60)

Usage
-----
    python generate.py                       # built-in fields -> generated_alphas.txt
    python generate.py --out ideas.txt --max 200
    python generate.py --from-api --region USA --universe TOP3000 --n-fields 15
    python generate.py | python -            # (then run automate.py on the output file)

Then simulate them:
    python automate.py generated_alphas.txt
"""

from __future__ import annotations

import argparse
import itertools
import os
import sys
from typing import List

# --- Building blocks -------------------------------------------------------- #

# Price/volume fields that exist in essentially every equity region.
DEFAULT_FIELDS = ["close", "open", "high", "low", "volume", "vwap", "returns"]

DAYS = [5, 10, 20, 60]

# Each template is expanded across fields and (where it has {d}) lookbacks.
# Single-field templates use {f}; two-field templates also use {f2}.
TEMPLATES_1F = [
    "ts_rank({f}, {d})",
    "-ts_rank({f}, {d})",
    "ts_zscore({f}, {d})",
    "rank(ts_delta({f}, {d}))",
    "-rank(ts_delta({f}, {d}))",
    "{f} / ts_mean({f}, {d}) - 1",
    "ts_mean({f}, {d}) / ts_mean({f}, {d2}) - 1",
    "rank({f})",
    "-ts_std_dev({f}, {d})",
]

TEMPLATES_2F = [
    "-ts_corr(rank({f}), rank({f2}), {d})",
    "ts_corr({f}, {f2}, {d})",
    "rank({f}) - rank({f2})",
]


def expand(fields: List[str], days: List[int], max_count: int) -> List[str]:
    out: List[str] = []
    seen = set()

    def add(expr: str) -> None:
        if expr not in seen:
            seen.add(expr)
            out.append(expr)

    # Single-field templates.
    for tmpl, f in itertools.product(TEMPLATES_1F, fields):
        if "{d}" in tmpl:
            for d in days:
                # {d2} is a second, larger window for ratio templates.
                d2 = d * 3
                add(tmpl.format(f=f, d=d, d2=d2))
        else:
            add(tmpl.format(f=f))
        if len(out) >= max_count:
            return out[:max_count]

    # Two-field templates (distinct field pairs only).
    for tmpl in TEMPLATES_2F:
        for f, f2 in itertools.permutations(fields, 2):
            if "{d}" in tmpl:
                for d in days:
                    add(tmpl.format(f=f, f2=f2, d=d))
            else:
                add(tmpl.format(f=f, f2=f2))
            if len(out) >= max_count:
                return out[:max_count]

    return out[:max_count]


def fields_from_api(region: str, universe: str, delay: int, n_fields: int) -> List[str]:
    from brain_client import BrainClient

    client = BrainClient(
        email=os.environ.get("BRAIN_EMAIL"),
        password=os.environ.get("BRAIN_PASSWORD"),
    )
    client.authenticate()
    raw = client.get_datafields(
        region=region, delay=delay, universe=universe,
        data_type="MATRIX", limit=n_fields,
    )
    ids = [f["id"] for f in raw if f.get("id")]
    print(f"Pulled {len(ids)} data fields from the API.", file=sys.stderr)
    return ids or DEFAULT_FIELDS


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate alpha expressions.")
    parser.add_argument("--out", default="generated_alphas.txt", help="Output file.")
    parser.add_argument("--max", type=int, default=100, help="Max expressions to generate.")
    parser.add_argument("--from-api", action="store_true",
                        help="Pull real data fields from your account instead of the builtin list.")
    parser.add_argument("--region", default="USA")
    parser.add_argument("--universe", default="TOP3000")
    parser.add_argument("--delay", type=int, default=1)
    parser.add_argument("--n-fields", type=int, default=12,
                        help="How many API data fields to use (with --from-api).")
    args = parser.parse_args(argv)

    if args.from_api:
        fields = fields_from_api(args.region, args.universe, args.delay, args.n_fields)
    else:
        fields = DEFAULT_FIELDS

    exprs = expand(fields, DAYS, args.max)

    with open(args.out, "w") as fh:
        fh.write("# Auto-generated alpha expressions. Run: python automate.py "
                 f"{args.out}\n")
        for e in exprs:
            fh.write(e + "\n")

    print(f"Generated {len(exprs)} expressions -> {args.out}")
    print(f"Next:  python automate.py {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
