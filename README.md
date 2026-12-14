# Where the revenue comes from: one year of a UK online gift retailer

541,909 invoice lines from a UK online giftware retailer between 1 December 2010 and 9 December 2011,
with 8,911,408 pounds of sales to identified customers. Two questions a commercial analyst would ask
of a file like this: how concentrated is the revenue in a few buyers, and what does a new customer do
after their first order?

**Live dashboard:** https://haniahendy.github.io/retail-cohort-dashboard/

## What the page does

One HTML file, no server and no CDN: plotly.js and the aggregates are inlined.

- A concentration curve: cumulative share of revenue against customers ranked biggest first, with
  markers at the top 1, 5, 10 and 20 percent.
- A cohort heatmap: each row is the customers whose first purchase was in that month, each cell is the
  share of them who bought again that many months later.
- Revenue or customer counts month by month.
- A recency and frequency segmentation, with bars for customers and a line for revenue share.
- Four KPI cards that follow the country filter.

Controls: country (all, plus the five largest markets) and the measure used in the monthly chart.

## Data

| | |
|---|---|
| Source | UCI Machine Learning Repository, Online Retail dataset |
| Page | https://archive.ics.uci.edu/dataset/352/online+retail |
| Licence | CC BY 4.0 |
| File | `Online Retail.xlsx`, 541,909 rows, 25,900 invoices |
| Period | 1 December 2010 to 9 December 2011 |
| Geography | 37 countries; the United Kingdom is 82.0% of revenue |
| Snapshot | the UCI bundle as published (file dated 2023-05-22), downloaded by `src/fetch_data.py` |

## Method

1. `src/fetch_data.py` downloads the UCI bundle. The workbook is read once with `python-calamine` and
   cached as `data/online_retail.csv`, which takes about nine seconds instead of minutes.
2. `src/clean.py` splits the file three ways and writes `data/sales.csv`, `data/returns.csv` and
   `data/summary.json`:
   - an invoice number starting with `C` is a cancellation: 9,288 rows, 896,812 pounds of returns,
     which is 7.8% of gross sales. Returns are excluded from the sales table and analysed separately;
   - sales need `Quantity > 0` and `UnitPrice > 0`, which drops freebies, write-offs and stock
     corrections;
   - customer work needs a `CustomerID`: 135,080 rows have none and are counted but left out of the
     customer tables, so the customer analysis covers 8.9M of the 10.7M pounds of sales.
3. `src/build_dashboard.py` computes the concentration curve, the cohort matrix, the monthly series and
   the segments once per country block, and inlines them into `dashboard/index.html`.
4. `src/report_numbers.py` prints every figure quoted below.

Cohorts are calendar months of first purchase, and retention in month k is the share of the cohort that
bought again k months later. Recency is measured from the last invoice in the file (9 December 2011),
and frequency is the number of distinct invoices; both are split into quintiles.

## What the numbers say

- 4,338 customers, 18,532 invoices, 8,911,408 pounds, median 674 pounds per customer.
- **Half the revenue comes from 5% of customers**: the top 1% (43 customers) hold 31.8%, the top 5%
  (217) hold 50.4%, the top 10% (434) hold 61.4% and the top 20% (868) hold 74.6%.
- Repeat customers are 65.6% of the base and 93.1% of revenue. The 1,493 customers who bought once are
  34.4% of the base and 6.9% of revenue.
- **Retention decays fast and then flattens**: across the 13 monthly cohorts, 19.0% of a cohort buys
  again in month 1, 17.9% in month 3, 13.1% in month 6 and 4.8% by month 11.
- Segments on the last day: champions 1,121 customers and 65.9% of revenue; hibernating 1,801 and 11.8%;
  needs attention 517 and 11.0%; at risk 285 and 5.1%; loyal 304 and 4.6%; new 310 and 1.6%.
- Monthly revenue peaks in November 2011 at 1,161,817 pounds and bottoms in February 2011 at 447,137.

## What this does not show

- One retailer, one year, one product mix: seasonal giftware, so November is Christmas and February is
  the trough. Nothing here transfers to another category without redoing it.
- No cost data, so revenue concentration is not profit concentration. The biggest customers may well be
  the least profitable once discounts, shipping and returns are counted.
- 25% of rows have no customer id. Those are real sales and they are excluded from every customer
  number here, which makes the customer analysis a view of the identified 83% of the file.
- Recency is measured to the end of the file, so a customer who left in March 2011 looks dormant by
  construction; the "at risk" and "hibernating" labels are relative, not predictions.
- Cohorts are monthly, so a customer who first bought on 30 December and again on 2 January counts as a
  month-1 return even though two days passed.

## Files

| Path | What it is |
|---|---|
| `src/fetch_data.py` | downloads the UCI workbook and caches it as CSV |
| `src/clean.py` | sales, returns and the summary counts |
| `src/build_dashboard.py` | computes the aggregates and builds `dashboard/index.html` |
| `src/report_numbers.py` | prints every number quoted in this README |
| `data/sales.csv` | 397,884 sales rows with a customer id |
| `tests/test_dashboard.py` | 13 checks on the split, the totals and the page |

## Reproduce

```
pip install -r requirements.txt
python src/fetch_data.py
python src/clean.py
python src/build_dashboard.py
python -m pytest -q tests
```

## Licence

The code in this repository is released under the MIT License; see `LICENSE`. The dataset is published by
UCI under CC BY 4.0 and keeps its own terms; the MIT licence covers the code only.
