# AI-assisted sales performance reporting

A weekly reporting pipeline that turns raw sales data into an executive
commentary drafted by AI. It runs on a schedule, checks every number in the
commentary against the source data, and waits for a person to approve the
final version.

Demo video (about 3 minutes): [Watch the demo](https://youtu.be/qMH94-WTb9s)

## The business problem
A BI team preparing a weekly sales report with commentary can take up to
5 working days from data to sign-off. Errors in the numbers are found late,
commentary often repeats the numbers instead of explaining them, and each
correction adds another review round.

## How it works
Windows Task Scheduler starts `run_scheduled.bat` every Monday at 7:00, which
runs `run_weekly_report.py`. That one command does the following:

1. **Prepare the numbers** (`prepare_weekly_summary.py`): takes the latest
   complete Monday-Sunday week and compares it with the same week last year,
   the previous 4-week average and the previous week, with region, category,
   state and discount breakdowns.
2. **Skip check:** if that week already has a draft or an approved report, the
   run stops here, before the AI call, at no cost.
3. **Draft the commentary** (`generate_commentary.py`): sends the summary and a
   written brief (`prompts/weekly_commentary.md`) to Claude Sonnet 5.5 through
   the API.
4. **Check the draft** (`check_commentary.py`): checks every number and the
   length.
   - Pass: the draft is saved in `reports/drafts`.
   - Too long, with no other problem: the AI is asked once to shorten it, then
     it is checked again.
   - Any wrong number, or still too long: an alert file is written instead of
     a draft.
5. **Approve:** the draft waits until a person reviews it and runs
   `approve_report.py`.

## How quality is controlled
- **Wrong numbers:** the checker matches each number to the right item (region,
  category, state or discount band), not just anywhere in the data. Two tests
  both gave FAIL, as they should: a planted wrong number (West -$9.6K) and a
  swap test (East and West values exchanged).
- **Length:** at most 250 words and 6 bullets, with no sub-bullets.
- **Right number, wrong meaning:** the checker cannot catch this, so a person
  approves every report. Approval is refused while an alert exists, and a week
  cannot be approved twice.
- **Run history:** every run is logged in `reports/pipeline_log.csv` and
  `logs/scheduled_runs.log`. Task Scheduler shows 0x0 for a good run and 0x1
  for a stopped report, tested with a deliberate failure.
- **Model choice:** each model was run 3 times. Sonnet passed 3 of 3 at an
  average of $0.041 per run. Opus averaged $0.098 per run and failed on false
  date alarms and length. After the brief was expanded with a category bullet,
  Sonnet ran over 250 words in 2 of 3 runs, so a one-time automatic shortening
  step was added.
- **API key:** kept in a `.env` file that Git ignores.

## Current status and limits
- The weekly pipeline works from raw data to approved report, on a schedule.
- Real cost is $0.052 to $0.057 per run with Sonnet, about $3 a year for 52
  weekly runs, plus about 1 hour of human review per report.
- It runs on a laptop that must be on and logged in at 7:00 on Monday.
- The approved report is not yet delivered by email or Slack (planned with n8n).
- The practice data ends in December 2017, so scheduled runs now skip an
  already-approved week.
- Tested on public practice data only, never client data.

## How to run
Requires Python 3 and three packages:
`python -m pip install pandas anthropic python-dotenv`

A real run also needs an Anthropic API key in a `.env` file, saved as
`ANTHROPIC_API_KEY`. Test mode does not.

| What you want to do | Command |
|---|---|
| Try the whole pipeline with no API cost (test mode) | `python run_weekly_report.py --test-draft tests/short.md --force` |
| Produce the weekly report (uses the API) | `python run_weekly_report.py` |
| Make a new version of a week that would be skipped (uses the API) | `python run_weekly_report.py --force` |
| Approve a draft, using the Monday the week starts | `python approve_report.py 2017-12-18 --approver "Your Name"` |
| Run it the way the scheduler does | `run_scheduled.bat` |

Test mode uses the commentary file you give it instead of calling the AI, and
saves its results in `reports/test/`, away from the real reports. `--force` lets
you repeat the test for the same week.

Before using `run_scheduled.bat` on another computer, change the Python location
at the top of the file. Then set Task Scheduler to start it every Monday at 7:00.

## Earlier stage: Week 1 snapshot
The first version was a one-off commentary on a practice dataset with no dates,
so it shows totals but no trends. The AI step was run by hand in Claude Code.

Key findings:
- Discounts above 20% are associated with losses: full-price sales earn a
  29.5% margin, while the 41-80% discount band runs at -77.4%.
- 10 of 49 states lose money; Texas has the largest loss.
- Tables are the biggest loss-making sub-category.

These show association, not cause.

Testing also showed why a person must review the meaning: the AI described the
5 lowest-profit states as "all five loss-making states" when 10 states lost
money. This was fixed by giving the AI the missing fact.

To repeat it: run `python prepare_summary.py`, ask Claude Code to follow
`prompts/commentary.md` using `data/kpi_summary.json` and save
`output/commentary.md`, then run `python check_commentary.py`.

Other Week 1 scripts:
- `kpi_report.py`: KPI report with discount and currency sections
- `fetch_rates.py`: exchange rates from the Frankfurter API; converted figures
  are indicative only, shown with the rate date and source
- `clean_data.py`: data cleaning practice on `data/messy_sales.csv`; suspicious
  rows are flagged with a reason, not silently deleted (see `cleaning_log.csv`
  and `cleaning_decisions.md`)

## Project documents
- `docs/business_case.md`: problem, value estimate, costs and risks
- `docs/user_stories.md`: user stories with acceptance criteria and backlog
- `ai-mistakes-log.md`: AI errors found during the build and how they were handled

## Author
Ahmed Mounir: Business Intelligence consultant, 12+ years in FMCG and retail
analytics. [LinkedIn](https://www.linkedin.com/in/ahmedmouniir/)
