#!/usr/bin/env python3
"""
gather.py — Download every alpha on your WorldQuant Brain account to a CSV.

Usage
-----
    python gather.py                       # all alphas -> alphas_inventory.csv
    python gather.py --out mine.csv
    python gather.py --status UNSUBMITTED  # only unsubmitted
    python gather.py --region USA          # only USA alphas

Credentials: BRAIN_EMAIL / BRAIN_PASSWORD env vars, ~/.brain_credentials, or prompt.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from typing import Any, Dict, List

from brain_client import BrainClient

# Columns pulled from each alpha record.
IS_METRICS = ["sharpe", "fitness", "turnover", "returns", "drawdown", "margin"]


def flatten(alpha: Dict[str, Any]) -> Dict[str, Any]:
    settings = alpha.get("settings", {}) or {}
    is_stats = alpha.get("is", {}) or {}
    row = {
        "alpha_id": alpha.get("id", ""),
        "status": alpha.get("status", ""),
        "expression": (alpha.get("regular") or {}).get("code", "")
        if isinstance(alpha.get("regular"), dict)
        else alpha.get("regular", ""),
        "region": settings.get("region", ""),
        "universe": settings.get("universe", ""),
        "delay": settings.get("delay", ""),
        "neutralization": settings.get("neutralization", ""),
        "dateCreated": alpha.get("dateCreated", ""),
    }
    for m in IS_METRICS:
        row[m] = is_stats.get(m, "")
    return row


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download all alphas from your Brain account.")
    parser.add_argument("--out", default="alphas_inventory.csv", help="Output CSV path.")
    parser.add_argument("--status", help="Filter by status, e.g. UNSUBMITTED, ACTIVE.")
    parser.add_argument("--region", help="Filter by region, e.g. USA.")
    parser.add_argument("--order", default="-dateCreated",
                        help="Sort order (default newest first).")
    args = parser.parse_args(argv)

    extra: Dict[str, Any] = {"order": args.order}
    if args.status:
        extra["status"] = args.status
    if args.region:
        extra["settings.region"] = args.region

    client = BrainClient(
        email=os.environ.get("BRAIN_EMAIL"),
        password=os.environ.get("BRAIN_PASSWORD"),
    )
    client.authenticate()
    print("Authenticated. Fetching alphas...", flush=True)

    alphas = client.get_all_alphas(extra_params=extra)
    print(f"Fetched {len(alphas)} alpha(s).")

    if not alphas:
        print("No alphas found for those filters.")
        return 0

    rows = [flatten(a) for a in alphas]
    fieldnames = (
        ["alpha_id", "status", "expression", "region", "universe", "delay",
         "neutralization", "dateCreated"]
        + IS_METRICS
    )
    with open(args.out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows -> {args.out}")

    # Quick leaderboard.
    ranked = [r for r in rows if r["sharpe"] not in ("", None)]
    ranked.sort(key=lambda r: float(r["sharpe"]), reverse=True)
    if ranked:
        print("\nTop alphas by Sharpe:")
        for r in ranked[:10]:
            print(f"  {r['sharpe']:>7}  fit={r['fitness']:>6}  {r['status']:<12}  "
                  f"{r['alpha_id']}  {str(r['expression'])[:45]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
