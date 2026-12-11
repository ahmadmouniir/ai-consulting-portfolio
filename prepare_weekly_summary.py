"""
Weekly summary for the latest complete week (Monday to Sunday).

Reads:  data/superstore_orders.csv   (never changed)
Writes: data/weekly_summary.json     (new file, overwritten on each run)
"""

import json
import pandas as pd

INPUT_FILE = "data/superstore_orders.csv"
OUTPUT_FILE = "data/weekly_summary.json"


# Step 1: Load the data. The file has some non-English characters, so it needs latin-1.
df = pd.read_csv(INPUT_FILE, encoding="latin-1")
df["Order Date"] = pd.to_datetime(df["Order Date"], format="%m/%d/%Y")

# Step 2: Give every row the Monday of its week (like =date-WEEKDAY(date,3) in Excel).
df["Week Start"] = df["Order Date"] - pd.to_timedelta(df["Order Date"].dt.day_of_week, unit="D")

# Step 3: Build one row per week, like a PivotTable.
#   sales and profit: summed over all rows
#   orders: unique Order IDs (one order can have several product rows)
weekly = df.groupby("Week Start").agg(
    sales=("Sales", "sum"),
    profit=("Profit", "sum"),
    orders=("Order ID", "nunique"),
)

# Make sure weeks with no orders still appear, with zeros (so "52 weeks earlier" is reliable).
all_weeks = pd.date_range(weekly.index.min(), weekly.index.max(), freq="W-MON")
weekly = weekly.reindex(all_weeks, fill_value=0)

# Step 4: Find the latest complete week.
# A week counts as complete only if the data reaches its Sunday (Monday + 6 days).
last_date = df["Order Date"].max()
complete_weeks = [w for w in weekly.index if w + pd.Timedelta(days=6) <= last_date]
chosen = complete_weeks[-1]
chosen_sunday = chosen + pd.Timedelta(days=6)


def ratio(top, bottom):
    """Divide safely: return None instead of an error when dividing by zero."""
    return None if bottom == 0 else top / bottom


def measures(sales, profit, orders):
    """Turn totals into the five measures we report."""
    margin = ratio(profit, sales)
    aov = ratio(sales, orders)
    return {
        "sales": round(float(sales), 2),
        "profit": round(float(profit), 2),
        "margin_pct": None if margin is None else round(margin * 100, 2),
        "orders": round(float(orders), 2),
        "avg_order_value": None if aov is None else round(aov, 2),
    }


def week_measures(week_start):
    """Measures for one week, or None if that week is not in the data."""
    if week_start not in weekly.index:
        return None
    row = weekly.loc[week_start]
    return measures(row["sales"], row["profit"], row["orders"])


# Step 5: Work out the three comparison periods.
prev_week = chosen - pd.Timedelta(weeks=1)
same_week_last_year = chosen - pd.Timedelta(weeks=52)
prev_4_starts = [chosen - pd.Timedelta(weeks=n) for n in range(1, 5)]

current = week_measures(chosen)
previous = week_measures(prev_week)
last_year = week_measures(same_week_last_year)

# Previous 4 weeks average:
#   sales, profit, orders: simple average of the 4 weeks
#   margin % and avg order value: worked out from the 4-week totals
#   (total profit / total sales), so a small week doesn't count as much as a big one
four = weekly.loc[[w for w in prev_4_starts if w in weekly.index]]
if len(four) == 4:
    avg4 = measures(four["sales"].mean(), four["profit"].mean(), four["orders"].mean())
else:
    avg4 = None  # not enough history


def pct_change(now, before):
    """% change from 'before' to 'now', like =(now-before)/before in Excel."""
    if now is None or before is None or before == 0:
        return None
    return round((now - before) / abs(before) * 100, 1)


def compare(base):
    """Show the comparison values, the % change for each measure, and for margin the point change too."""
    if base is None:
        return None
    result = {"values": base, "change_pct": {}}
    for key in current:
        result["change_pct"][key] = pct_change(current[key], base[key])
    if current["margin_pct"] is not None and base["margin_pct"] is not None:
        result["margin_change_points"] = round(current["margin_pct"] - base["margin_pct"], 2)
    return result


# Step 6: Breakdowns for the chosen week (see docs/weekly_report_design.md).
# Pick out the rows for each period we need.
rows_now = df[df["Week Start"] == chosen]
rows_last_year = df[df["Week Start"] == same_week_last_year]
rows_prev_4 = df[df["Week Start"].isin(prev_4_starts)]


def group_totals(rows, column):
    """Sales, profit and unique orders per group, like a PivotTable on one field."""
    return rows.groupby(column).agg(
        sales=("Sales", "sum"),
        profit=("Profit", "sum"),
        orders=("Order ID", "nunique"),
    )


def full_table(column):
    """Every group: this week's measures plus % and dollar change vs the same week last year."""
    now = group_totals(rows_now, column)
    ly = group_totals(rows_last_year, column)
    # Outer join so a group with sales in only one of the two weeks still shows, with 0 for the other.
    both = now.merge(ly, how="outer", left_index=True, right_index=True, suffixes=("", "_ly")).fillna(0)
    table = []
    for name, r in both.sort_values("sales", ascending=False).iterrows():
        this = measures(r["sales"], r["profit"], r["orders"])
        before = measures(r["sales_ly"], r["profit_ly"], r["orders_ly"])
        table.append({
            column: name,
            **this,
            "last_year": before,
            "change_pct_vs_last_year": {k: pct_change(this[k], before[k]) for k in this},
            # Dollar change, like =this_week - last_year in Excel. Worked out from unrounded totals.
            "change_dollars_vs_last_year": {
                "sales": round(float(r["sales"] - r["sales_ly"]), 2),
                "profit": round(float(r["profit"] - r["profit_ly"]), 2),
            },
        })
    return table


# 6a: Full tables for region, category and segment.
region_table = full_table("Region")
category_table = full_table("Category")
segment_table = full_table("Segment")

# 6b: Sub-category movers. Compare this week's sales with the weekly average of the previous 4 weeks.
# Ranked by the change in dollars, because % changes on tiny sub-categories jump around a lot.
sub_now = rows_now.groupby("Sub-Category")["Sales"].sum()
sub_avg4 = rows_prev_4.groupby("Sub-Category")["Sales"].sum() / 4
subs = pd.concat([sub_now.rename("sales"), sub_avg4.rename("avg_4wk")], axis=1).fillna(0)
subs["change"] = subs["sales"] - subs["avg_4wk"]
subs = subs.sort_values("change", ascending=False)


def mover_list(frame):
    return [
        {
            "sub_category": name,
            "sales": round(r["sales"], 2),
            "avg_4wk_sales": round(r["avg_4wk"], 2),
            "change": round(r["change"], 2),
            "change_pct": pct_change(r["sales"], r["avg_4wk"]),
        }
        for name, r in frame.iterrows()
    ]


top_movers = mover_list(subs.head(3))
bottom_movers = mover_list(subs.tail(3).iloc[::-1])  # biggest fall first

# 6c: States. Top 5 by sales, plus every state with a loss (profit below zero) this week.
states = group_totals(rows_now, "State").sort_values("sales", ascending=False)


def state_list(frame):
    return [{"state": name, **measures(r["sales"], r["profit"], r["orders"])} for name, r in frame.iterrows()]


top_states = state_list(states.head(5))
loss_states = state_list(states[states["profit"] < 0].sort_values("profit"))  # biggest loss first

# 6d: Discount bands. Each row (product line) goes in a band by its discount.
def discount_band(d):
    if d == 0:
        return "0%"
    if d <= 0.20:
        return "1-20%"
    if d <= 0.40:
        return "21-40%"
    if d <= 0.80:
        return "41-80%"
    return "over 80% (check)"  # should not happen; shown rather than dropped


band_order = ["0%", "1-20%", "21-40%", "41-80%", "over 80% (check)"]
rows_now = rows_now.assign(band=rows_now["Discount"].apply(discount_band))
bands = group_totals(rows_now, "band")
bands["lines"] = rows_now.groupby("band").size()
discount_table = []
for b in band_order:
    if b in bands.index:
        m = measures(bands.loc[b, "sales"], bands.loc[b, "profit"], bands.loc[b, "orders"])
        m.pop("avg_order_value")  # not meaningful here: one order can be split across bands
        discount_table.append({"discount_band": b, "lines": int(bands.loc[b, "lines"]), **m})

breakdowns = {
    "region": region_table,
    "category": category_table,
    "segment": segment_table,
    "sub_category_movers_vs_4wk_avg": {"top_3": top_movers, "bottom_3": bottom_movers},
    "states": {"top_5_by_sales": top_states, "states_with_loss": loss_states},
    "discount_bands": discount_table,
    "notes": [
        "An order can contain several categories, sub-categories or discount bands, so order counts "
        "in those tables can add up to more than the week's total orders. Region, segment and state "
        "orders do add up, because each order has one customer and one ship-to address.",
        "Sub-category movers are ranked by the dollar change in sales vs the weekly average of the "
        "previous 4 weeks.",
        "States with loss = every state with negative profit this week, biggest loss first, "
        "whether or not it is also in the top 5.",
        "change_dollars_vs_last_year in the region, category and segment tables = this week minus the "
        "same week last year, for sales and profit.",
    ],
}


# Step 7: Put everything together and save as JSON.
summary = {
    "chosen_week": {
        "start_monday": chosen.date().isoformat(),
        "end_sunday": chosen_sunday.date().isoformat(),
        "reason": (
            f"Latest order date in the data is {last_date.date()} ({last_date.day_name()}). "
            f"The latest week whose Sunday is on or before that date starts {chosen.date()}."
        ),
    },
    "current_week": current,
    "vs_previous_week": {"week_start": prev_week.date().isoformat(), **(compare(previous) or {})},
    "vs_same_week_last_year": {
        "week_start": same_week_last_year.date().isoformat(),
        **(compare(last_year) or {"note": "week not in data"}),
    },
    "vs_previous_4_week_average": {
        "week_starts": [w.date().isoformat() for w in prev_4_starts],
        **(compare(avg4) or {"note": "fewer than 4 previous weeks in data"}),
    },
    "breakdowns": breakdowns,
    "notes": [
        "Orders = unique Order IDs, not rows.",
        "Margin % = profit / sales. Average order value = sales / orders.",
        "4-week average margin and order value come from 4-week totals, not an average of weekly ratios.",
        "change_pct for margin is the % change of the margin itself; margin_change_points is the simple difference.",
    ],
}

with open(OUTPUT_FILE, "w") as f:
    json.dump(summary, f, indent=2)

# Step 8: Tell the user what happened.
print(f"Data runs from {df['Order Date'].min().date()} to {last_date.date()} ({last_date.day_name()}).")
print(f"Chosen week: Monday {chosen.date()} to Sunday {chosen_sunday.date()}.")
latest_week = weekly.index.max()
if latest_week != chosen:
    print(
        f"Why: the week starting {latest_week.date()} would end on "
        f"{(latest_week + pd.Timedelta(days=6)).date()}, which is after the last date, so it is incomplete."
    )
print(f"Saved results to {OUTPUT_FILE}")
print(json.dumps(summary["current_week"], indent=2))
