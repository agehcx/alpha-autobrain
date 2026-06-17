import argparse
import csv
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from math import ceil

def main():
    parser = argparse.ArgumentParser(description="Run alphas across multiple Brain accounts in parallel.")
    parser.add_argument("input", help="Path to the alphas file (e.g. generated_alphas.txt)")
    parser.add_argument("--accounts", required=True, help="Path to JSON file with accounts: [{'email': '...', 'password': '...'}]")
    parser.add_argument("--out-dir", default="runs", help="Base directory to store runs (default: 'runs')")
    parser.add_argument("--automate-args", nargs=argparse.REMAINDER, default=[],
                        help="Any extra arguments to pass to automate.py (e.g. --workers 2). Put these at the end.")
    args = parser.parse_args()

    # 1. Load accounts
    if not os.path.exists(args.accounts):
        print(f"Error: Accounts file '{args.accounts}' not found.")
        return 1
    
    with open(args.accounts, "r") as f:
        accounts = json.load(f)
    
    if not accounts:
        print("Error: No accounts found in JSON.")
        return 1
    
    # 2. Load alphas
    if not os.path.exists(args.input):
        print(f"Error: Input file '{args.input}' not found.")
        return 1
        
    with open(args.input, "r") as f:
        # Ignore empty lines and comments
        alphas = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
        
    if not alphas:
        print("Error: No valid alphas found in input file.")
        return 1
        
    # 3. Create run directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(args.out_dir, f"run_{timestamp}")
    os.makedirs(run_dir, exist_ok=True)
    print(f"Created run directory: {run_dir}")
    
    # 4. Split alphas
    num_accounts = len(accounts)
    chunk_size = ceil(len(alphas) / num_accounts)
    chunks = [alphas[i:i + chunk_size] for i in range(0, len(alphas), chunk_size)]
    
    print(f"Loaded {len(alphas)} alphas. Splitting across {len(chunks)} accounts (~{chunk_size} per account).")
    
    # 5. Launch processes
    processes = []
    
    for i, (chunk, account) in enumerate(zip(chunks, accounts)):
        chunk_path = os.path.join(run_dir, f"chunk_{i}.txt")
        out_path = os.path.join(run_dir, f"results_{i}.csv")
        
        # Write chunk file
        with open(chunk_path, "w") as f:
            for alpha in chunk:
                f.write(alpha + "\n")
                
        # Prepare environment with account credentials
        env = os.environ.copy()
        env["BRAIN_EMAIL"] = account["email"]
        env["BRAIN_PASSWORD"] = account["password"]
        
        # Build command: python automate.py chunk_X.txt --out results_X.csv [extra_args...]
        cmd = [sys.executable, "automate.py", chunk_path, "--out", out_path] + args.automate_args
        
        print(f"Launching Account {i+1} ({account['email']}) -> {len(chunk)} alphas")
        
        # Open log file for this process so terminals don't get messy
        log_file = open(os.path.join(run_dir, f"log_acc_{i}.txt"), "w")
        
        p = subprocess.Popen(cmd, env=env, stdout=log_file, stderr=subprocess.STDOUT)
        processes.append((i, p, out_path, log_file))
        
    # 6. Wait for all to finish
    print("\nSimulations are running... You can check the log files in the run directory.")
    try:
        for i, p, out_path, log_file in processes:
            p.wait()
            log_file.close()
            print(f"Account {i+1} finished with exit code: {p.returncode}")
    except KeyboardInterrupt:
        print("\nInterrupt received! Terminating subprocesses...")
        for _, p, _, log_file in processes:
            p.terminate()
            log_file.close()
        return 1

    # 7. Combine results
    final_csv_path = os.path.join(run_dir, "final_results.csv")
    print(f"\nCombining results into {final_csv_path}...")
    
    header_written = False
    with open(final_csv_path, "w", newline="") as final_f:
        writer = csv.writer(final_f)
        
        for _, _, out_path, _ in processes:
            if not os.path.exists(out_path):
                continue
                
            with open(out_path, "r", newline="") as in_f:
                reader = csv.reader(in_f)
                try:
                    header = next(reader)
                    if not header_written:
                        writer.writerow(header)
                        header_written = True
                    for row in reader:
                        writer.writerow(row)
                except StopIteration:
                    pass

    print(f"\nDone! All data saved in {run_dir}/")
    return 0

if __name__ == "__main__":
    sys.exit(main())
