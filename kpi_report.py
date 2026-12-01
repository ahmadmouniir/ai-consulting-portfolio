"""KPI report for the Sample Superstore dataset."""

from pathlib import Path

import pandas as pd

# Step 1: Locate the CSV in the data folder (relative to this script)
DATA_FILE = Path(__file__).parent / "data" / "SampleSuperstore.csv"

# Step 2: Load the data into a DataFrame
df = pd.read_csv(DATA_FILE)

# Step 3: Calculate the headline KPIs
total_sales = df["Sales"].sum()
total_profit = df["Profit"].sum()
profit_margin = total_profit / total_sales * 100

print("=" * 50)
print("KPI REPORT - Sample Superstore")
print("=" * 50)
print(f"Total Sales:     ${total_sales:,.2f}")
print(f"Total Profit:    ${total_profit:,.2f}")
print(f"Profit Margin:   {profit_margin:.2f}%")

# Step 4: Group by region to get sales, profit and margin per region
by_region = df.groupby("Region")[["Sales", "Profit"]].sum()
by_region["Margin %"] = by_region["Profit"] / by_region["Sales"] * 100
by_region = by_region.sort_values("Sales", ascending=False)

print("\nSales and Profit by Region")
print("-" * 50)
print(by_region.to_string(float_format=lambda x: f"{x:,.2f}"))

# Step 5: Total profit per sub-category, sorted highest to lowest
by_subcat = df.groupby("Sub-Category")["Profit"].sum().sort_values(ascending=False)

# Step 6: Print the 5 most and 5 least profitable sub-categories
print("\nTop 5 Sub-Categories by Profit")
print("-" * 50)
for name, profit in by_subcat.head(5).items():
    print(f"{name:<15} ${profit:>12,.2f}")

print("\nBottom 5 Sub-Categories by Profit")
print("-" * 50)
for name, profit in by_subcat.tail(5).sort_values().items():
    print(f"{name:<15} ${profit:>12,.2f}")

# Step 7: Group discounts into bands and show profit and margin for each band
bands = pd.cut(df["Discount"], bins=[-0.01, 0, 0.2, 0.4, 1.0],
               labels=["0%", "1-20%", "21-40%", "41-80%"])
by_discount = df.groupby(bands, observed=True).agg(
    Rows=("Profit", "size"), Sales=("Sales", "sum"), Profit=("Profit", "sum"))
by_discount["Margin %"] = by_discount["Profit"] / by_discount["Sales"] * 100
by_discount.index.name = "Discount"

print("\nProfit by Discount Band")
print("-" * 50)
print(by_discount.to_string(float_format=lambda x: f"{x:,.2f}"))

# Step 8: Data quality check - count exact duplicate rows (extra copies only).
# All rows stay in the figures above; this only shows what removing them would change.
dup_rows = df[df.duplicated()]
dup_sales = dup_rows["Sales"].sum()
dup_profit = dup_rows["Profit"].sum()

print("\nData Quality")
print("-" * 50)
print(f"Rows in dataset:          {len(df):,}")
print(f"Missing values:           {df.isna().sum().sum():,}")
print(f"Duplicate rows:           {len(dup_rows):,} (kept in all figures above)")
print(f"If duplicates removed:")
print(f"  Total sales would fall by  ${dup_sales:,.2f} ({dup_sales / total_sales:.3%})")
print(f"  Total profit would fall by ${dup_profit:,.2f} ({dup_profit / total_profit:.3%})")
