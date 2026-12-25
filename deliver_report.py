"""Send an approved weekly commentary by email, through the n8n webhook.

Run:
  python deliver_report.py 2017-12-18
  python deliver_report.py 2017-12-18 --test    (works on reports/test/, subject starts with [TEST])
  python deliver_report.py 2017-12-18 --force   (send again, even if the log already shows "sent")

Refuses if:
  - there is no approved report for that week (only approved reports can be sent)
  - the delivery log already shows "sent" for that week (unless --force is used)
Every attempt adds one row to reports/delivery_log.csv, with one of three results:
  sent         n8n replied HTTP 200 and the mail server accepted at least one address
  failed       n8n could not be reached, replied with an error, or accepted no address
  unconfirmed  no clear answer came back, so the email may or may not have been sent
The log never holds email addresses or n8n's raw reply, because this repository is public.
"""

import argparse
import csv
import http.client
import json
import socket
import sys
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path

# SETTING: the n8n webhook address that sends the email
N8N_WEBHOOK_URL = "http://localhost:5678/webhook/weekly-report"
TIMEOUT_SECONDS = 60

FOLDER = Path(__file__).parent
LOG_HEADER = ["delivery_time", "week_start", "result", "reason"]


def resend_command(week_start, test):
    """The command a person can copy to try sending again."""
    return f"python deliver_report.py {week_start}" + (" --test" if test else "")


def already_sent(log_file, week_start):
    """True if the delivery log has a "sent" row for this week."""
    if not log_file.exists():
        return False
    with log_file.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row.get("week_start") == week_start and row.get("result") == "sent":
                return True
    return False


def write_log_row(log_file, week_start, result, reason):
    """Add one row to the delivery log (with a header if the log is new)."""
    is_new_log = not log_file.exists() or log_file.stat().st_size == 0
    with log_file.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if is_new_log:
            writer.writerow(LOG_HEADER)
        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), week_start, result, reason])


def accepted_list(reply_text):
    """Find the "accepted" list in n8n's reply. The reply may be one object or a list holding one.
    Returns None if the reply cannot be read or has no "accepted" list."""
    try:
        reply = json.loads(reply_text)
    except ValueError:
        return None
    if isinstance(reply, list) and len(reply) == 1:
        reply = reply[0]
    if isinstance(reply, dict) and isinstance(reply.get("accepted"), list):
        return reply["accepted"]
    return None


def send_to_n8n(week_start, subject, report):
    """POST the report to n8n. Returns (result, reason) with short fixed reasons."""
    body = json.dumps({"week": week_start, "subject": subject, "report": report},
                      ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(N8N_WEBHOOK_URL, data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
            reply_text = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError:
        # n8n answered, but with an error code (e.g. 404 webhook not active, 500 workflow error)
        return "failed", "n8n_error_reply"
    except urllib.error.URLError as error:
        # A timeout while connecting is reported here too: treat it as "may have been sent"
        if isinstance(error.reason, (TimeoutError, socket.timeout)):
            return "unconfirmed", "timeout"
        return "failed", "n8n_unreachable"
    except (TimeoutError, socket.timeout):
        # The request went out, but no answer came within the time limit
        return "unconfirmed", "timeout"
    except (ConnectionError, http.client.HTTPException):
        # The connection broke after the request went out: n8n may still have sent the email
        return "unconfirmed", "connection_dropped"

    if status != 200:
        return "failed", "n8n_error_reply"
    accepted = accepted_list(reply_text)
    if accepted is None:
        # HTTP 200 but no readable "accepted" list: n8n ran, so the email may have gone out
        return "unconfirmed", "reply_unreadable"
    if not accepted:
        return "failed", "accepted_empty"
    return "sent", "accepted"


def deliver(week_start, test=False, force=False):
    """Send the approved report for one week. Prints what happened and what to do next.
    Returns "sent", "failed", "unconfirmed" or "refused"."""
    # Step 1: work out the file locations
    reports = FOLDER / "reports" / ("test" if test else "")
    approved = reports / "approved" / f"{week_start}_commentary.md"
    log_file = reports / "delivery_log.csv"
    resend = resend_command(week_start, test)

    # Step 2: the safety checks
    if not approved.exists():
        print(f"NOT SENT: only approved reports can be sent, and "
              f"{approved.relative_to(FOLDER)} does not exist.")
        return "refused"
    if already_sent(log_file, week_start) and not force:
        print(f"NOT SENT: {log_file.relative_to(FOLDER)} already shows this week as sent. "
              f"To send it again anyway, run: {resend} --force")
        return "refused"

    # Step 3: check the log can be written BEFORE sending,
    # so there is never a delivery without a log row
    try:
        log_file.open("a").close()
    except PermissionError:
        print(f"NOT SENT: cannot write to {log_file.relative_to(FOLDER)}. "
              f"If it is open in Excel, close it, then run: {resend}")
        return "refused"

    # Step 4: build the email and send it to n8n
    subject = ("[TEST] " if test else "") + f"Weekly sales report: week starting {week_start}"
    report = approved.read_text(encoding="utf-8")
    result, reason = send_to_n8n(week_start, subject, report)

    # Step 5: log the attempt (result and fixed reason only, never addresses or n8n's reply)
    try:
        write_log_row(log_file, week_start, result, reason)
        logged = f"Logged in {log_file.relative_to(FOLDER)}"
    except PermissionError:
        logged = (f"WARNING: could not write to {log_file.relative_to(FOLDER)} (open in Excel?). "
                  f"Add this row by hand: {week_start}, {result}, {reason}")

    # Step 6: tell the person what happened and what to do
    if result == "sent":
        print(f"SENT: {subject}")
    elif result == "unconfirmed":
        print(f"UNCONFIRMED ({reason}): n8n did not give a clear answer, so the email MAY have been sent.")
        print("Check the recipients' inbox (and the n8n Executions list) BEFORE resending.")
        print(f"Only if it did not arrive, run: {resend}")
    else:
        advice = {
            "n8n_unreachable": "n8n could not be reached. Check that Docker and the n8n container are running.",
            "n8n_error_reply": "n8n replied with an error. Check that the workflow is active and look at "
                               "its last run in the n8n Executions list.",
            "accepted_empty": "the mail server accepted no address. Check the recipient list and the "
                              "email settings in the n8n workflow.",
        }[reason]
        print(f"FAILED ({reason}): {advice}")
        print(f"Nothing was sent. When fixed, run: {resend}")
    print(logged)
    return result


def main():
    # Step 1: read the week and the options
    parser = argparse.ArgumentParser(description="Email an approved weekly commentary through n8n.")
    parser.add_argument("week_start", help="Monday the week starts, e.g. 2017-12-18")
    parser.add_argument("--test", action="store_true", help="send a test report from reports/test/")
    parser.add_argument("--force", action="store_true", help="send even if the log already shows sent")
    args = parser.parse_args()

    # Step 2: check the date is a real date written as YYYY-MM-DD
    try:
        week_start = date.fromisoformat(args.week_start).isoformat()
    except ValueError:
        print(f"NOT SENT: '{args.week_start}' is not a date in the form YYYY-MM-DD.")
        sys.exit(1)

    # Step 3: send, and exit with 0 only when the email was sent
    result = deliver(week_start, test=args.test, force=args.force)
    sys.exit(0 if result == "sent" else 1)


if __name__ == "__main__":
    main()
