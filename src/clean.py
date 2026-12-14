"""Split the raw export into sales, returns and a summary.

Rules, all from the data itself:
  * an invoice number starting with C is a cancellation, so those rows are returns;
  * sales rows need Quantity > 0 and UnitPrice > 0 (zero prices are freebies and
    adjustments, negative quantities outside cancellations are stock corrections);
  * customer-level work needs a CustomerID, so rows without one are counted but
    kept out of the customer tables.
"""
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def main():
    df = pd.read_csv(os.path.join(DATA, "online_retail.csv"),
                     dtype={"InvoiceNo": str, "StockCode": str}, parse_dates=["InvoiceDate"])
    df["revenue"] = df["Quantity"] * df["UnitPrice"]
    df["is_cancellation"] = df["InvoiceNo"].str.startswith("C")
    df["has_customer"] = df["CustomerID"].notna()

    returns = df[df["is_cancellation"]].copy()
    sales = df[(~df["is_cancellation"]) & (df["Quantity"] > 0) & (df["UnitPrice"] > 0)].copy()
    sales["month"] = sales["InvoiceDate"].dt.to_period("M").astype(str)
    sales["weekday"] = sales["InvoiceDate"].dt.day_name().str[:3]
    sales["hour"] = sales["InvoiceDate"].dt.hour

    keep = ["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice",
            "revenue", "CustomerID", "Country", "month", "weekday", "hour"]
    sales_c = sales[sales["has_customer"]][keep].copy()
    sales_c["CustomerID"] = sales_c["CustomerID"].astype(int)
    sales_c.to_csv(os.path.join(DATA, "sales.csv"), index=False)
    returns[["InvoiceNo", "StockCode", "Quantity", "InvoiceDate", "UnitPrice", "revenue",
             "CustomerID", "Country"]].to_csv(os.path.join(DATA, "returns.csv"), index=False)

    summary = {
        "raw_rows": int(len(df)),
        "raw_invoices": int(df["InvoiceNo"].nunique()),
        "first_invoice": str(df["InvoiceDate"].min()),
        "last_invoice": str(df["InvoiceDate"].max()),
        "cancellation_rows": int(len(returns)),
        "sales_rows": int(len(sales)),
        "sales_rows_with_customer": int(len(sales_c)),
        "rows_without_customer": int((~df["has_customer"]).sum()),
        "customers": int(sales_c["CustomerID"].nunique()),
        "invoices": int(sales_c["InvoiceNo"].nunique()),
        "revenue": round(float(sales_c["revenue"].sum()), 2),
        "revenue_all_sales": round(float(sales["revenue"].sum()), 2),
        "returns_value": round(float(returns["revenue"].sum()), 2),
        "countries": int(sales_c["Country"].nunique()),
        "uk_share": round(float(sales_c.loc[sales_c["Country"] == "United Kingdom", "revenue"].sum()
                                / sales_c["revenue"].sum()), 4),
    }
    with open(os.path.join(DATA, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
