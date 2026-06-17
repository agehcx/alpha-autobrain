# WorldQuant AutoBrain Tutorial

This guide explains how to use the files in this project to generate and test alphas effectively.

## The Overall Workflow
The system is broken down into three simple steps:
1. **Generate**: Create mathematical expressions (alphas) and save them to a text file.
2. **Simulate**: Send those expressions to WorldQuant Brain to test their performance.
3. **Gather**: Download all the alphas you've created from your Brain account to keep a local inventory.

---

## 1. Generating Alphas (`smart_generate.py`)
This script creates the alpha expressions. It uses known financial thesis strategies (like momentum, reversion, or volatility) and creates complex math formulas.

**Basic Usage:**
```bash
python smart_generate.py --max 100
```
*(This generates 100 expressions and saves them into `generated_alphas.txt`)*

**Pro Usage (Recommended):**
```bash
python smart_generate.py --max 300 --decay --from-api --n-fields 30
```
*   **`--decay`**: Wraps alphas in a smoothing function to reduce trading turnover (increases your fitness score).
*   **`--from-api`**: Connects to the platform to use fundamental data (Value/Quality) instead of just Price/Volume.

---

## 2. Simulating & Submitting (`automate.py`)
This script takes the `generated_alphas.txt` file and sends them to the Brain platform to be tested one by one.

**Basic Usage:**
```bash
python automate.py generated_alphas.txt
```
*(This will test them and save the results in `results.csv`)*

**Pro Usage (With Auto-Submit & Resume):**
```bash
python automate.py generated_alphas.txt --submit --min-sharpe 1.25 --min-fitness 0.7 --resume
```
*   **`--submit`**: Will automatically queue the alpha for actual submission if it passes the test.
*   **`--min-sharpe` / `--min-fitness`**: Sets the bar for what gets submitted.
*   **`--resume`**: **Very Important!** If your network disconnects or you cancel the process, adding this flag will make the script read `results.csv`, see which ones already succeeded, and **skip** them so you don't waste time re-testing things you already did.

*(If you get "Consultant" status, you can add `--batch 10` to this command to run 10x faster).*

---

## 3. Gathering Your Inventory (`gather.py`)
After you've run the scripts for a few days, you'll have dozens or hundreds of alphas sitting on your WorldQuant Brain account. This script downloads them all into a spreadsheet so you can analyze your portfolio.

**Basic Usage:**
```bash
python gather.py
```
*(This downloads all alphas into `alphas_inventory.csv`)*

**Pro Usage (Filtering):**
```bash
python gather.py --status UNSUBMITTED
```
*(This downloads only the alphas that haven't been submitted yet, so you can manually review them before submitting).*
