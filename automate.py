#!/usr/bin/env python3
"""
automate.py — Batch-simulate many alpha expressions on WorldQuant Brain.

Reads a list of alpha expressions, submits them for simulation (a few in
parallel, since Brain limits concurrent slots), waits for each to finish,
pulls the key IS metrics, and writes everything to a CSV.

Usage
-----
    # one expression per line, '#' lines ignored
    python automate.py alphas.txt

    # JSON list of {"expression": "...", "settings": {...}} objects
    python automate.py alphas.json --json

    # tune concurrency / region / output
    python automate.py alphas.txt --workers 3 --region USA --out results.csv

Credentials: same priority as BrainClient
    direct env (BRAIN_EMAIL/BRAIN_PASSWORD) -> ~/.brain_credentials -> prompt.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from brain_client import BrainClient, BrainError

# Metrics pulled from alpha["is"] for the CSV (in column order).
IS_METRICS = [
    "sharpe",
    "fitness",
    "turnover",
    "returns",
    "drawdown",
    "margin",
    "longCount",
    "shortCount",
]

_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_alphas(path: str, as_json: bool) -> List[Dict[str, Any]]:
    """
    Return a list of {"expression": str, "settings": dict} items.

    Plain-text mode: one expression per line, blank/`#` lines skipped.
    JSON mode: a list of strings, or a list of {"expression", "settings"} dicts.
    """
    with open(path) as fh:
        if as_json:
            raw = json.load(fh)
            items = []
            for entry in raw:
                if isinstance(entry, str):
                    items.append({"expression": entry, "settings": {}})
                else:
                    items.append(
                        {
                            "expression": entry["expression"],
                            "settings": entry.get("settings", {}),
                        }
                    )
            return items

        items = []
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            items.append({"expression": line, "settings": {}})
        return items


def _save_pnl(client: BrainClient, alpha_id: str, pnl_dir: str) -> None:
    """Dump an alpha's PnL record set to its own CSV under pnl_dir/."""
    pnl = client.get_pnl(alpha_id)
    os.makedirs(pnl_dir, exist_ok=True)
    schema = pnl.get("schema", {}) or {}
    props = schema.get("properties", [])
    header = [p.get("name", p.get("title", f"col{i}")) for i, p in enumerate(props)] \
        if props else None
    records = pnl.get("records", [])
    out_path = os.path.join(pnl_dir, f"{alpha_id}.csv")
    with open(out_path, "w", newline="") as fh:
        writer = csv.writer(fh)
        if header:
            writer.writerow(header)
        for rec in records:
            writer.writerow(rec)


def _new_row(index: int, expression: str) -> Dict[str, Any]:
    row: Dict[str, Any] = {
        "index": index, "expression": expression, "alpha_id": "",
        "status": "", "seconds": "", "submitted": "", "error": "",
    }
    for m in IS_METRICS:
        row[m] = ""
    return row


def _finalize(
    client: BrainClient, row: Dict[str, Any], alpha_id: str, label: str,
    save_pnl: bool, pnl_dir: str, submit: bool, min_sharpe: float, min_fitness: float,
) -> None:
    """Fetch IS stats, optionally save PnL, optionally auto-submit. Mutates row."""
    alpha = client.get_alpha(alpha_id)
    is_stats = alpha.get("is", {}) or {}
    for m in IS_METRICS:
        row[m] = is_stats.get(m, "")

    if save_pnl and alpha_id:
        try:
            _save_pnl(client, alpha_id, pnl_dir)
            log(f"{label} PnL saved -> {pnl_dir}/{alpha_id}.csv")
        except Exception as exc:  # noqa: BLE001 - non-fatal
            log(f"{label} PnL fetch failed: {exc}")

    if submit and alpha_id:
        try:
            sharpe = float(row["sharpe"]) if row["sharpe"] != "" else 0.0
            fitness = float(row["fitness"]) if row["fitness"] != "" else 0.0
        except (TypeError, ValueError):
            sharpe = fitness = 0.0
        if sharpe >= min_sharpe and fitness >= min_fitness:
            log(f"{label} SUBMITTING (sharpe={sharpe} fitness={fitness})")
            result = client.submit_alpha(alpha_id)
            row["submitted"] = result.get("status", "SUBMITTED")
            log(f"{label} submit result: {row['submitted']}")
        else:
            row["submitted"] = "below-threshold"


def run_one(
    client: BrainClient,
    index: int,
    total: int,
    expression: str,
    settings: Dict[str, Any],
    save_pnl: bool = False,
    pnl_dir: str = "pnl",
    submit: bool = False,
    min_sharpe: float = 0.0,
    min_fitness: float = 0.0,
) -> Dict[str, Any]:
    """Simulate a single alpha (one slot each) and return a flat result row."""
    short = expression if len(expression) <= 60 else expression[:57] + "..."
    log(f"[{index}/{total}] submitting: {short}")
    started = time.time()
    row = _new_row(index, expression)

    try:
        sim = client.simulate(expression, settings=settings)
        sim.wait(verbose=False)
        row["alpha_id"] = sim.alpha_id or ""
        row["status"] = "OK"
        _finalize(client, row, sim.alpha_id, f"[{index}/{total}]",
                  save_pnl, pnl_dir, submit, min_sharpe, min_fitness)
        elapsed = time.time() - started
        row["seconds"] = round(elapsed, 1)
        log(f"[{index}/{total}] OK  {sim.alpha_id}  "
            f"sharpe={row['sharpe']}  fitness={row['fitness']}  ({elapsed:.0f}s)")
    except (BrainError, Exception) as exc:  # noqa: BLE001 - record, keep going
        row["status"] = "ERROR"
        row["error"] = str(exc)
        row["seconds"] = round(time.time() - started, 1)
        log(f"[{index}/{total}] ERROR ({time.time() - started:.0f}s): {exc}")

    return row


def run_batch(
    client: BrainClient,
    jobs: List[tuple],
    total: int,
    save_pnl: bool = False,
    pnl_dir: str = "pnl",
    submit: bool = False,
    min_sharpe: float = 0.0,
    min_fitness: float = 0.0,
) -> List[Dict[str, Any]]:
    """
    Simulate up to ~10 alphas in ONE slot (multi-sim). ~10x faster.

    ``jobs`` is a list of (index, expression, settings).
    """
    lo, hi = jobs[0][0], jobs[-1][0]
    label = f"[batch {lo}-{hi}/{total}]"
    log(f"{label} submitting {len(jobs)} alphas in one slot...")
    started = time.time()

    items = [{"expression": e, "settings": s} for (_, e, s) in jobs]
    rows: List[Dict[str, Any]] = []
    try:
        results = client.simulate_multi(items)
    except (BrainError, Exception) as exc:  # noqa: BLE001 - whole batch failed
        log(f"{label} ERROR: {exc}")
        for (idx, expr, _) in jobs:
            row = _new_row(idx, expr)
            row["status"] = "ERROR"
            row["error"] = str(exc)
            rows.append(row)
        return rows

    elapsed = time.time() - started
    for (idx, expr, _), res in zip(jobs, results):
        row = _new_row(idx, expr)
        row["seconds"] = round(elapsed / len(jobs), 1)
        if res.get("status") != "OK" or not res.get("alpha_id"):
            row["status"] = "ERROR"
            row["error"] = res.get("error", "no alpha returned")
            log(f"[{idx}/{total}] ERROR: {row['error']}")
            rows.append(row)
            continue
        row["alpha_id"] = res["alpha_id"]
        row["status"] = "OK"
        try:
            _finalize(client, row, res["alpha_id"], f"[{idx}/{total}]",
                      save_pnl, pnl_dir, submit, min_sharpe, min_fitness)
            log(f"[{idx}/{total}] OK  {res['alpha_id']}  "
                f"sharpe={row['sharpe']}  fitness={row['fitness']}")
        except (BrainError, Exception) as exc:  # noqa: BLE001
            row["error"] = str(exc)
            log(f"[{idx}/{total}] stats fetch failed: {exc}")
        rows.append(row)

    log(f"{label} done — {len(jobs)} alphas in {elapsed:.0f}s "
        f"({elapsed / len(jobs):.0f}s each)")
    return rows


def build_client() -> BrainClient:
    email = os.environ.get("BRAIN_EMAIL")
    password = os.environ.get("BRAIN_PASSWORD")
    client = BrainClient(email=email, password=password)
    client.authenticate()
    log("Authenticated with WorldQuant Brain.")
    return client


def write_csv(out_path: str, rows: List[Dict[str, Any]]) -> None:
    fieldnames = (
        ["index", "expression", "alpha_id", "status", "seconds", "submitted"]
        + IS_METRICS
        + ["error"]
    )
    def _idx(r: Dict[str, Any]) -> int:
        try:
            return int(r.get("index", 0))
        except (TypeError, ValueError):
            return 0

    with open(out_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in sorted(rows, key=_idx):
            writer.writerow(row)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Batch-simulate alphas on WorldQuant Brain.")
    parser.add_argument("input", help="Path to alpha list (.txt or .json).")
    parser.add_argument("--json", action="store_true", help="Parse input as JSON.")
    parser.add_argument("--workers", type=int, default=1,
                        help="Concurrent simulations (default 1; most accounts allow "
                             "only 1 slot. Raise it only if your tier permits more).")
    parser.add_argument("--batch", type=int, default=1,
                        help="Pack N expressions into ONE slot via multi-sim "
                             "(default 1 = off; requires Consultant tier).")
    parser.add_argument("--resume", action="store_true",
                        help="Skip expressions already simulated OK in --out "
                             "(lets you re-run a crashed batch without redoing work).")
    parser.add_argument("--out", default=None, help="Output CSV path (default: auto-generates in results/).")
    parser.add_argument("--region", help="Override region for all alphas.")
    parser.add_argument("--universe", help="Override universe for all alphas.")
    parser.add_argument("--neutralization", help="Override neutralization for all alphas.")
    parser.add_argument("--delay", type=int, help="Override delay for all alphas.")
    parser.add_argument("--save-pnl", action="store_true",
                        help="Also dump each alpha's PnL series to pnl/<alpha_id>.csv.")
    parser.add_argument("--pnl-dir", default="pnl", help="Directory for PnL CSVs.")
    parser.add_argument("--submit", action="store_true",
                        help="OUTWARD ACTION: auto-submit alphas that pass thresholds "
                             "to Brain. Off by default.")
    parser.add_argument("--min-sharpe", type=float, default=1.25,
                        help="Min Sharpe to auto-submit (default 1.25).")
    parser.add_argument("--min-fitness", type=float, default=1.0,
                        help="Min fitness to auto-submit (default 1.0).")
    parser.add_argument("--yes", action="store_true",
                        help="Skip the auto-submit confirmation prompt.")
    args = parser.parse_args(argv)

    if args.out is None:
        os.makedirs("results", exist_ok=True)
        max_n = 0
        for fname in os.listdir("results"):
            if fname.startswith("results_") and fname.endswith(".csv"):
                try:
                    num = int(fname[8:-4])
                    if num > max_n:
                        max_n = num
                except ValueError:
                    pass
        if args.resume and max_n > 0:
            args.out = os.path.join("results", f"results_{max_n}.csv")
        else:
            args.out = os.path.join("results", f"results_{max_n + 1}.csv")
        log(f"Auto-selected output file: {args.out}")

    # CLI overrides applied on top of every alpha's own settings.
    cli_overrides: Dict[str, Any] = {}
    if args.region:
        cli_overrides["region"] = args.region
    if args.universe:
        cli_overrides["universe"] = args.universe
    if args.neutralization:
        cli_overrides["neutralization"] = args.neutralization
    if args.delay is not None:
        cli_overrides["delay"] = args.delay

    try:
        alphas = load_alphas(args.input, args.json)
    except (OSError, ValueError, KeyError) as exc:
        log(f"Failed to read {args.input}: {exc}")
        return 1

    if not alphas:
        log("No alpha expressions found in input.")
        return 1

    log(f"Loaded {len(alphas)} alpha expression(s). Workers={args.workers}.")

    # Resume: drop expressions already completed OK in a previous run's CSV.
    done_rows: List[Dict[str, Any]] = []
    if args.resume and os.path.exists(args.out):
        with open(args.out, newline="") as fh:
            done_rows = list(csv.DictReader(fh))
        done_exprs = {r["expression"] for r in done_rows if r.get("status") == "OK"}
        before = len(alphas)
        alphas = [a for a in alphas if a["expression"] not in done_exprs]
        log(f"Resume: skipping {before - len(alphas)} already-done; "
            f"{len(alphas)} left.")
        if not alphas:
            log("Nothing left to do.")
            return 0

    # Safety gate: auto-submit is an outward action. Confirm before arming it.
    if args.submit and not args.yes:
        log(
            f"\n!! --submit is ON. Alphas with sharpe>={args.min_sharpe} and "
            f"fitness>={args.min_fitness} will be SUBMITTED to Brain automatically."
        )
        try:
            answer = input("Proceed with auto-submit? [y/N] ").strip().lower()
        except EOFError:
            answer = "n"
        if answer not in ("y", "yes"):
            log("Auto-submit disabled for this run (simulating only).")
            args.submit = False

    client = build_client()

    run_started = time.time()
    total = len(alphas)
    rows: List[Dict[str, Any]] = []
    batch_size = max(1, min(args.batch, 10))  # Brain caps multi-sim at 10.

    # Build (index, expression, settings) jobs.
    jobs = [
        (i, item["expression"], {**item.get("settings", {}), **cli_overrides})
        for i, item in enumerate(alphas, start=1)
    ]

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = []
        if batch_size > 1:
            log(f"Multi-sim mode: {batch_size} alphas per slot.")
            for start in range(0, len(jobs), batch_size):
                chunk = jobs[start:start + batch_size]
                futures.append(
                    pool.submit(
                        run_batch, client, chunk, total,
                        save_pnl=args.save_pnl, pnl_dir=args.pnl_dir,
                        submit=args.submit, min_sharpe=args.min_sharpe,
                        min_fitness=args.min_fitness,
                    )
                )
            for fut in as_completed(futures):
                rows.extend(fut.result())
        else:
            for idx, expr, settings in jobs:
                futures.append(
                    pool.submit(
                        run_one, client, idx, total, expr, settings,
                        save_pnl=args.save_pnl, pnl_dir=args.pnl_dir,
                        submit=args.submit, min_sharpe=args.min_sharpe,
                        min_fitness=args.min_fitness,
                    )
                )
            for fut in as_completed(futures):
                rows.append(fut.result())

    # Re-attach previously-completed rows (resume) so the CSV stays complete.
    rows.extend(done_rows)
    write_csv(args.out, rows)

    ok = sum(1 for r in rows if r["status"] == "OK")
    errored = len(rows) - ok
    total_min = (time.time() - run_started) / 60
    times = [r["seconds"] for r in rows if isinstance(r.get("seconds"), (int, float))]
    avg = sum(times) / len(times) if times else 0
    log(f"\nDone. {ok} succeeded, {errored} failed. Results -> {args.out}")
    log(f"Total time: {total_min:.1f} min  |  avg per alpha: {avg:.0f}s")

    # Quick leaderboard by Sharpe.
    ranked = [r for r in rows if r["status"] == "OK" and r["sharpe"] != ""]
    ranked.sort(key=lambda r: float(r["sharpe"]), reverse=True)
    if ranked:
        log("\nTop alphas by Sharpe:")
        for r in ranked[:10]:
            log(f"  {r['sharpe']:>7}  fit={r['fitness']:>6}  {r['alpha_id']}  "
                f"{r['expression'][:50]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
