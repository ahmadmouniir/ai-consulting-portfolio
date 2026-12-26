"""Weekly report pipeline: summary -> commentary -> check -> draft or alert.

Steps:
  1. prepare_weekly_summary.py   builds data/weekly_summary.json
  2. generate_commentary.py      writes the commentary with the default model (costs money)
  3. check_commentary.py         checks it against data/weekly_summary.json
     - PASS                      -> reports/drafts/<week start>_commentary.md (waits for approval)
     - FAIL only on word count   -> ONE retry: the model shortens it, then it is checked again
     - FAIL on a number, or still failing after the retry
                                 -> reports/alerts/<week start>_ALERT.md, no retry
  Every run adds one row to reports/pipeline_log.csv.
  Then the analyst gets one Slack message (none if the week is already approved).
  If a step itself breaks, the pipeline stops and says which step and why.

Run:
  python run_weekly_report.py
  python run_weekly_report.py --test-draft some_file.md
  python run_weekly_report.py --test-draft long_file.md --test-retry-draft short_file.md

Test mode (--test-draft) never calls the API and costs nothing. It uses the file you give
instead of step 2, and it writes to reports/test/ so it can never block or overwrite a real week.
If the test draft is too long, the "shortened" version is --test-retry-draft if given,
otherwise the same draft again (which tests the "still too long after the retry" path).

The API key is read from the .env file by the code and is never printed.
"""

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Reuse the model, prices and API call from generate_commentary.py, so both scripts always agree.
# (This import also gives the friendly message if a package is missing.)
from generate_commentary import DEFAULT_MODEL, LOG_HEADER, ask_claude, calculate_cost
from dotenv import load_dotenv
from notify_analyst import notify

# ============================================================
# SETTINGS
# ============================================================
WORD_LIMIT = 250  # must match MAX_WORDS in check_commentary.py
# ============================================================

FOLDER = Path(__file__).parent
DATA_FILE = FOLDER / "data" / "weekly_summary.json"
OUTPUT_FOLDER = FOLDER / "output"
RUN_LOG = OUTPUT_FOLDER / "run_log.csv"  # generate_commentary.py's cost log
PIPELINE_LOG_HEADER = ["run_time", "week_start", "model", "result", "retries_used", "total_cost_usd"]

# The checker prints one line per problem number, starting with one of these words
NUMBER_PROBLEMS = re.compile(r"^(NOT FOUND|WRONG ITEM|WRONG FIELD)\s+line", re.MULTILINE)

# Let Windows print dashes and other symbols without errors
sys.stdout.reconfigure(encoding="utf-8")


class StepFailed(Exception):
    """A step broke (not a FAIL from the checker, but something that stops the pipeline)."""

    def __init__(self, step, reason):
        super().__init__(f"{step} failed: {reason}")
        self.step = step


class Skipped(Exception):
    """This week already has a draft or an approved report, so no AI call is made."""


def last_line(text):
    """Return the last non-empty line of some text."""
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else "(no message)"


def approve_command(week_start, test):
    """The command the analyst can copy from Slack to approve the draft."""
    return f'python approve_report.py {week_start} --approver "Your Name"' + (" --test" if test else "")


def run_script(script_name, *arguments):
    """Run another Python script in this folder, show what it prints, and return the result."""
    command = [sys.executable, str(FOLDER / script_name), *map(str, arguments)]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    # cwd=FOLDER because prepare_weekly_summary.py uses paths like "data/..."
    result = subprocess.run(command, cwd=FOLDER, env=env, capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    print(result.stdout.rstrip())
    if result.stderr.strip():
        print(result.stderr.rstrip())
    return result


def read_cost_rows():
    """Return all rows of output/run_log.csv (empty list if there is no log yet)."""
    if not RUN_LOG.exists():
        return []
    with RUN_LOG.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def check(commentary_file):
    """Run the checker. Returns (verdict, kind, words, full output).
    verdict: PASS or FAIL. kind (for FAIL): "number", "length" or "other"."""
    result = run_script("check_commentary.py", commentary_file, DATA_FILE)
    output = result.stdout
    verdict = last_line(output)
    words = re.search(r"^LENGTH\s+words: (\d+)", output, re.MULTILINE)

    # A crash and a FAIL both give exit code 1, so read the verdict from the text
    if result.returncode == 0 and verdict.startswith("PASS:"):
        return "PASS", None, int(words.group(1)), output
    if result.returncode != 1 or not verdict.startswith("FAIL:") or not words:
        raise StepFailed("Step 3 (check_commentary.py)",
                         f"the checker did not finish: {last_line(result.stderr or output)}")

    # Sort the failure: any number problem wins; otherwise only "too long" can be retried
    problems = verdict[len("FAIL:"):].strip().rstrip(".").split("; ")
    if NUMBER_PROBLEMS.search(output):
        kind = "number"
    elif all(p.startswith("too long") for p in problems):
        kind = "length"
    else:
        kind = "other"  # e.g. too many bullets or sub-bullets
    return "FAIL", kind, int(words.group(1)), output


def shorten_with_api(draft_text, words, model, week_start):
    """The one retry: ask the same model to shorten the draft. Returns (new text, cost)."""
    load_dotenv(FOLDER / ".env")
    api_key = os.getenv("ANTHROPIC_API_KEY")
    step = "Retry (shortening)"
    if not api_key:
        raise StepFailed(step, "no API key found in the .env file.")

    message = (
        f"Below is a weekly sales commentary. A checker counted {words} words; "
        f"the limit is {WORD_LIMIT}. Shorten it to under {WORD_LIMIT} words.\n\n"
        "Rules:\n"
        "- Keep every number exactly as written: same digits, rounding, signs and units. "
        "Do not add any new numbers.\n"
        "- Keep the regions, the categories, the discount finding, and the recommendation with its risk.\n"
        "- Keep the same format, with no more than 6 bullets and no sub-bullets.\n"
        "- Reply with the shortened commentary only, nothing before or after it.\n\n"
        f"# Commentary\n{draft_text}"
    )
    print(f"Asking {model} to shorten the commentary...")
    try:
        response = ask_claude(api_key, model, message)
    except SystemExit:
        # ask_claude has already printed the reason in plain English
        raise StepFailed(step, "the API call did not work (reason printed above).")

    # Log the cost in output/run_log.csv too, so all API spending is in one place
    cost = calculate_cost(model, response.usage.input_tokens, response.usage.output_tokens)
    is_new_log = not RUN_LOG.exists() or RUN_LOG.stat().st_size == 0
    with RUN_LOG.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if is_new_log:
            writer.writerow(LOG_HEADER)
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), week_start, model,
                         response.usage.input_tokens, response.usage.output_tokens, f"{cost:.6f}"])

    if response.stop_reason in ("refusal", "max_tokens"):
        raise StepFailed(step, f"the reply was not usable (stop reason: {response.stop_reason}). It was still charged.")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise StepFailed(step, "the reply was empty. It was still charged.")
    print(f"Shortening cost: ${cost:.6f}")
    return text, cost


def main():
    # Step 0: read the options and check everything before spending any money
    parser = argparse.ArgumentParser(description="Run the weekly report pipeline.")
    parser.add_argument("--test-draft", type=Path,
                        help="use this commentary file instead of calling the API (free test)")
    parser.add_argument("--test-retry-draft", type=Path,
                        help="in test mode, use this file as the 'shortened' version")
    parser.add_argument("--force", action="store_true",
                        help="make a new version even if this week already has a draft or approved report")
    args = parser.parse_args()
    test_mode = args.test_draft is not None
    if args.test_retry_draft and not test_mode:
        parser.error("--test-retry-draft only works together with --test-draft")
    for f in (args.test_draft, args.test_retry_draft):
        if f and not f.exists():
            parser.error(f"file not found: {f}")
    # Full paths, because the checker runs from the project folder
    if args.test_draft:
        args.test_draft = args.test_draft.resolve()
    if args.test_retry_draft:
        args.test_retry_draft = args.test_retry_draft.resolve()

    # Test runs get their own folder, so they never block or overwrite a real week
    reports = FOLDER / "reports" / ("test" if test_mode else "")
    drafts, alerts = reports / "drafts", reports / "alerts"
    pipeline_log = reports / "pipeline_log.csv"
    model = "none (test draft)" if test_mode else DEFAULT_MODEL
    for folder in (drafts, alerts):
        folder.mkdir(parents=True, exist_ok=True)
    try:
        pipeline_log.open("a").close()
    except PermissionError:
        print(f"Cannot write to {pipeline_log.relative_to(FOLDER)}. If it is open in Excel, close it.")
        sys.exit(1)

    if test_mode:
        print("TEST MODE: no API calls, nothing is charged. Results go to reports/test/.\n")

    week_start = ""
    result = ""
    slack_text = ""  # stays empty when there is nothing to tell the analyst
    retries = 0
    total_cost = 0.0
    cost_rows_before = len(read_cost_rows())

    try:
        # Step 1: build the weekly summary
        print("=== Step 1 of 3: prepare_weekly_summary.py ===")
        step1 = "Step 1 (prepare_weekly_summary.py)"
        outcome = run_script("prepare_weekly_summary.py")
        if outcome.returncode != 0:
            raise StepFailed(step1, last_line(outcome.stderr or outcome.stdout))
        try:
            week_start = json.loads(DATA_FILE.read_text(encoding="utf-8"))["chosen_week"]["start_monday"]
        except (OSError, json.JSONDecodeError, KeyError):
            raise StepFailed(step1, "data/weekly_summary.json has no week start date.")

        # Never pay twice for the same week: stop if it is already approved or waiting for approval.
        # An alert alone does not stop the run, because rerunning is how a person retries.
        if not args.force:
            if (reports / "approved" / f"{week_start}_commentary.md").exists():
                raise Skipped("already approved",
                              f"the week starting {week_start} is already approved")
            if (drafts / f"{week_start}_commentary.md").exists():
                raise Skipped("draft already waiting for approval",
                              f"the week starting {week_start} already has a draft waiting for approval")

        # Step 2: write the commentary (or use the test file)
        print(f"\n=== Step 2 of 3: commentary for the week starting {week_start} ===")
        if test_mode:
            commentary_file = args.test_draft
            print(f"Using test draft {commentary_file} instead of calling the API.")
        else:
            outcome = run_script("generate_commentary.py", "--model", DEFAULT_MODEL)
            # Any new rows in run_log.csv are this run's cost (charged even if the step failed)
            total_cost += sum(float(r["cost_usd"]) for r in read_cost_rows()[cost_rows_before:])
            if outcome.returncode != 0:
                raise StepFailed("Step 2 (generate_commentary.py)", last_line(outcome.stderr or outcome.stdout))
            commentary_file = OUTPUT_FOLDER / f"weekly_commentary_{week_start}_{DEFAULT_MODEL}.md"

        # Step 3: check the commentary against the data
        print("\n=== Step 3 of 3: check_commentary.py ===")
        verdict, kind, words, output = check(commentary_file)
        checker_outputs = [output]
        final_file = commentary_file

        # 3a: the one retry, only if the ONLY problem is the word count
        if verdict == "FAIL" and kind == "length":
            retries = 1
            print(f"\n=== Retry: too long ({words} words). Asking for a shorter version, once. ===")
            draft_text = commentary_file.read_text(encoding="utf-8")
            if test_mode:
                retry_source = args.test_retry_draft or args.test_draft
                print(f"TEST MODE: no API call. Using {retry_source} as the shortened version.")
                short_text = retry_source.read_text(encoding="utf-8").strip()
            else:
                short_text, cost = shorten_with_api(draft_text, words, DEFAULT_MODEL, week_start)
                total_cost += cost
            # Keep the original; save the shortened version next to it
            final_file = commentary_file.with_name(commentary_file.stem + "_shortened.md")
            if test_mode:
                final_file = reports / final_file.name
            final_file.write_text(short_text + "\n", encoding="utf-8")
            print(f"\n=== Step 3 again: checking the shortened version ===")
            verdict, kind, words, output = check(final_file)
            checker_outputs.append(output)

        # 3b: PASS -> draft waiting for approval
        if verdict == "PASS":
            draft_file = drafts / f"{week_start}_commentary.md"
            draft_file.write_text(final_file.read_text(encoding="utf-8"), encoding="utf-8")
            result = "draft ready"
            print(f"\nDRAFT READY: {draft_file.relative_to(FOLDER)} is waiting for approval.")
            slack_text = (f"The report for week {week_start} passed the checks and is waiting for review.\n"
                          f"Draft: {draft_file.relative_to(FOLDER).as_posix()}\n")
            earlier_alert = alerts / f"{week_start}_ALERT.md"
            if earlier_alert.exists():
                print("Note: an earlier ALERT exists for this week. approve_report.py will refuse "
                      "until you have reviewed it and deleted the alert file yourself.")
                slack_text += ("Review the earlier alert first, then delete the alert file: "
                               f"{earlier_alert.relative_to(FOLDER).as_posix()}\n")
            slack_text += f"To approve: `{approve_command(week_start, test_mode)}`"

        # 3c: FAIL -> alert, no (further) retry
        else:
            if kind == "number":
                reason = "A number in the commentary does not match the data (NOT FOUND, WRONG ITEM or WRONG FIELD)."
            elif kind == "length" and retries:
                reason = f"Still too long after one shortening retry ({words} words, limit {WORD_LIMIT})."
            else:
                reason = "The commentary breaks the format rules (too many bullets or sub-bullets)."
            alert_file = alerts / f"{week_start}_ALERT.md"
            sections = "\n\n".join(
                f"## Checker output, {'first check' if i == 0 else 'after the retry'}\n\n```\n{text.strip()}\n```"
                for i, text in enumerate(checker_outputs))
            alert_file.write_text(
                f"# ALERT: weekly commentary for the week starting {week_start}\n\n"
                f"- Time: {datetime.now():%Y-%m-%d %H:%M:%S}\n"
                f"- Model: {model}\n"
                f"- Retries used: {retries}\n"
                f"- Commentary checked last: {final_file}\n\n"
                f"**Reason:** {reason}\n\n"
                "No draft was saved. Do not send this commentary.\n\n"
                f"{sections}\n",
                encoding="utf-8")
            result = "alert"
            print("\n" + "!" * 60)
            print(f"ALERT for the week starting {week_start}: {reason}")
            print(f"Details: {alert_file.relative_to(FOLDER)}")
            print("!" * 60)
            slack_text = (f"ALERT: the report for week {week_start} was stopped.\n"
                          f"Reason: {reason}\n"
                          "Nothing was sent to the director.\n"
                          f"Alert file: {alert_file.relative_to(FOLDER).as_posix()}")

    except StepFailed as error:
        result = f"stopped at {error.step}"
        print(f"\nSTOPPED. {error}")
        # Only the step name goes to Slack, never the raw error text
        slack_text = (f"The weekly report run failed at {error.step}.\n"
                      "Details are in logs/scheduled_runs.log.")
    except Skipped as skip:
        reason, message = skip.args
        result = f"skipped: {reason}"  # total_cost is still 0: no AI call was made
        print(f"\nSKIPPED: {message}. No AI call made.")
        if reason == "draft already waiting for approval":
            slack_text = (f"Reminder: the draft for week {week_start} still needs review.\n"
                          f"To approve: `{approve_command(week_start, test_mode)}`")

    # Always log the run, including stopped runs, because money may have been spent
    is_new_log = pipeline_log.stat().st_size == 0
    with pipeline_log.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if is_new_log:
            writer.writerow(PIPELINE_LOG_HEADER)
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), week_start, model,
                         result, retries, f"{total_cost:.6f}"])
    print(f"Logged in {pipeline_log.relative_to(FOLDER)}. Total cost of this run: ${total_cost:.6f}")

    # Tell the analyst on Slack. notify() never raises an error, so the result above cannot change
    if slack_text:
        notify(("[TEST] " if test_mode else "") + slack_text)

    # A skip is a normal outcome (exit code 0), not an error
    if result != "draft ready" and not result.startswith("skipped"):
        sys.exit(1)


if __name__ == "__main__":
    main()
