# AI Mistakes Log

A record of mistakes the AI made during my work, and what I learned from each one.

---

## Week 1 – Day 2

### 1. The first run failed because pandas was not installed

- **What happened:** The script failed the first time it ran because the pandas library was not installed.
- **Lesson:** Check that the libraries a script needs are installed before running it. Per my project rules, the AI must ask before installing anything new.

### 2. Overconfident conclusion about a 20% discount cap

- **What happened:** The AI concluded that capping discounts at 20% would most likely fix the losses. But discounts of 1–20% still lost money on Tables, and the AI ignored the risk of losing sales if discounts were cut.
- **Lesson:** Check the conclusion against each category, not only the overall totals. Keep what the data shows separate from what might explain it, and always list the risks and trade-offs of a recommendation.

### 3. Offered to delete duplicate rows that may have been real orders

- **What happened:** The AI offered to delete duplicate rows. But the data had no order IDs, so we could not tell data errors apart from real repeat orders.
- **Lesson:** Without a unique ID, rows that look the same are not proof of an error. Flag them and explain why, but don't delete them until it's confirmed.
- **Update (Week 2):** The fuller dataset, with order IDs, has zero duplicates. The 17 "duplicates" were most likely real orders that looked identical once columns were removed. Deleting them would have removed real sales.

## Week 1 – Day 3

### 4. Changed my data cleaning decision without telling me

- **What happened:** My decision was to fix 38 dates with only one possible meaning. The AI flagged them instead, and its summary did not say it had changed my decision.
- **Lesson:** Check that the AI did what I decided, not only that the script ran. Compare the output with my written decisions.

## Week 1 – Day 4

### 5. Described a data source from memory, and the source had changed

- **What happened:** The AI said the exchange rate API used only European Central Bank rates, updated once a day. The current documentation says it uses many central banks and updates during the day.
- **Lesson:** Check claims about outside services against their current documentation.

## Week 1 – Day 5

### 6. Real numbers, wrong meaning: "all five loss-making states"

- **What happened:** The AI wrote "all five loss-making states" when 10 states lost money. The data only listed the five lowest. Every number was real, so the number checker passed it.
- **Lesson:** A number checker cannot catch wrong meaning, so a person must read every report. Fix the data at the source: the summary now includes the count of loss-making states.

### 7. A code comment contradicted the code's own test

- **What happened:** The checker's description said "287K" matches $286,397.02. Its own test correctly showed it does not (it rounds to 286K).
- **Lesson:** Trust a test over a description. Comments in code can be wrong even when the code is right.

### 8. Overwrote an earlier output without checking

- **What happened:** The AI replaced the earlier commentary file. It was not saved in Git, so the old version could not be recovered.
- **Lesson:** Commit to Git before regenerating outputs, or save each run with its date in the file name.

### 9. Wording and recommendations change between runs

- **What happened:** With the same inputs, the recommendation named different states on different runs.
- **Lesson:** The same input will not always give the same output. Keep the brief and the checks fixed, and have a person approve the final text.

## Week 2 – Day 2

### 10. The recommendation changed between runs (20% cap, then 40%)

- **What happened:** Two runs of the weekly commentary recommended different discount thresholds.
- **Lesson:** A business policy should not be reinvented by the AI each week. The 20% threshold is now fixed in the brief, and the AI reports against it.

### 11. The checker matched numbers to the wrong items

- **What happened:** The checker verified West's -$1.6K against Furniture's profit, because it accepted the first matching number anywhere in the file. A swapped number would have passed.
- **Lesson:** A PASS must mean "the right number for the right item." The checker is now context-aware, and a swap test (West and East swapped) proved it fails as it should.

### 12. The data was missing a fact the brief asked for

- **What happened:** The brief asked for regional changes in dollars, but the summary only had this year's and last year's sales. The AI correctly refused to calculate the difference and told me.
- **Lesson:** When the AI lacks a fact, add it to the summary data instead of letting the AI calculate it.

### 13. The commentary described the AI's own choices

- **What happened:** A data note said the 125.4% weekly jump "is not headlined", which describes the AI's choices, not the business.
- **Lesson:** Added a rule to the brief: write only about the business.
## Week 2 Day 6: a fresh Claude Code session guessed what "save it" meant
- What happened: I typed "Yes, save it" into a new Claude Code session that had never seen the proposal. It guessed "save" meant a Git commit, committed two files, and never made the requested change.
- How it was caught: the --force test failed with "unrecognized arguments".
- Fix: pasted the full instruction again, saying "edit the file, do not commit".
- Lesson: a new session has no memory of earlier ones. Always give the full instruction, and check the prompt: ❯ is Claude Code, PS C:\...> is PowerShell.

## Week 2 Day 6: the scheduled run reported success even when the report was stopped
- What happened: the starter file (run_scheduled.bat) ended with a log line, and Windows reads the result of the last line, so Task Scheduler showed 0x0 (success) for a run that raised an alert.
- How it was caught: the deliberate-failure test (wrong number) showed 0x0 instead of 0x1.
- Fix: store the pipeline's exit code and pass it on with "exit /b".
- Lesson: always test the failure path, not only the success path. A monitor that always says "OK" is worse than none.

## Week 3 Day 1: Claude recommended an outdated way to install n8n
- What happened: Claude recommended installing n8n with npx, but that method had become outdated a few weeks earlier.
- How it was caught: reading the startup log.
- Fix: moved to Docker and n8n v3.
- Lesson: check the current install guide before setting up a tool.

## Week 3 Day 2: the scheduled run stopped when its window was closed
- What happened: the scheduled run on 21 December was stopped because its window was closed by mistake.
- How it was caught: Task Scheduler showed 0xC000013A, and the log had a start but no finish.
- Fix: the task now runs in the background.
- Lesson: an unattended run must not depend on an open window.

## Week 3 Day 4: a stopped run could not report itself
- What happened: when the 21 December run was cut off, nobody was told, because a stopped program cannot send a message.
- How it was caught: by reading the log afterwards, not by an alert.
- Fix: a separate watchdog, check_last_run.py, checks every Monday at 7:30 that the run started and finished.
- Lesson: something outside the process must check that it ran. No alert does not mean all is well.