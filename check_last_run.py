"""Watchdog: did this week's scheduled report run start, finish, and tell the analyst?

It looks only at the LAST run in logs/scheduled_runs.log (written by run_scheduled.bat):
  1. No run started since Monday 00:00         -> PROBLEM
  2. Started this week but never finished      -> PROBLEM
  3. Finished, but its Slack message failed    -> PROBLEM
  4. Finished with an error and sent no alert  -> PROBLEM
  5. Anything else                             -> OK, nothing is sent to Slack
  A missing log or an unreadable date is also a PROBLEM.

For cases 1 and 2 the run may still be starting or working, so it checks again for a while first.
A problem sends one Slack message. Every check adds one line to logs/watchdog.log.
Exit code: 0 = everything is fine, 1 = problem.

Run:
  python check_last_run.py
  python check_last_run.py --log some_file.log --no-wait --test
"""

import argparse
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from notify_analyst import notify

# ============================================================
# SETTINGS
# ============================================================
CHECK_EVERY_SECONDS = 30  # pause between two checks
MAX_WAIT_MINUTES = 10     # stop waiting and decide after this long
# ============================================================

FOLDER = Path(__file__).parent
SCHEDULED_LOG = FOLDER / "logs" / "scheduled_runs.log"
WATCHDOG_LOG = FOLDER / "logs" / "watchdog.log"

# The two lines run_scheduled.bat writes around each run
START_LINE = re.compile(r"^Run started\b(.*)")
FINISH_LINE = re.compile(r"^Run finished\b(.*) with exit code (-?\d+)\s*$")

# Let Windows print dashes and other symbols without errors
if sys.stdout:
    sys.stdout.reconfigure(encoding="utf-8")


def read_time(text):
    """Turn "Mon 12/21/2026  9:30:18.97" into a date and time. Raises ValueError if it cannot."""
    # Split on spaces and keep the last two parts, so the day name is ignored
    date_and_time = " ".join(text.split()[-2:])
    return datetime.strptime(date_and_time, "%m/%d/%Y %H:%M:%S.%f")


def check_log(log_file):
    """Look at the last run once. Returns (is_ok, reason, worth_waiting)."""
    try:
        lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return False, f"the log file {log_file.name} is missing", False
    except OSError:
        return False, f"the log file {log_file.name} could not be read", False

    # Find the last "Run started" line; everything from there on belongs to the last run
    start_positions = [i for i, line in enumerate(lines) if START_LINE.match(line)]
    not_started = "the weekly run did not start this week"
    if not start_positions:
        return False, not_started, True
    last_run = lines[start_positions[-1]:]

    try:
        started = read_time(START_LINE.match(last_run[0]).group(1))
    except ValueError:
        return False, "the start date of the last run could not be read", False

    # Case 1: nothing started since Monday 00:00 (weekday() is 0 on Monday)
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    monday = today - timedelta(days=today.weekday())
    if started < monday:
        return False, not_started, True

    # Case 2: started, but there is no "Run finished" line after it
    finish_lines = [line for line in last_run if line.startswith("Run finished")]
    if not finish_lines:
        return False, f"the weekly run started at {started:%Y-%m-%d %H:%M} but never finished", True

    finish = FINISH_LINE.match(finish_lines[-1])
    try:
        if not finish:
            raise ValueError("no exit code")
        read_time(finish.group(1))
    except ValueError:
        return False, "the 'Run finished' line of the last run could not be read", False
    exit_code = int(finish.group(2))

    # Case 3: the run tried to tell the analyst, but the message did not arrive
    run_text = "\n".join(last_run)
    if "SLACK: message NOT sent" in run_text:
        return False, "the weekly run finished, but its Slack message was not delivered", False

    # Case 4: the run failed and nobody was told
    if exit_code != 0 and "SLACK: message sent" not in run_text:
        return False, f"the weekly run finished with exit code {exit_code} and no alert was sent", False

    # Case 5: fine. An error code can be fine here, because the analyst already got an alert
    return True, f"the last run finished with exit code {exit_code}, nothing to report", False


def safe_check(log_file):
    """Same as check_log(), but any unexpected error becomes a problem instead of a crash."""
    try:
        return check_log(log_file)
    except Exception as error:
        return False, f"the watchdog could not check the log ({type(error).__name__})", False


def write_watchdog_log(status, reason):
    """Add one line to logs/watchdog.log. A locked file must not stop the Slack message."""
    try:
        WATCHDOG_LOG.parent.mkdir(exist_ok=True)
        with WATCHDOG_LOG.open("a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {status}: {reason}\n")
    except OSError:
        print("Could not write to logs/watchdog.log. If it is open in another program, close it.")


def main():
    # Step 1: read the options
    parser = argparse.ArgumentParser(description="Check that this week's scheduled run went well.")
    parser.add_argument("--log", type=Path, default=SCHEDULED_LOG, metavar="FILE",
                        help="read this log file instead of logs/scheduled_runs.log")
    parser.add_argument("--no-wait", action="store_true",
                        help="decide immediately, without waiting for a run to start or finish")
    parser.add_argument("--test", action="store_true",
                        help='start the Slack text with "[TEST] "')
    args = parser.parse_args()

    # Step 2: check the log, and check again while the run may still be starting or working
    is_ok, reason, worth_waiting = safe_check(args.log)
    waited = 0
    while worth_waiting and not args.no_wait and waited < MAX_WAIT_MINUTES * 60:
        print(f"Not OK yet: {reason}. Checking again in {CHECK_EVERY_SECONDS} seconds...", flush=True)
        time.sleep(CHECK_EVERY_SECONDS)
        waited += CHECK_EVERY_SECONDS
        is_ok, reason, worth_waiting = safe_check(args.log)

    # Step 3: print and log the outcome
    status = "OK" if is_ok else "PROBLEM"
    print(f"{status}: {reason}")
    write_watchdog_log(status, reason)

    # Step 4: tell the analyst, only if there is a problem. notify() never raises an error
    if not is_ok:
        notify(("[TEST] " if args.test else "") +
               f"WATCHDOG: {reason}.\n"
               "Do not assume the report is ready.\n"
               "Check logs/scheduled_runs.log, then run run_scheduled.bat again.")
        sys.exit(1)


if __name__ == "__main__":
    main()
