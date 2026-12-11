# User stories: AI-assisted sales performance reporting

## 1. Sales director: trust the numbers
As a sales director, I want every number in the commentary checked against
the source data, so that I can act on the report without rechecking it myself.

Acceptance criteria:
- Every number in the commentary is listed as VERIFIED or NOT FOUND.
- Any NOT FOUND number makes the check FAIL.
- A planted wrong number (14.9% changed to 19.4%) is caught in testing.

Status: Done (check_commentary.py)

## 2. BI analyst: spend time on insight, not repetition
As a BI analyst, I want the weekly KPIs and a first draft of the commentary
produced automatically, so that I spend my time reviewing and adding insight
instead of rebuilding the same tables every week.

Acceptance criteria:
- One command produces the KPI summary from the raw data file.
- The KPI totals match a manual Excel check (total sales, total profit, margin).
- A draft commentary is produced in a fixed format: headline, 4-5 findings,
  one recommendation, data notes, under 200 words.

Status: Done (prepare_summary.py, prompts/commentary.md); AI step still manual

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
- The AI step calls the model directly through an API (no manual step).
- If the number check FAILS, the report is not sent and the analyst is alerted.
- A person approves the commentary before it goes out.
- Each run's output is saved with its date, so earlier versions are kept.

Status: Not started (Week 2 backlog)
## 6. IT lead: the API key never leaks
As the IT lead, I want the API key kept out of the code, the chat and the repository, so that it cannot be stolen or misused.

Acceptance criteria:
- The key is stored only in a .env file that Git ignores.
- git status never lists .env.
- No script prints the key.
- The AI assistant is instructed never to open the .env file.
- The key has an expiry date and a monthly spending limit.

Status: Done (Week 2 Day 3)