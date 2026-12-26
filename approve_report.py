"""Approve a weekly commentary draft: move it from reports/drafts to reports/approved.

Run:
  python approve_report.py 2017-12-18 --approver "Your Name"
  python approve_report.py 2017-12-18 --approver "Your Name" --test   (works on reports/test/)

Refuses if:
  - there is no draft for that week
  - there is an alert for that week (review it, then delete the alert file yourself)
  - that week has already been approved (so an approved report is never overwritten)
Every approval adds one row to reports/approval_log.csv.
After approving, the report is emailed through n8n (see deliver_report.py).
If the email fails, the approval stays valid and the script exits with code 1.
"""

import argparse
import csv
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

from deliver_report import deliver, resend_command

FOLDER = Path(__file__).parent
LOG_HEADER = ["approved_time", "week_start", "approver", "approved_file"]


def refuse(message):
    """Explain why nothing was approved, and end the script."""
    print(f"NOT APPROVED: {message}")
    sys.exit(1)


def main():
    # Step 1: read the week and the approver's name
    parser = argparse.ArgumentParser(description="Approve a weekly commentary draft.")
    parser.add_argument("week_start", help="Monday the week starts, e.g. 2017-12-18")
    parser.add_argument("--approver", required=True, help="name of the person approving")
    parser.add_argument("--test", action="store_true", help="approve a test draft in reports/test/")
    args = parser.parse_args()

    # Step 2: check the date is a real date written as YYYY-MM-DD
    try:
        week_start = date.fromisoformat(args.week_start).isoformat()
    except ValueError:
        refuse(f"'{args.week_start}' is not a date in the form YYYY-MM-DD.")
    approver = args.approver.strip()
    if not approver:
        refuse("the approver's name is empty.")
    # The placeholder from the copied command, ignoring upper/lower case and extra spaces
    if " ".join(approver.split()).lower() == "your name":
        refuse('type your own name instead of "Your Name".')

    # Step 3: work out the file locations
    reports = FOLDER / "reports" / ("test" if args.test else "")
    draft = reports / "drafts" / f"{week_start}_commentary.md"
    alert = reports / "alerts" / f"{week_start}_ALERT.md"
    approved = reports / "approved" / f"{week_start}_commentary.md"
    log_file = reports / "approval_log.csv"

    # Step 4: the safety checks. The alert check comes first, because it matters most.
    if alert.exists():
        refuse(f"there is an alert for this week: {alert.relative_to(FOLDER)}. "
               "Review it; if the problem is resolved, delete the alert file and try again.")
    if not draft.exists():
        refuse(f"there is no draft for this week ({draft.relative_to(FOLDER)} does not exist).")
    if approved.exists():
        refuse(f"this week is already approved: {approved.relative_to(FOLDER)}.")

    # Step 5: check the log can be written BEFORE moving anything,
    # so there is never an approval without a log row
    approved.parent.mkdir(parents=True, exist_ok=True)
    try:
        log_file.open("a").close()
    except PermissionError:
        refuse(f"cannot write to {log_file.relative_to(FOLDER)}. If it is open in Excel, close it.")

    # Step 6: move the draft, then log the approval
    shutil.move(draft, approved)
    is_new_log = log_file.stat().st_size == 0
    with log_file.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if is_new_log:
            writer.writerow(LOG_HEADER)
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), week_start, approver,
                         approved.relative_to(FOLDER).as_posix()])

    print(f"APPROVED by {approver}: {approved.relative_to(FOLDER)}")
    print(f"Logged in {log_file.relative_to(FOLDER)}")

    # Step 7: email the approved report. If that does not work, the approval still stands.
    result = deliver(week_start, test=args.test)
    if result != "sent":
        print("The approval above is saved and still valid. Do not approve again.")
        print(f"If the email still needs sending (see above), use: {resend_command(week_start, args.test)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
