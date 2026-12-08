"""Build a KPI summary of the Sample Superstore data and save it as JSON.

Reads:  data/SampleSuperstore.csv  (never changed)
Writes: data/kpi_summary.json
"""

import json
from pathlib import Path

import pandas as pd

# Step 1: File locations (relative to this script)
DATA_DIR = Path(__file__).parent / "data"
INPUT_FILE = DATA_DIR / "SampleSuperstore.csv"
OUTPUT_FILE = DATA_DIR / "kpi_summary.json"


# Small helpers so every number is rounded the same way
def money(x):
    """Round a money value to 2 decimals (like ROUND(x, 2) in Excel)."""
    return round(float(x), 2)


def pct(part, whole):
    """Percentage rounded to 1 decimal, e.g. profit / sales * 100."""
    return round(float(part) / float(whole) * 100, 1) if whole else None


# Step 2: Load the data
df = pd.read_csv(INPUT_FILE)

# Step 3: Headline totals (all rows, duplicates included - see Step 7)
total_sales = df["Sales"].sum()
total_profit = df["Profit"].sum()

# Step 4: Sales, profit and margin by region (like a pivot table on Region)
by_region = df.groupby("Region")[["Sales", "Profit"]].sum().sort_values("Sales", ascending=False)
region_list = [
    {"region": region, "sales": money(row["Sales"]), "profit": money(row["Profit"]),
     "margin_pct": pct(row["Profit"], row["Sales"])}
    for region, row in by_region.iterrows()
]

# Step 5: Profit per sub-category, then take the 5 best and 5 worst
by_subcat = df.groupby("Sub-Category")["Profit"].sum().sort_values(ascending=False)
top_5 = [{"sub_category": k, "profit": money(v)} for k, v in by_subcat.head(5).items()]
bottom_5 = [{"sub_category": k, "profit": money(v)}
            for k, v in by_subcat.tail(5).sort_values().items()]  # worst first

# Step 6: Discount bands. Discount is stored as a fraction (0.2 = 20%).
# Bins: exactly 0 | above 0 up to 0.2 | above 0.2 up to 0.4 | above 0.4 up to 0.8
band_labels = ["0%", "1-20%", "21-40%", "41-80%"]
bands = pd.cut(df["Discount"], bins=[-0.01, 0, 0.2, 0.4, 0.8], labels=band_labels)
by_band = df.groupby(bands, observed=False).agg(
    rows=("Profit", "size"), sales=("Sales", "sum"), profit=("Profit", "sum"))
band_list = [
    {"band": band, "rows": int(row["rows"]), "sales": money(row["sales"]),
     "profit": money(row["profit"]), "margin_pct": pct(row["profit"], row["sales"])}
    for band, row in by_band.iterrows()
]
# Flag (don't hide) any discount that falls outside the four bands
rows_outside_bands = int(bands.isna().sum())

# Step 7: Exact duplicate rows (extra copies only; the first copy is not counted).
# They stay in every figure above - this only shows what removing them would change.
dups = df[df.duplicated()]
dup_sales = dups["Sales"].sum()
dup_profit = dups["Profit"].sum()

# Step 8: The 5 states with the lowest total profit (like a pivot on State,
# sorted by Sum of Profit ascending). Average discount is the simple row average
# (like AVERAGEIFS(Discount, State, "X")), shown as a percentage.
by_state = df.groupby("State").agg(
    sales=("Sales", "sum"), profit=("Profit", "sum"), avg_discount=("Discount", "mean"))
worst_states = by_state.sort_values("profit").head(5)  # worst first
bottom_5_states = [
    {"state": state, "sales": money(row["sales"]), "profit": money(row["profit"]),
     "margin_pct": pct(row["profit"], row["sales"]),
     "avg_discount_pct": round(float(row["avg_discount"]) * 100, 1)}
    for state, row in worst_states.iterrows()
]

# Step 8b: How many states lost money in total (Sum of Profit below 0).
# Excel check: pivot on State, then COUNTIF(profit column, "<0").
states_with_loss = int((by_state["profit"] < 0).sum())
state_count = len(by_state)

# Step 9: Put everything into one dictionary and save as JSON
summary = {
    "source_file": INPUT_FILE.name,
    "row_count": len(df),
    "notes": "Money in USD rounded to 2 decimals; percentages rounded to 1 decimal. "
             "All figures include duplicate rows.",
    "totals": {
        "sales": money(total_sales),
        "profit": money(total_profit),
        "margin_pct": pct(total_profit, total_sales),
    },
    "by_region": region_list,
    "sub_category_profit": {"top_5": top_5, "bottom_5": bottom_5},
    "by_discount_band": band_list,
    "discount_rows_outside_bands": rows_outside_bands,
    "states_profit_summary": {
        "state_count": state_count,
        "states_with_negative_profit": states_with_loss,
    },
    "lowest_profit_5_states": {
        "note": "The 5 states with the lowest total profit, worst first. "
                "This is not the full list of loss-making states; "
                "see states_profit_summary for that count.",
        "states": bottom_5_states,
    },
    "duplicates": {
        "duplicate_row_count": len(dups),
        "sales_in_duplicates": money(dup_sales),
        "profit_in_duplicates": money(dup_profit),
        "sales_pct_of_total": pct(dup_sales, total_sales),
        "profit_pct_of_total": pct(dup_profit, total_profit),
        "sales_if_removed": money(total_sales - dup_sales),
        "profit_if_removed": money(total_profit - dup_profit),
    },
}

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print(f"Saved {OUTPUT_FILE}")
