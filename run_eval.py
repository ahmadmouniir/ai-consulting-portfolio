"""Compare two Claude models: run each one 3 times and score every commentary.

For each run:
  1. runs generate_commentary.py (this calls the paid API)
  2. copies the new commentary to output/eval/<model>_run<number>.md
  3. runs check_commentary.py on that copy
  4. adds one row to output/eval/scorecard.csv

Run:     python run_eval.py                              (all models in SETTINGS)
         python run_eval.py --models claude-sonnet-5-5   (one model, or several with spaces)

Results in the checker_result column:
  PASS / FAIL   the checker's own verdict
  ERROR         the checker itself did not finish, so there is no verdict
  NO COMMENTARY generate_commentary.py did not produce a commentary
"""

import argparse
import csv
import re
import shutil
import subprocess
import sys
from pathlib import Path

from generate_commentary import PRICES  # the models generate_commentary.py accepts

# ============================================================
# SETTINGS
# ============================================================
MODELS = ["claude-sonnet-5-5", "claude-opus-5-5"]  # used when --models is not given
RUNS_PER_MODEL = 3
# ============================================================

FOLDER = Path(__file__).parent
DATA_FILE = FOLDER / "data" / "weekly_summary.json"
OUTPUT_FOLDER = FOLDER / "output"
LOG_FILE = OUTPUT_FOLDER / "run_log.csv"
EVAL_FOLDER = OUTPUT_FOLDER / "eval"
SCORECARD_FILE = EVAL_FOLDER / "scorecard.csv"
SCORECARD_HEADER = ["model", "run", "checker_result", "words", "bullets", "sub_bullets", "cost_usd"]


def run_script(script_name, *arguments):
    """Run another Python script in this folder and capture what it prints."""
    command = [sys.executable, str(FOLDER / script_name), *map(str, arguments)]
    return subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")


def read_log():
    """Return all rows of run_log.csv (an empty list if there is no log yet)."""
    if not LOG_FILE.exists():
        return []
    with LOG_FILE.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def last_line(text):
    """Return the last non-empty line of some text."""
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else "(no message)"


def check_copy(copy_file):
    """Run the checker on one commentary.
    Returns [PASS, FAIL or ERROR, words, bullets, sub-bullets], all read from what the checker prints."""
    result = run_script("check_commentary.py", copy_file, DATA_FILE)
    verdict = last_line(result.stdout)
    # The checker's LENGTH line holds the three counts, e.g. "words: 180 (limit 250), bullets: 5 ..."
    length = re.search(r"^LENGTH .*?\bwords: (\d+).*? bullets: (\d+).*? sub-bullets: (\d+)", result.stdout, re.MULTILINE)
    # Read the verdict from the text, because a crash and a FAIL give the same exit code
    if length and result.returncode == 0 and verdict.startswith("PASS:"):
        return ["PASS", *length.groups()]
    if length and result.returncode == 1 and verdict.startswith("FAIL:"):
        print(f"  {verdict}")
        return ["FAIL", *length.groups()]
    print(f"  The checker did not finish: {last_line(result.stderr or result.stdout)}")
    return ["ERROR", "", "", ""]


def evaluate(model, run):
    """Do one run and return its scorecard row."""
    print(f"{model}, run {run} of {RUNS_PER_MODEL}...")

    # Step A: generate a commentary, noting how long the log was before
    rows_before = len(read_log())
    result = run_script("generate_commentary.py", "--model", model)

    # Step B: the cost comes from the row this run added to the log
    new_rows = read_log()[rows_before:]
    cost = new_rows[-1]["cost_usd"] if new_rows else ""

    # Step C: if it failed, stop here, so an older commentary is never scored by mistake
    if result.returncode != 0 or not new_rows:
        print(f"  No commentary: {last_line(result.stdout + result.stderr)}")
        return [model, run, "NO COMMENTARY", "", "", "", cost]

    # Step D: copy the commentary, so the next run does not replace it
    week_start = new_rows[-1]["week_start"]
    copy_file = EVAL_FOLDER / f"{model}_run{run}.md"
    shutil.copyfile(OUTPUT_FOLDER / f"weekly_commentary_{week_start}_{model}.md", copy_file)

    # Step E: check the copy (the checker also gives the word and bullet counts)
    return [model, run, *check_copy(copy_file), cost]


def main():
    # Step 0: choose the models
    parser = argparse.ArgumentParser(description="Run and score each Claude model several times.")
    parser.add_argument("--models", nargs="+", default=MODELS, choices=list(PRICES),
                        help=f"which models to test (default: {' '.join(MODELS)})")
    models = parser.parse_args().models

    # Step 1: never overwrite an earlier evaluation
    EVAL_FOLDER.mkdir(parents=True, exist_ok=True)
    if any(EVAL_FOLDER.iterdir()):
        print("output/eval already contains files. Rename or move that folder, then run this again.")
        sys.exit(1)

    # Step 2: do all the runs, saving each row straight away in case the script is interrupted
    scorecard = []
    with SCORECARD_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(SCORECARD_HEADER)
        for model in models:
            for run in range(1, RUNS_PER_MODEL + 1):
                row = evaluate(model, run)
                scorecard.append(row)
                writer.writerow(row)
                file.flush()

    # Step 3: print the scorecard as a table
    print("\nSCORECARD")
    for row in [SCORECARD_HEADER] + scorecard:
        model, run, verdict, words, bullets, sub_bullets, cost = row
        print(f"{model:<19} {run:>3}  {verdict:<14} {words:>5} {bullets:>8} {sub_bullets:>12} {cost:>10}")
    print("\nSaved: output/eval/scorecard.csv")


if __name__ == "__main__":
    main()
