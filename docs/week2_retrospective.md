# Week 2 retrospective

## What I built
A weekly sales report that runs by itself every Monday at 7:00, with AI
commentary that is checked and approved before anyone reads it:
- a weekly summary: the latest complete week against the same week last
  year, the previous 4-week average and the previous week, with region,
  category, state and discount breakdowns
- a number checker that matches each number to the right item, and checks
  the length, tested with a planted wrong number and a swap test
- a direct API connection to Claude, with the key kept out of the code
- a model evaluation: Sonnet passed every run at less than half the cost
  of Opus
- one command for the whole pipeline: a one-time shortening retry, an alert
  instead of a draft when a number is wrong, and a human approval step
- a scheduled run with a skip check (no paying twice) and honest results
  in Task Scheduler (0x0 for a good run, 0x1 for a stopped report)
- an updated README, business case, user stories, client talking points
  and a public demo video

## What worked
Starting each step with the "why", before any commands, helped me
understand what each part does and what it protects against.

## What was hardest, and how I got past it
Explaining the whole system with confidence. I understand each part, but
putting it together for a client still takes practice. I now have a
one-page system map and short practice answers to rehearse from.

## What the AI got wrong, and how it was caught
- The recommendation drifted from a 20% discount threshold to 40%. Fixed by
  making 20% a fixed policy in the brief.
- The checker matched numbers to the wrong region. Fixed with a checker
  that knows which item each number belongs to, proven by a swap test.
- Opus raised false alarms on comparison dates. Fixed with date windows,
  and part of why Sonnet was chosen.
- The AI cannot count its own words reliably. Fixed with a length check
  in code and one automatic shortening retry.
- A fresh Claude Code session read "yes, save it" as a Git commit and never
  made the change. Lesson: always give a new session the full instruction.
- The scheduled starter file reported success even when the report was
  stopped. Caught by deliberately testing a failure, then fixed.
- The first project summary said Sonnet passed 3 of 3, but left out a
  later round where it ran too long. Corrected, so the documents tell the
  whole story.

## What I will do differently in Week 3
- Explain one part of the system out loud at the start of each session.
- Use the system map and practice answers to build confidence.
- In the next demo, check that the file path on screen matches what I say.
- Keep what worked: the why first, short steps, commands in boxes, and
  checking every number.