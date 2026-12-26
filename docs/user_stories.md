# User stories: AI-assisted sales performance reporting

## 1. Sales director: trust the numbers
As a sales director, I want every number in the commentary checked against
the source data, so that I can act on the report without rechecking it myself.

Acceptance criteria:
- Every number in the commentary is listed as VERIFIED or NOT FOUND.
- Any NOT FOUND number makes the check FAIL.
- A planted wrong number (14.9% changed to 19.4%) is caught in testing.
- Each number is checked against the right item (region, category, state or
  discount band), not just anywhere in the data.
- Swap test: exchanging the East and West values makes the check FAIL.

Status: Done (check_commentary.py)

## 2. BI analyst: spend time on insight, not repetition
As a BI analyst, I want the weekly KPIs and a first draft of the commentary
produced automatically, so that I spend my time reviewing and adding insight
instead of rebuilding the same tables every week.

Acceptance criteria:
- One command produces the KPI summary from the raw data file.
- The KPI totals match a manual Excel check (total sales, total profit, margin).
- A draft commentary is produced in a fixed format: headline, up to 6 bullets,
  one recommendation and data notes, at most 250 words, no sub-bullets.

Status: Done. The AI step now runs through the API (run_weekly_report.py,
prepare_weekly_summary.py, generate_commentary.py, prompts/weekly_commentary.md)

## 3. Finance manager: no misleading currency figures
As a finance manager, I want any converted currency figures to show the rate
date and source, and be labelled as indicative, so that nobody mistakes them
for official financial reporting.

Acceptance criteria:
- Converted figures show the rate date and the rate source.
- A note states that figures are indicative and not for financial reporting.
- Rates are not saved twice for the same date and currency.
- If the rate service is unavailable, fetch_rates.py shows a clear message
  and saves nothing; the report keeps using the last saved rates and shows
  their date.

Status: Done (fetch_rates.py, kpi_report.py)
Open question for a real client: which official rate source finance requires.

## 4. Data quality reviewer: nothing deleted silently
As the person responsible for data quality, I want suspicious rows flagged
with a reason rather than deleted or changed, so that I can decide with the
data owner what is correct.

Acceptance criteria:
- The original data file is never modified.
- Only exact duplicates (same order ID and all values) are removed.
- Every other issue is kept and flagged in a review_flag column with a reason.
- A cleaning log lists every row changed, removed or flagged, and why.

Status: Done (clean_data.py, cleaning_log.csv, cleaning_decisions.md)

## 5. Regional manager: the report arrives on time, every week
As a regional manager, I want the report to be produced and sent automatically
every Monday morning, so that I can use it in the weekly team meeting.

Acceptance criteria:
- The full pipeline runs on a schedule without anyone starting it.
  **Met:** Windows Task Scheduler starts it every Monday at 7:00. The laptop
  must be on and awake; sending the email also needs Docker running.
  A second scheduled task (check_last_run.py, Mondays at 7:30) checks that the
  run started and finished, and sends a Slack message if it did not.
- The AI step calls the model directly through an API (no manual step).
  **Met:** generate_commentary.py calls Claude Sonnet 5.5.
- If the number check FAILS, the report is not sent and the analyst is alerted.
  **Met:** an alert file is written instead of a draft, and Task Scheduler
  shows 0x1. The analyst also gets a Slack message (notify_analyst.py, n8n).
- A person approves the commentary before it goes out.
  **Met:** the draft waits until a person runs approve_report.py. Approving now
  emails the report automatically (approve_report.py, deliver_report.py, n8n).
- Each run's output is saved with its date, so earlier versions are kept.
  **Not fully met:** each week has its own dated file and every run is logged,
  but a new version of the same week (--force) replaces that week's earlier
  draft.

Every delivery is logged as sent, failed or unconfirmed. If n8n is off, the
approval stays valid and one command resends the report. A week already sent is
refused, so nobody gets it twice. Tested with n8n switched off on
25 December 2026.

Status: Done for email delivery (Week 3 Day 3). Slack alerts and the watchdog
were added and tested on 26 December 2026 (Week 3 Day 4). Known limit: both
send through n8n, so if n8n or Docker is off, the problem is only written to
the logs on the laptop. One criterion is not fully met: --force
replaces that week's earlier draft.

## 6. IT lead: the API key never leaks
As the IT lead, I want the API key kept out of the code, the chat and the repository, so that it cannot be stolen or misused.

Acceptance criteria:
- The key is stored only in a .env file that Git ignores.
- git status never lists .env.
- No script prints the key.
- The AI assistant is instructed never to open the .env file.
- The key has an expiry date and a monthly spending limit.

Status: Done (Week 2 Day 3)

## 7. IT lead: the email password stays in n8n
As the IT lead, I want the password that sends reports kept only inside n8n, so that it cannot leak through code, chat or the repository.

Acceptance criteria:
- The password is stored only in n8n's saved credentials.
- It is an app password, separate from the real account password, and can be cancelled on its own.
- No script or file in this repository contains it.
- For a client, sending uses the company's own email system, not a personal account.

Status: Done for the demo (Week 3 Day 2). The last point applies when a client project starts.
