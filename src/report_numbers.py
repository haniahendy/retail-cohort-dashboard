"""Print every number quoted in the README, from data/sales.csv."""
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
s = json.load(open(os.path.join(DATA, "summary.json")))
df = pd.read_csv(os.path.join(DATA, "sales.csv"), dtype={"InvoiceNo": str, "StockCode": str},
                 parse_dates=["InvoiceDate"])

cust = df.groupby("CustomerID").agg(revenue=("revenue", "sum"), invoices=("InvoiceNo", "nunique"),
                                    last=("InvoiceDate", "max"), first=("InvoiceDate", "min"))
total = cust["revenue"].sum()
print("customers", len(cust), "revenue", round(total, 2))

one = cust[cust["invoices"] == 1]
print(f"one-time customers {len(one)} ({len(one)/len(cust):.1%}), revenue share {one['revenue'].sum()/total:.1%}")
print(f"repeat customers {len(cust)-len(one)} ({(len(cust)-len(one))/len(cust):.1%}), revenue share {1-one['revenue'].sum()/total:.1%}")

srt = cust["revenue"].sort_values(ascending=False)
for pct in (0.01, 0.05, 0.10, 0.20):
    k = max(1, int(round(len(srt) * pct)))
    print(f"top {pct:.0%} of customers ({k}) hold {srt.head(k).sum()/total:.1%} of revenue")

print("median revenue per customer", round(cust["revenue"].median(), 2))

# cohorts
df["month"] = df["InvoiceDate"].dt.to_period("M")
first = df.groupby("CustomerID")["month"].min().rename("cohort")
df = df.join(first, on="CustomerID")
df["idx"] = (df["month"].dt.year - df["cohort"].dt.year) * 12 + (df["month"].dt.month - df["cohort"].dt.month)
size = df.groupby("cohort")["CustomerID"].nunique()
ret = (df.groupby(["cohort", "idx"])["CustomerID"].nunique().unstack(fill_value=0))
rate = ret.div(size, axis=0)
print("\ncohorts:", len(size), "from", str(size.index.min()), "to", str(size.index.max()))
print("cohort sizes:", size.head(3).to_dict(), "...", size.tail(2).to_dict())
for k in (1, 3, 6, 11):
    if k in rate.columns:
        v = rate[k].dropna()
        print(f"month {k} retention: mean {v.mean():.1%} across {len(v)} cohorts")

# RFM
end = df["InvoiceDate"].max()
cust["recency"] = (end - cust["last"]).dt.days
cust["r"] = pd.qcut(cust["recency"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
cust["f"] = pd.qcut(cust["invoices"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
cust["m"] = pd.qcut(cust["revenue"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)


def segment(row):
    r, f = row["r"], row["f"]
    if r >= 4 and f >= 4:
        return "champions"
    if r >= 4 and f >= 3:
        return "loyal"
    if r >= 4:
        return "new"
    if r == 3 and f >= 3:
        return "needs attention"
    if f >= 4:
        return "at risk"
    return "hibernating"


cust["segment"] = cust.apply(segment, axis=1)
seg = cust.groupby("segment").agg(customers=("revenue", "size"), revenue=("revenue", "sum"))
seg["rev_share"] = seg["revenue"] / seg["revenue"].sum()
print("\nsegments:\n", seg.round(3).to_string())

# monthly revenue
m = df.groupby("month")["revenue"].sum()
print("\nmonths:", len(m), "best", m.idxmax(), round(m.max(), 2), "worst", m.idxmin(), round(m.min(), 2))
print("returns share of gross:", round(abs(s["returns_value"]) / (s["revenue_all_sales"] + abs(s["returns_value"])), 4))

# top countries
c = df.groupby("Country")["revenue"].sum().sort_values(ascending=False)
print("top countries:", [(k, round(v / total, 3)) for k, v in c.head(5).items()])
