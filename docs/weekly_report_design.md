# Weekly sales report: design

## Period
The latest complete week (Monday to Sunday).

## Measures
Sales, profit, margin %, number of orders, average order value.
Orders are counted as unique Order IDs, not rows.

## Comparisons
- Previous week
- Same week last year
- Average of the previous 4 weeks

## Breakdowns
- Full tables: region, category, segment
- Sub-category: top 3 and bottom 3 movers versus the 4-week average
- State: top 5 states by sales, plus every state with a loss that week
- City: not in the weekly report (too few orders per week); for a
  monthly or quarterly view later

## Also included
Profit and margin by discount band, since discounts explain margin.

## Why these choices
The business grows each year and peaks every autumn, so a single
comparison can mislead. Weekly data is too thin at state and city level,
so detailed levels show only the biggest movers.