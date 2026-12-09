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
1. Prepares a verified summary of the key figures from the raw data.
2. Gives an AI model that summary plus a written brief with strict rules
   (use only these numbers, no claims about cause, plain English).
3. The AI drafts the headline, key findings, a recommendation and data notes.
4. A checker confirms every number in the draft exists in the data,
   and a person reviews the meaning before it is sent.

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
- Today: the AI step is run manually, with no API cost.
- Planned: a small API cost per run, plus about 1 hour of human review.

## Risks and how they are handled
- Invented numbers: an automatic checker fails the report if any number
  is not in the data (tested with a planted error).
- Right number, wrong meaning: the checker cannot catch this
  (for example, "all five loss-making states" when ten lost money),
  so a person reviews every report before it is sent.
- Different wording on each run: the brief and checker stay fixed,
  and a person approves the final text.
- Data quality: duplicates and unclear values are flagged, not
  silently deleted.
- Exchange rates: converted figures are labelled as indicative,
  with the rate date and source shown.

## What it does not do yet
- It does not run on a schedule; the AI step is run by hand.
- It is not yet connected to an AI API.
- The practice data has no dates, so it cannot show trends.
- It has been tested on one practice dataset, not live client data.