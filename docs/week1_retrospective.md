# Week 1 retrospective

## What I built
A reporting pipeline with automated validation: it prepares verified KPIs
from raw sales data, has AI draft an executive commentary, and checks every
number in the commentary against the data. Along the way I also built:
- a KPI report with discount analysis, checked against Excel
- a data cleaning script that flags suspicious rows instead of deleting them
- a script that pulls live exchange rates from an API, safe to rerun and
  safe when the internet is down
- a business case, user stories and a demo video

## What was hardest, and how I got past it
Getting familiar with Python and the way of working (terminal, Git, Claude
Code). I got past it slowly, by doing more each day and asking questions
whenever a step was unclear. By the end of the week, running scripts,
reading results and saving to GitHub had become routine.

## What the AI got wrong, and how I caught it
The AI sometimes gave incorrect code or conclusions. Reviewing its work,
or asking it to check again, usually fixed it. Specific examples:
- It concluded a 20% discount cap "would most likely fix" the losses, but
  the data showed 1-20% discounts on Tables still lost money.
- It offered to delete duplicate rows that could have been real orders.
- It changed my data cleaning decision (fix to flag) without telling me.
- It described a data source from memory, and the source had changed.
- It wrote "all five loss-making states" when 10 states lost money. The
  number checker could not catch this, because the numbers were real;
  only reading the meaning did.

## What I will do differently in Week 2
Spend more time understanding what each step does and why before running
it, so the technical side makes sense to me and not just the results.