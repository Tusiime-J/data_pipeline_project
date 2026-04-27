"""
run_pipeline.py  –  Master Pipeline Runner
============================================
Runs all steps in sequence:
  Step 1: Download data
  Step 2: Clean data
  Step 3: Load into SQLite
  Step 4: Generate reports

Usage:
    python run_pipeline.py            # full run
    python run_pipeline.py --step 4   # run only step 4
    python run_pipeline.py --skip 1   # skip download (use existing files)
"""

import sys
import subprocess
import argparse
from pathlib import Path

STEPS = {
    1: ("Download data",    "scripts/01_download_data.py"),
    2: ("Clean data",       "scripts/02_clean_data.py"),
    3: ("Load database",    "scripts/03_load_database.py"),
    4: ("Generate reports", "scripts/04_generate_reports.py"),
}


def run_step(step: int) -> bool:
    name, script = STEPS[step]
    print(f"\n{'='*60}")
    print(f"STEP {step}: {name}")
    print(f"{'='*60}")
    result = subprocess.run([sys.executable, script])
    if result.returncode != 0:
        print(f"\n❌  Step {step} failed.")
        return False
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", type=int, help="Run only this step (1-4)")
    parser.add_argument("--skip", type=int, help="Skip this step number")
    args = parser.parse_args()

    steps_to_run = [args.step] if args.step else list(STEPS.keys())
    if args.skip and args.skip in steps_to_run:
        steps_to_run.remove(args.skip)

    print("\n🔬  Patent Intelligence Pipeline")
    print(f"   Steps to run: {steps_to_run}")

    for step in steps_to_run:
        ok = run_step(step)
        if not ok:
            sys.exit(1)

    print("\n" + "="*60)
    print("✅  Pipeline complete!")
    print("="*60)
    print("\nNext steps:")
    print("  • View reports in:  reports/")
    print("  • Launch dashboard: streamlit run scripts/05_dashboard.py")
    print("  • Open database:    sqlite3 patents.db")
