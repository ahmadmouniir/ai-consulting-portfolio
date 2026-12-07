"""
Clean data/messy_sales.csv using the decisions in cleaning_decisions.md.

What this script does:
  - FIX:    removes exact duplicate rows (#1), standardises region (#5)
            and product names (#6), removes "$" from unit_price (#7)
  - REVIEW: keeps the row unchanged but adds a reason to a "review_flag"
            column (#2, #3, #4, #8, #9, #10, #11, #12)
  - Saves data/clean_sales.csv and cleaning_log.csv.
  - Never changes the original file.

Uses only Python's built-in csv module (no pandas needed).
"""
import csv
import re
from collections import Counter

INPUT_FILE = "data/messy_sales.csv"
OUTPUT_FILE = "data/clean_sales.csv"
LOG_FILE = "cleaning_log.csv"

# Step 1: Read every row as text (like opening a CSV with all columns as Text).
with open(INPUT_FILE, newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    columns = reader.fieldnames
    rows = list(reader)

# Remember each row's line number in the original file (header = line 1),
# so every log entry can be traced back to the source.
for n, row in enumerate(rows, start=2):
    row["source_line"] = n

log = []  # one entry per change, removal or flag


def add_log(row, action, column, old, new, reason):
    log.append({
        "source_line": row["source_line"],
        "order_id": row["order_id"],
        "action": action,
        "column": column,
        "old_value": old,
        "new_value": new,
        "reason": reason,
    })


# Step 2 (#1): Remove exact duplicate rows. Keep the first copy.
seen = set()
kept = []
for row in rows:
    key = tuple(row[c] for c in columns)  # all original columns together
    if key in seen:
        add_log(row, "removed", "(whole row)", "", "",
                "#1 Exact duplicate of an earlier row (all columns identical)")
    else:
        seen.add(key)
        kept.append(row)
removed_count = len(rows) - len(kept)

# Step 3 (#5): Standardise region names to North / South / East / West.
REGION_MAP = {"north": "North", "n": "North", "south": "South", "s": "South",
              "east": "East", "e": "East", "west": "West", "w": "West"}
for row in kept:
    old = row["region"]
    new = REGION_MAP.get(old.strip().lower(), old)  # unknown values left as-is
    if new != old:
        row["region"] = new
        add_log(row, "changed", "region", old, new, "#5 Standardised region name")

# Step 4 (#6): Standardise product names: remove extra spaces, Title Case.
for row in kept:
    old = row["product"]
    new = old.strip().title()
    if new != old:
        row["product"] = new
        add_log(row, "changed", "product", old, new,
                "#6 Standardised product name (spaces and capitals)")

# Step 5 (#7): Remove "$" from unit_price so it can be read as a number.
for row in kept:
    old = row["unit_price"]
    if old.startswith("$"):
        new = old.replace("$", "")
        row["unit_price"] = new
        add_log(row, "changed", "unit_price", old, new,
                "#7 Removed $ sign so price is a number")

# Step 6: Flag rows for review. Values are NOT changed.
def flag(row, column, reason):
    row["review_flag"] = reason if row["review_flag"] == "" else row["review_flag"] + "; " + reason
    add_log(row, "flagged", column, row[column], "", reason)


# (#2) Order IDs used by more than one row (after duplicates are removed,
# so these rows have different details, not copies).
id_counts = Counter(row["order_id"] for row in kept)

for row in kept:
    row["review_flag"] = ""

    # (#2) Reused order ID
    if id_counts[row["order_id"]] > 1:
        flag(row, "order_id", "#2 Order ID used for two different orders")

    # (#3 / #4) Date not in YYYY-MM-DD format
    d = row["order_date"]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        m = re.fullmatch(r"(\d{2})/(\d{2})/\d{4}", d)
        if m and int(m.group(1)) <= 12 and int(m.group(2)) <= 12:
            flag(row, "order_date", "#4 Date can be read as day/month or month/day")
        else:
            flag(row, "order_date", "#3 Date not in YYYY-MM-DD format")

    qty_text = row["quantity"].strip()

    # (#11) Missing quantity
    if qty_text == "":
        flag(row, "quantity", "#11 Missing quantity")
    else:
        qty = float(qty_text)
        # (#10) Negative quantity (return or error?)
        if qty < 0:
            flag(row, "quantity", "#10 Negative quantity")
        # (#9) Extreme quantity: normal orders are 1-12 units, so 100+ is extreme
        if qty >= 100:
            flag(row, "quantity", "#9 Extreme quantity (100 or more units)")
        # (#8) Sales does not equal quantity x unit price
        if abs(qty * float(row["unit_price"]) - float(row["sales"])) > 0.01:
            flag(row, "sales", "#8 Sales does not equal quantity x unit price")

    # (#12) Missing salesperson
    if row["salesperson"].strip() == "":
        flag(row, "salesperson", "#12 Missing salesperson")

# Step 7: Save the outputs (the original file is never written to).
with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns + ["review_flag"], extrasaction="ignore")
    writer.writeheader()
    writer.writerows(kept)

with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["source_line", "order_id", "action",
                                           "column", "old_value", "new_value", "reason"])
    writer.writeheader()
    writer.writerows(log)

# Step 8: Print a short summary.
print(f"Rows in original file:      {len(rows)}")
print(f"Duplicate rows removed:     {removed_count}")
print(f"Rows in clean file:         {len(kept)}")
print(f"Rows flagged for review:    {sum(1 for r in kept if r['review_flag'])}")
print(f"Log entries written:        {len(log)}")
print("\nLog entries by action and reason:")
for (action, reason), n in sorted(Counter((e["action"], e["reason"]) for e in log).items()):
    print(f"  {action:8} {n:3}  {reason}")
