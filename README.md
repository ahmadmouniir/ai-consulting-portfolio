# AI-assisted sales performance reporting

A reporting pipeline that turns raw sales data into an executive commentary
drafted by AI, with an automatic check that every number in the commentary
matches the source data, and a person approving the final version.

Demo video (75 seconds): [Watch the demo](https://youtu.be/TW-qMT1mRvI)

## The business problem
A BI team preparing a weekly sales report with commentary can take up to
5 working days from data to sign-off. Errors in the numbers are found late,
commentary often repeats the numbers instead of explaining them, and each
correction adds another review round.

## How it works
1. `prepare_summary.py` builds a verified summary of the key figures
   (`data/kpi_summary.json`) from the raw sales data.
2. An AI model receives only that summary plus a written brief with strict
   rules (`prompts/commentary.md`): use only these numbers, no claims about
   cause, plain English, under 200 words.
3. The AI writes the commentary (`output/commentary.md`): headline, key
   findings, one recommendation and data notes.
4. `check_commentary.py` confirms every number in the commentary exists in
   the data, and fails the check if any number is invented.
5. A person reviews the meaning before the report is sent.

## Key findings (practice dataset)
- Discounts above 20% are associated with losses: full-price sales earn a
  29.5% margin, while the 41-80% discount band runs at -77.4%.
- 10 of 49 states lose money; Texas has the largest loss.
- Tables are the biggest loss-making sub-category.
These show association, not cause.

## How quality is controlled
- Invented numbers: caught by the checker (tested with a planted error).
- Right number, wrong meaning: the checker cannot catch this, so every
  report is reviewed by a person. Example found in testing: the AI described
  the 5 lowest-profit states as "all five loss-making states" when 10 states
  lost money. Fixed by giving the AI the missing fact.
- Data quality: suspicious rows are flagged with a reason, not silently
  deleted (clean_data.py, cleaning_log.csv and cleaning_decisions.md).
- Currency conversion: shown as indicative only, with the rate date and
  source (`fetch_rates.py`).

## Current status and limits
- The AI step is currently run manually with Claude Code; a direct API
  connection is planned.
- It does not yet run on a schedule.
- The practice data (Sample Superstore) has no dates, so it shows no trends.
- Tested on public practice data only, never client data.

## Project documents
- `docs/business_case.md`: problem, value estimate, costs and risks
- `docs/user_stories.md`: user stories with acceptance criteria and backlog
- `ai-mistakes-log.md`: AI errors found during the build and how they were handled

## How to run
Requires Python 3 and pandas (`pip install pandas`).
1. `python prepare_summary.py`
2. Ask Claude Code to follow `prompts/commentary.md` using
   `data/kpi_summary.json` and save `output/commentary.md`
3. `python check_commentary.py`

Other scripts: `kpi_report.py` (KPI report with discount and currency
sections), `fetch_rates.py` (exchange rates from the Frankfurter API),
`clean_data.py` (data cleaning practice on `data/messy_sales.csv`).

## Author
Ahmed Mounir: Business Intelligence consultant, 12+ years in FMCG and retail
analytics. [LinkedIn](https://www.linkedin.com/in/ahmedmouniir/)