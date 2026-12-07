#: 1
Problem: Exact duplicate rows
Rows affected: 6 extra rows (5 orders)
Example: ORD-1067 appears 3 times. ORD-1111, 1041, 1006 and 1129 appear twice each
Why it matters for a sales report: Sales are counted twice, which overstates them by
  $1,550.
Fix
────────────────────────────────────────
#: 2
Problem: One order ID used for two different orders
Rows affected: 4 rows (2 IDs)
Example: ORD-1091 is a Wall Clock sold by Chloe in North, and also a Desk Lamp sold by Ben
  in West
Why it matters for a sales report: Order counts and lookups by ID go wrong. A duplicate
  check by ID alone would remove a real sale.
mark it for review
Ask the client
────────────────────────────────────────
#: 3
Problem: Mixed date formats
Rows affected: 58 rows (only 88 use YYYY-MM-DD)
Example: 2026-01-07, 20/01/2026, 05/26/2026, April 11 2026
Why it matters for a sales report: Monthly trends and date filters break, or put sales in
  the wrong month.
mark it for review
Ask the client
────────────────────────────────────────
#: 4
Problem: Dates that can be read two ways (part of #3)
Rows affected: 20 rows
Example: 03/02/2026 could be 3 Feb or 2 Mar
Why it matters for a sales report: These can't be fixed safely without asking the source. A
  wrong guess moves sales into another month.
mark it for review
Ask the client
────────────────────────────────────────
#: 5
Problem: Inconsistent region names
Rows affected: 95 rows
Example: south , NORTH , EAST, S, N
Why it matters for a sales report: There are 13 spellings for 4 regions, so regional totals
  in a pivot are wrong.
Fix
────────────────────────────────────────
#: 6
Problem: Inconsistent product names
Rows affected: 28 rows
Example: DESK LAMP, desk lamp
Why it matters for a sales report: Each product's total is split across several rows, so
  product rankings are wrong.
Fix
────────────────────────────────────────
#: 7
Problem: Unit price stored as text with $
Rows affected: 16 rows
Example: $149.00
Why it matters for a sales report: The price is read as text, not a number, so sums and
  averages skip it or give an error.
Fix
────────────────────────────────────────
#: 8
Problem: Sales doesn't equal quantity × price (looks like ×10)
Rows affected: 3 rows
Example: ORD-1104: 7 × $24 = $168, but sales shows $1,680
Why it matters for a sales report: Sales are overstated by $5,400.
mark it for review
Ask the client
────────────────────────────────────────
#: 9
Problem: Extreme quantity
Rows affected: 1 row
Example: ORD-1046: 5,000 Bookshelves = $445,000
Why it matters for a sales report: This one row is probably larger than all the other sales
  combined, so it distorts every total. It looks like a typo, but that needs confirming.
mark it for review
Ask the client
────────────────────────────────────────
#: 10
Problem: Negative quantities
Rows affected: 2 rows
Example: ORD-1021: −3 Throw Pillows, −$54
Why it matters for a sales report: These could be returns or errors. Either way they reduce
  sales, and they should be reported separately.
mark it for review
Ask the client
────────────────────────────────────────
#: 11
Problem: Missing quantity
Rows affected: 1 row
Example: ORD-1052: quantity blank, price $34, sales $238
Why it matters for a sales report: Units sold are understated. $238 ÷ $34 suggests 7, but
  that is a guess.
mark it for review
Ask the client
────────────────────────────────────────
#: 12
Problem: Missing salesperson
Rows affected: 2 rows
Example: ORD-1072, ORD-1040
Why it matters for a sales report: $489 of sales has no owner, so totals and commission by
  salesperson are wrong.
mark it for review
Ask the client
