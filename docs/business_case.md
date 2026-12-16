# Business case: AI-assisted sales performance reporting

## The problem
A BI team prepares a weekly sales performance report with commentary
for senior managers. From data to sign-off it often takes up to 5 working
days, longer for complex reports. Common problems:
- errors in the numbers, found late in review
- late delivery, so decisions wait for the report
- commentary that repeats the numbers instead of explaining them
- different analysts writing in different styles
Each error or unclear comment sends the report back for another review
round, which adds days.

## What the system does
1. Starts automatically every Monday at 7:00.
2. Prepares a summary of the latest complete Monday-Sunday week, compared
   with the same week last year, the previous 4-week average and the previous
   week, with region, category, state and discount breakdowns.
3. Sends that summary to an AI model (Claude Sonnet 5.5, through its API) with
   a written brief with strict rules (use only these numbers, no claims about
   cause, plain English).
4. The AI drafts the headline, key findings, a recommendation and data notes.
5. A checker matches every number in the draft to the right item (region,
   category, state or discount band) and checks the length. If the only problem
   is length, the AI is asked once to shorten the draft. Any wrong number, or a
   draft that is still too long, produces an alert instead of a draft.
6. The draft waits until a person reviews the meaning and approves it.
   Approval is refused while an alert exists.

## Who benefits and how
- BI analysts: less time on repetitive calculation and first drafts.
- Senior managers and sales directors: faster, consistent reports.
- Regional managers: more confidence in figures that are checked.
- End users of the report: more accurate numbers to act on.

## Estimated value (estimates, to be validated with a client)
- Elapsed time: from up to 5 working days to about 1 day.
- Hands-on effort today: about 8 hours per weekly report.
- Hands-on effort with the system: about 1 hour of review
  (longer for complex reports).
- Hours saved per year: (8 - 1) x 52 weeks = 364 hours per report.
- That is roughly 9 working weeks per year, for one weekly report.
- Fewer review rounds, because numbers are checked before review.

## Cost to run
- AI cost: $0.052 to $0.057 per run (actual cost with Claude Sonnet 5.5).
- Per year: about $3 for 52 weekly runs. To check in Excel: =52*0.057 gives
  2.96 at the higher cost, and =52*0.052 gives 2.70 at the lower cost.
- Human review: about 1 hour per report. This is the main cost, not the AI.
- Repeat runs: a week that already has a draft or approved report is skipped
  before the AI call, at no cost. Test mode also has no API cost.
- Why Sonnet: in a 3-run evaluation it passed 3 of 3 at an average of $0.041
  per run. Opus averaged $0.098 per run and failed on false date alarms and
  length. After the brief was expanded with a category bullet, Sonnet ran over
  250 words in 2 of 3 runs, so a one-time automatic shortening step was added.

## Risks and how they are handled
- Invented or misplaced numbers: an automatic checker fails the report if any
  number is not in the data or belongs to a different item (tested with a
  planted wrong number, and by swapping the East and West values; both FAIL).
- Right number, wrong meaning: the checker cannot catch this
  (for example, "all five loss-making states" when ten lost money),
  so a person approves every report.
- Scheduled run on a laptop: the report is only produced if the laptop is on
  and logged in at 7:00 on Monday. Every run is logged, and Task Scheduler
  shows 0x0 for a good run and 0x1 for a stopped report (tested with a
  deliberate failure).
- Duplicate runs: prevented by the skip check. A week that already has a draft
  or approved report is skipped before the AI call, unless a person asks for a
  new version, and a week cannot be approved twice.
- API key: kept in a .env file that Git ignores.
- Different wording on each run: the brief and checker stay fixed,
  and a person approves the final text.
- Data quality: duplicates and unclear values are flagged, not
  silently deleted.
- Exchange rates: converted figures are labelled as indicative,
  with the rate date and source shown.

## What it does not do yet
- It does not deliver the approved report by email or Slack (planned with n8n).
- It does not run without the laptop being on and logged in.
- It does not receive new data: the practice data ends in December 2017, so
  scheduled runs now skip an already-approved week.
- It has been tested on practice data only, not live client data.