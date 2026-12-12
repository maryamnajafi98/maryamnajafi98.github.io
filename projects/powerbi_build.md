# Retail BI and CRM | build notes
Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii (real UK retailer, 2009–2011). Download the full workbook, run retail_analysis.py, then import aggregate outputs into Power BI Desktop. No PBIX has been produced or validated.

## Report layout
1. Executive sales: gross/net revenue, return rate, monthly trend, country contribution, product ranking.
2. Customer value: segment size, gross sales, median recency, cohort retention heatmap. Use separate tables; do not join unrelated aggregated tables or imply slicers filter every visual.

## DAX (on monthly_sales table)
```
Gross Sales = SUM(monthly_sales[gross_sales])
Returns = SUM(monthly_sales[returns])
Net Sales = [Gross Sales] - [Returns]
Return Rate = DIVIDE([Returns], [Gross Sales])
```
Import month as a date (append -01 in Power Query) and sort chronologically. Confirm totals against quality checks and compare country and product sums. Exclude incomplete months for month-over-month comparisons; use descriptive, not causal, conclusions. Revenue is not profit; the source has no cost or marketing spend. Missing customer IDs are excluded only for customer analysis. Do not delete duplicate line items blindly: identical lines can be legitimate. Validate cancelled/negative quantities and non-product adjustments before publishing.
