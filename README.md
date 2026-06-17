# AutoBrain Sim

Automate alphas on **WorldQuant Brain**: generate ideas → simulate in batch → gather results.

---

## Quick start (3 minutes)

```bash
# 1. setup (once) — run from the project folder
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. login
export BRAIN_EMAIL="your@email.com"
export BRAIN_PASSWORD="yourpassword"

# 3. run the loop
python generate.py --max 150              # make 150 expressions  -> generated_alphas.txt
python automate.py generated_alphas.txt   # simulate them          -> results.csv
python gather.py                          # download your alphas   -> alphas_inventory.csv
```

That's it. Everything below is detail.

> **New terminal?** Always run `source .venv/bin/activate` first (prompt shows `(.venv)`).
> **Login options:** env vars (above), or a file `echo '["you@email.com","pass"]' > ~/.brain_credentials`, or just let it prompt you.

---

## The 3 tools

| Tool | Does | Output |
|------|------|--------|
| `smart_generate.py` | **Thesis-driven** alphas (real factors, neutralized) | `generated_alphas.txt` + `thesis_sheet.md` |
| `generate.py` | Simple parameter-sweep alphas | `generated_alphas.txt` |
| `automate.py` | Simulate a list of expressions | `results.csv` (+ `pnl/`) |
| `gather.py` | Download every alpha on your account | `alphas_inventory.csv` |

---

### 1. Generate

**Smart (recommended)** — alphas built from real academic theses (momentum,
reversal, low-vol, liquidity, lottery, seasonality…), wrapped in
`group_neutralize` / `ts_decay_linear` like pro alphas. Also writes a
`thesis_sheet.md` explaining the economics of each one.
```bash
python smart_generate.py --max 200                      # diverse thesis library
python smart_generate.py --category momentum,reversal   # only some categories
python smart_generate.py --decay                        # add low-turnover decay variants
python smart_generate.py --from-api --n-fields 20       # unlock value/quality (real fundamentals)
```

**LLM agent** — Claude invents *novel* theses + expressions (needs `ANTHROPIC_API_KEY`):
```bash
pip install anthropic
export ANTHROPIC_API_KEY="sk-ant-..."
python smart_generate.py --llm --n-ideas 40
```

**Simple sweep** — just parameter combos of basic signals:
```bash
python generate.py --max 150
```

### 2. Simulate
```bash
python automate.py alphas.txt              # plain text: one expression per line
python automate.py alphas.json --json      # JSON: per-alpha settings
python automate.py alphas.txt --save-pnl   # also save PnL -> pnl/<id>.csv
python automate.py alphas.txt --submit     # auto-submit strong ones (asks first)
```
Live log is timestamped and shows time per alpha:
```
[16:43:06] [1/150] submitting: ts_rank(close, 5)
[16:46:01] [1/150] OK  le0dWZ5e  sharpe=1.67  fitness=0.65  (175s)
```
Bad alphas are logged + skipped — the batch never stops. Output `results.csv` has
`alpha_id, status, seconds, sharpe, fitness, turnover, ...` + a top-10 leaderboard.

### 3. Gather
```bash
python gather.py                       # all -> alphas_inventory.csv
python gather.py --status UNSUBMITTED  # only unsubmitted
python gather.py --region USA          # filter by region
```

---

## ⚡ Make it faster

Each alpha takes Brain ~1–3 min to backtest, and most accounts get **1 slot** (one at a time). So a big run is slow. To speed it up:

```bash
# smaller universe = faster backtest (~2-3x). TOP500 is faster still.
python automate.py generated_alphas.txt --universe TOP1000

# resume: re-run the SAME command after a crash/Ctrl-C; it skips finished alphas.
python automate.py generated_alphas.txt --universe TOP1000 --resume
```

**Multi-sim (`--batch 10`, ~10x faster)** is built in but needs **Consultant tier** —
free accounts get a `403`. Once upgraded, just add `--batch 10`. No other change needed.

| Lever | Speedup | Available |
|-------|---------|-----------|
| `--universe TOP1000` / `TOP500` | ~2–3× | ✅ now |
| `--resume` | skips redone work | ✅ now |
| `--batch 10` (multi-sim) | ~10× | ⛔ Consultant tier only |
---

## Input formats

**`alphas.txt`** — one per line (`#` = comment):
```text
close / ts_mean(close, 20) - 1
-ts_rank(returns, 5)
```

**`alphas.json`** — with per-alpha settings (use `--json`):
```json
[{ "expression": "-ts_rank(returns, 5)", "settings": { "region": "USA", "delay": 1 } }]
```

---

## All options

**`automate.py INPUT [options]`**

| Option | Default | Does |
|--------|---------|------|
| `--json` | off | Parse input as JSON (per-alpha settings) |
| `--batch N` | `1` | Pack N into one slot (multi-sim; Consultant tier) |
| `--resume` | off | Skip alphas already done in `--out` |
| `--workers N` | `1` | Parallel slots (most accounts allow 1) |
| `--out FILE` | `results.csv` | Output CSV |
| `--universe` / `--region` / `--neutralization` / `--delay` | — | Override for all alphas |
| `--save-pnl` | off | Save PnL series per alpha to `pnl/` |
| `--submit` | off | Auto-submit alphas above thresholds (confirms first) |
| `--min-sharpe` / `--min-fitness` | `1.25` / `1.0` | Auto-submit thresholds |

**`generate.py [options]`**: `--max N`, `--from-api`, `--n-fields N`, `--region`, `--universe`, `--delay`

**`gather.py [options]`**: `--status`, `--region`, `--out FILE`

---

## Troubleshooting

| Error | Fix |
|-------|-----|
| `No module named 'requests'` | `source .venv/bin/activate` then `pip install -r requirements.txt` |
| `401` auth failed | Check login, or re-auth at platform.worldquantbrain.com |
| `429 CONCURRENT_SIMULATION_LIMIT` | Auto-retries; keep `--workers 1` |
| `403 permission` on `--batch` | Multi-sim needs Consultant tier; drop `--batch` |
| `Region X not available` | Use a region you have (e.g. `USA`) |
| `Universe X not available` | Use a smaller one (`TOP1000`, `TOP500`) |
| `unknown operator` | Bad expression — e.g. `ts_corr(x,y,d)` not `correlation(...)` |

---

## Files

| File | What |
|------|------|
| `brain_client.py` | Core library (`BrainClient`, `SimulationResult`) |
| `automate.py` | Batch simulation runner |
| `smart_generate.py` | Thesis-driven + LLM alpha generator |
| `generate.py` | Simple parameter-sweep generator |
| `gather.py` | Account alpha downloader |
| `example.py` | Single-alpha example |
| `alphas.txt` / `alphas.json` | Sample inputs |
| `results.csv` / `alphas_inventory.csv` / `pnl/` | Outputs |
# alpha-autobrain
