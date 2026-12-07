# AI Mistakes Log

A record of mistakes the AI made during my work, and what I learned from each one.

---

## Day 2

### 1. The first run failed because pandas was not installed

- **What happened:** The script failed the first time it ran because the pandas library was not installed.
- **Lesson:** Check that the libraries a script needs are installed before running it. Per my project rules, the AI must ask before installing anything new.

### 2. Overconfident conclusion about a 20% discount cap

- **What happened:** The AI concluded that capping discounts at 20% would most likely fix the losses. But discounts of 1–20% still lost money on Tables, and the AI ignored the risk of losing sales if discounts were cut.
- **Lesson:** Check the conclusion against each category, not only the overall totals. Keep what the data shows separate from what might explain it, and always list the risks and trade-offs of a recommendation.

### 3. Offered to delete duplicate rows that may have been real orders

- **What happened:** The AI offered to delete duplicate rows. But the data had no order IDs, so we could not tell data errors apart from real repeat orders.
- **Lesson:** Without a unique ID, rows that look the same are not proof of an error. Flag them and explain why, but don't delete them until it's confirmed.
