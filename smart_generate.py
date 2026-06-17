#!/usr/bin/env python3
"""
smart_generate.py — Generate economically-motivated alphas, not random noise.

Two engines:

  KNOWLEDGE engine (default, no API key)
      A library of real academic/quant alpha THESES (momentum, reversal,
      low-volatility, liquidity premium, 52-week-high, volume shock, ...).
      Each thesis carries its economic rationale and is implemented with
      proper operators (group_neutralize, ts_decay_linear, trade_when,
      winsorize) — the style that actually scores well, not `ts_rank(x, d)`.

  LLM AGENT engine (--llm, needs ANTHROPIC_API_KEY)
      Asks Claude to invent NEW theses + FASTEXPR for them, given the
      operator/field palette. Truly different ideas, not template fills.

Outputs:
    generated_alphas.txt   -> feed straight into automate.py
    generated_alphas.json  -> same alphas with suggested settings (--json mode)
    thesis_sheet.md        -> the economic "why" behind every alpha

Examples
--------
    python smart_generate.py --max 200
    python smart_generate.py --category momentum,reversal --neutralize subindustry,industry
    python smart_generate.py --from-api --n-fields 20        # mix in real data fields
    python smart_generate.py --llm --n-ideas 40              # Claude invents theses
    python automate.py generated_alphas.txt --universe TOP1000
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------------- #
# THE THESIS LIBRARY
# --------------------------------------------------------------------------- #
# Each thesis is a real, documented market effect. `expr` is a FASTEXPR template
# with {param} placeholders; `params` lists the values to sweep for each one.
# Keep base signals using widely-available price/volume fields so they simulate
# on most accounts. Fundamentals-dependent theses are tagged needs_fundamentals.

THESES: List[Dict[str, Any]] = [
    {
        "name": "momentum_12_1",
        "category": "momentum",
        "rationale": "Jegadeesh & Titman (1993): stocks that rose over the past "
                     "~12 months (skipping the most recent month to avoid reversal) "
                     "keep outperforming. Classic cross-sectional momentum.",
        "expr": "rank(ts_mean(returns, {long}) - ts_mean(returns, {short}))",
        "params": {"long": [200, 250], "short": [10, 20]},
    },
    {
        "name": "short_term_reversal",
        "category": "reversal",
        "rationale": "Lehmann (1990): last week's winners tend to give it back next "
                     "week (liquidity-provision / overreaction). Short the recent move.",
        "expr": "-ts_rank(returns, {d})",
        "params": {"d": [3, 5, 10]},
    },
    {
        "name": "long_term_reversal",
        "category": "reversal",
        "rationale": "De Bondt & Thaler (1985): over 3-5 years, past losers beat past "
                     "winners as overreaction unwinds. Price vs long moving average.",
        "expr": "-(close / ts_mean(close, {d}) - 1)",
        "params": {"d": [240, 500]},
    },
    {
        "name": "low_volatility",
        "category": "risk",
        "rationale": "Ang et al. (2006) / 'low-vol anomaly': low total-volatility "
                     "stocks earn higher risk-adjusted returns than high-vol ones.",
        "expr": "-ts_std_dev(returns, {d})",
        "params": {"d": [60, 120]},
    },
    {
        "name": "idiosyncratic_vol",
        "category": "risk",
        "rationale": "Ang et al. (2006): residual volatility after removing the market "
                     "factor is negatively priced. Market proxy = cross-sectional mean "
                     "return (group_mean over market).",
        "expr": "-ts_std_dev(returns - ts_regression(returns, group_mean(returns, market), {d}), {d})",
        "params": {"d": [60, 120]},
    },
    {
        "name": "low_beta_bab",
        "category": "risk",
        "rationale": "Frazzini & Pedersen 'Betting Against Beta': low-beta stocks earn "
                     "higher risk-adjusted returns. Beta = slope of stock vs market return.",
        "expr": "-ts_regression(returns, group_mean(returns, market), {d})",
        "params": {"d": [120, 250]},
    },
    {
        "name": "bollinger_meanrev",
        "category": "reversal",
        "rationale": "Mean reversion to a moving average: when price is many sigmas "
                     "above its band it tends to fall back. Bollinger z-score, shorted.",
        "expr": "-(close - ts_mean(close, {d})) / (ts_std_dev(close, {d}) + 1e-6)",
        "params": {"d": [20, 40]},
    },
    {
        "name": "high_52w",
        "category": "momentum",
        "rationale": "George & Hwang (2004): nearness to the 52-week high predicts "
                     "future returns better than raw momentum (anchoring underreaction).",
        "expr": "close / ts_max(high, {d})",
        "params": {"d": [240]},
    },
    {
        "name": "amihud_illiquidity",
        "category": "liquidity",
        "rationale": "Amihud (2002): illiquid stocks (big price move per unit volume) "
                     "carry an illiquidity premium. |return| / dollar-volume.",
        "expr": "ts_mean(abs(returns) / (volume * close + 1), {d})",
        "params": {"d": [20, 60]},
    },
    {
        "name": "volume_shock",
        "category": "flow",
        "rationale": "Abnormal volume signals informed trading / attention; spikes "
                     "often precede continuation. Volume vs its own recent average.",
        "expr": "rank(volume / ts_mean(volume, {d}))",
        "params": {"d": [20, 60]},
    },
    {
        "name": "price_volume_divergence",
        "category": "flow",
        "rationale": "When price and volume decouple, the move is fragile. Negative "
                     "rank-correlation of price and volume tends to reverse.",
        "expr": "-ts_corr(rank(close), rank(volume), {d})",
        "params": {"d": [10, 20]},
    },
    {
        "name": "trend_macd",
        "category": "momentum",
        "rationale": "Trend following: fast EMA above slow EMA = uptrend. MACD-style "
                     "difference of moving averages.",
        "expr": "ts_mean(close, {fast}) / ts_mean(close, {slow}) - 1",
        "params": {"fast": [12, 20], "slow": [50, 100]},
    },
    {
        "name": "price_acceleration",
        "category": "momentum",
        "rationale": "Second derivative of price: momentum that is itself speeding up "
                     "tends to persist (gamma of the trend).",
        "expr": "ts_delta(ts_delta(close, {d}), {d})",
        "params": {"d": [5, 10]},
    },
    {
        "name": "overnight_drift",
        "category": "microstructure",
        "rationale": "Overnight (close-to-open) returns behave differently from "
                     "intraday and carry a documented drift from after-hours news.",
        "expr": "rank(open / ts_delay(close, 1) - 1)",
        "params": {},
    },
    {
        "name": "intraday_range",
        "category": "risk",
        "rationale": "High-low range is a volatility proxy; wide-range names mean-revert "
                     "as the volatility risk premium gets paid.",
        "expr": "-ts_mean((high - low) / close, {d})",
        "params": {"d": [10, 20]},
    },
    {
        "name": "downside_semideviation",
        "category": "risk",
        "rationale": "Investors fear downside more than they value upside (Ang, Chen & "
                     "Xing 2006). Volatility of only the negative returns is priced; "
                     "short high downside-risk names.",
        "expr": "-ts_std_dev(min(returns, 0), {d})",
        "params": {"d": [60, 120]},
    },
    {
        "name": "vwap_dislocation",
        "category": "reversal",
        "rationale": "Price far from VWAP signals temporary order-flow imbalance that "
                     "reverts toward fair value.",
        "expr": "-(close / vwap - 1)",
        "params": {},
    },
    {
        "name": "seasonality_sameperiod",
        "category": "seasonality",
        "rationale": "Heston & Sadka (2008): a stock's return in the same calendar "
                     "period historically recurs. Lag returns by ~1 year.",
        "expr": "rank(ts_delay(ts_mean(returns, {d}), 240))",
        "params": {"d": [5, 20]},
    },
    {
        "name": "max_lottery",
        "category": "risk",
        "rationale": "Bali, Cakici & Whitelaw (2011): stocks with extreme recent max "
                     "daily returns ('lottery' stocks) are overbought and underperform.",
        "expr": "-ts_max(returns, {d})",
        "params": {"d": [20]},
    },
    {
        "name": "value_earnings_yield",
        "category": "value",
        "needs_fundamentals": True,
        "rationale": "Value premium (Fama-French HML): cheap stocks by earnings yield "
                     "outperform. Needs a fundamental field (e.g. earnings / price).",
        "expr": "rank({fund} / (close * sharesout + 1))",
        "params": {},
        "fund_field": "{fund}",
    },
]

GROUPS = ["subindustry", "industry", "sector", "market"]


# --------------------------------------------------------------------------- #
# KNOWLEDGE ENGINE
# --------------------------------------------------------------------------- #
def _param_combos(params: Dict[str, List[Any]]) -> List[Dict[str, Any]]:
    if not params:
        return [{}]
    keys = list(params)
    combos = []
    for values in itertools.product(*(params[k] for k in keys)):
        combo = dict(zip(keys, values))
        # Skip degenerate fast>=slow / short>=long combos.
        if "fast" in combo and "slow" in combo and combo["fast"] >= combo["slow"]:
            continue
        if "short" in combo and "long" in combo and combo["short"] >= combo["long"]:
            continue
        combos.append(combo)
    return combos


def build_alphas(
    categories: Optional[List[str]],
    neutralize_groups: List[str],
    add_decay: bool,
    decay_days: List[int],
    max_count: int,
    api_fields: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Expand the thesis library into concrete alphas.

    Returns a list of {expression, thesis, rationale, settings} dicts.
    """
    seen = set()
    # One bucket of generated variants per thesis, so we can round-robin them
    # and get category diversity even when --max is small.
    buckets: List[List[Dict[str, Any]]] = []

    for thesis in THESES:
        if categories and thesis["category"] not in categories:
            continue
        if thesis.get("needs_fundamentals") and not api_fields:
            continue  # can't build value/quality without real fundamental fields

        bucket: List[Dict[str, Any]] = []
        for combo in _param_combos(thesis.get("params", {})):
            fund_targets = api_fields if thesis.get("needs_fundamentals") else [None]
            for fund in fund_targets:
                try:
                    base = thesis["expr"].format(**combo, fund=fund)
                except KeyError:
                    base = thesis["expr"].format(**combo)

                # Base signal, then progressively more sophisticated wraps.
                variants = [base]
                for g in neutralize_groups:
                    variants.append(f"group_neutralize({base}, {g})")
                if add_decay:
                    variants += [f"ts_decay_linear({v}, {dd})"
                                 for v in list(variants) for dd in decay_days]

                for expr in variants:
                    expr = " ".join(expr.split())
                    if expr in seen:
                        continue
                    seen.add(expr)
                    bucket.append({
                        "expression": expr,
                        "thesis": thesis["name"],
                        "category": thesis["category"],
                        "rationale": thesis["rationale"],
                        "settings": dict(thesis.get("settings", {})),
                    })
        buckets.append(bucket)

    # Round-robin across thesis buckets for maximum diversity up front.
    out: List[Dict[str, Any]] = []
    for tier in itertools.zip_longest(*buckets):
        for item in tier:
            if item is not None:
                out.append(item)
                if len(out) >= max_count:
                    return out[:max_count]
    return out[:max_count]


# --------------------------------------------------------------------------- #
# LLM AGENT ENGINE
# --------------------------------------------------------------------------- #
OPERATOR_PALETTE = """
Cross-sectional: rank, zscore, scale, winsorize, normalize, quantile,
    group_rank, group_zscore, group_neutralize, group_mean (groups: subindustry,
    industry, sector, market).
Time-series: ts_mean, ts_std_dev, ts_delta, ts_rank, ts_zscore, ts_corr,
    ts_regression, ts_decay_linear, ts_decay_exp, ts_sum, ts_min, ts_max,
    ts_argmin, ts_argmax, ts_delay, hump, ts_backfill.
    (NOTE: ts_skewness / ts_kurtosis are NOT available — do not use them.)
Arithmetic: add, subtract, multiply, divide, log, abs, sign, signed_power,
    sqrt, inverse, power, max, min.
Conditional: trade_when(cond, alpha, exit), if_else(cond, a, b).
Fields: open, high, low, close, vwap, volume, returns, cap, adv20.
"""

LLM_SYSTEM = (
    "You are a senior quant researcher generating alpha ideas for WorldQuant "
    "Brain (FASTEXPR language). You think in economic mechanisms — momentum, "
    "mean-reversion, liquidity, risk premia, microstructure, behavioral biases — "
    "and translate each into a concrete, syntactically-valid FASTEXPR expression. "
    "You favor neutralized, decayed, robust signals over fragile raw ratios."
)


def llm_generate(n_ideas: int, model: str, extra_fields: Optional[List[str]]) -> List[Dict[str, Any]]:
    """Ask Claude to invent novel theses + expressions. Needs ANTHROPIC_API_KEY."""
    try:
        import anthropic
    except ImportError:
        print("LLM mode needs the anthropic SDK:  pip install anthropic", file=sys.stderr)
        sys.exit(1)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY to use --llm.", file=sys.stderr)
        sys.exit(1)

    fields_note = ""
    if extra_fields:
        fields_note = ("\nYou may also use these real data fields from the account: "
                       + ", ".join(extra_fields[:40]))

    prompt = f"""Generate {n_ideas} DISTINCT alpha ideas. Each must rest on a different
economic thesis — do NOT just vary a lookback window. Span categories like:
momentum, reversal, low-volatility, liquidity, value/quality, seasonality,
microstructure, behavioral, volume/flow, options-implied.

Operator & field palette:{OPERATOR_PALETTE}{fields_note}

For each idea return an object with:
  "name": short_snake_case
  "category": one word
  "rationale": 1-2 sentences citing the economic mechanism (and author/year if classic)
  "expression": a valid FASTEXPR one-liner, ideally wrapped in group_neutralize(...,
                subindustry) and/or ts_decay_linear for robustness

Return ONLY a JSON array of these objects, nothing else."""

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=model,
        max_tokens=8000,
        system=LLM_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

    # Extract the JSON array (model may wrap it in prose/fences).
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        print("LLM did not return JSON. Raw output:\n" + text, file=sys.stderr)
        sys.exit(1)
    ideas = json.loads(text[start:end + 1])

    out = []
    for idea in ideas:
        expr = idea.get("expression", "").strip()
        if not expr:
            continue
        out.append({
            "expression": expr,
            "thesis": idea.get("name", "llm"),
            "category": idea.get("category", "llm"),
            "rationale": idea.get("rationale", ""),
            "settings": {},
        })
    return out


# --------------------------------------------------------------------------- #
# Shared: data fields + output
# --------------------------------------------------------------------------- #
def fetch_api_fields(region: str, universe: str, delay: int, n: int,
                     fundamentals: bool) -> List[str]:
    from brain_client import BrainClient
    client = BrainClient(
        email=os.environ.get("BRAIN_EMAIL"),
        password=os.environ.get("BRAIN_PASSWORD"),
    )
    client.authenticate()
    # FUNDAMENTAL type for value/quality, MATRIX otherwise.
    dtype = "FUNDAMENTAL" if fundamentals else "MATRIX"
    raw = client.get_datafields(region=region, delay=delay, universe=universe,
                                data_type=dtype, limit=n)
    ids = [f["id"] for f in raw if f.get("id")]
    print(f"Pulled {len(ids)} {dtype} fields from the API.", file=sys.stderr)
    return ids


def write_outputs(alphas: List[Dict[str, Any]], txt_path: str) -> None:
    json_path = os.path.splitext(txt_path)[0] + ".json"
    md_path = "thesis_sheet.md"

    with open(txt_path, "w") as fh:
        fh.write(f"# {len(alphas)} economically-motivated alphas. "
                 f"Run: python automate.py {txt_path}\n")
        for a in alphas:
            fh.write(a["expression"] + "\n")

    with open(json_path, "w") as fh:
        json.dump(
            [{"expression": a["expression"], "settings": a["settings"]} for a in alphas],
            fh, indent=2,
        )

    with open(md_path, "w") as fh:
        fh.write("# Thesis Sheet\n\nThe economic rationale behind each generated alpha.\n\n")
        by_cat: Dict[str, List[Dict[str, Any]]] = {}
        for a in alphas:
            by_cat.setdefault(a["category"], []).append(a)
        for cat in sorted(by_cat):
            fh.write(f"## {cat}\n\n")
            for a in by_cat[cat]:
                fh.write(f"- **{a['thesis']}** — {a['rationale']}\n")
                fh.write(f"  ```\n  {a['expression']}\n  ```\n")
            fh.write("\n")

    print(f"Wrote {len(alphas)} alphas -> {txt_path}")
    print(f"        settings        -> {json_path}")
    print(f"        thesis sheet     -> {md_path}")
    print(f"Next:  python automate.py {txt_path}   (or {json_path} --json)")


# --------------------------------------------------------------------------- #
def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Generate smart, thesis-driven alphas.")
    p.add_argument("--out", default="generated_alphas.txt")
    p.add_argument("--max", type=int, default=200, help="Max alphas to generate.")
    p.add_argument("--category", help="Comma list to keep, e.g. momentum,reversal,risk.")
    p.add_argument("--neutralize", default="subindustry",
                   help="Comma list of groups to neutralize by, or 'none'.")
    p.add_argument("--decay", action="store_true",
                   help="Also emit ts_decay_linear variants (smoother, lower turnover).")
    p.add_argument("--decay-days", default="5,10",
                   help="Decay windows to try (with --decay).")
    p.add_argument("--from-api", action="store_true",
                   help="Pull real data fields (enables value/quality theses).")
    p.add_argument("--n-fields", type=int, default=20)
    p.add_argument("--region", default="USA")
    p.add_argument("--universe", default="TOP3000")
    p.add_argument("--delay", type=int, default=1)
    # LLM agent
    p.add_argument("--llm", action="store_true",
                   help="Use a Claude agent to invent novel theses (needs ANTHROPIC_API_KEY).")
    p.add_argument("--n-ideas", type=int, default=30, help="Ideas to ask the LLM for.")
    p.add_argument("--model", default="claude-sonnet-4-6", help="Anthropic model for --llm.")
    args = p.parse_args(argv)

    categories = [c.strip() for c in args.category.split(",")] if args.category else None
    groups = [] if args.neutralize.lower() == "none" else \
        [g.strip() for g in args.neutralize.split(",")]
    decay_days = [int(d) for d in args.decay_days.split(",")]

    api_fields = None
    if args.from_api or args.llm:
        api_fields = fetch_api_fields(args.region, args.universe, args.delay,
                                      args.n_fields, fundamentals=args.from_api)

    if args.llm:
        alphas = llm_generate(args.n_ideas, args.model, api_fields)
    else:
        alphas = build_alphas(
            categories=categories,
            neutralize_groups=groups,
            add_decay=args.decay,
            decay_days=decay_days,
            max_count=args.max,
            api_fields=api_fields,
        )

    if not alphas:
        print("No alphas generated (check --category filter).")
        return 1

    write_outputs(alphas[:args.max], args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
