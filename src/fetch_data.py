"""Download the UCI Online Retail workbook and cache it as CSV.

The workbook is read with python-calamine, which handles the 541,909 rows in
seconds where the default openpyxl reader takes minutes.
"""
import os
import urllib.request
import zipfile

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def main():
    os.makedirs(DATA, exist_ok=True)
    zip_path = os.path.join(DATA, "online_retail.zip")
    if not os.path.exists(zip_path):
        req = urllib.request.Request(URL, headers={"User-Agent": "retail-cohorts/1.0"})
        with urllib.request.urlopen(req, timeout=180) as r, open(zip_path, "wb") as fh:
            fh.write(r.read())
        print(f"downloaded {zip_path} ({os.path.getsize(zip_path)} bytes)")
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(DATA)
    xlsx = os.path.join(DATA, "Online Retail.xlsx")
    csv_path = os.path.join(DATA, "online_retail.csv")
    if not os.path.exists(csv_path):
        df = pd.read_excel(xlsx, engine="calamine")
        df.to_csv(csv_path, index=False)
        print(f"cached {csv_path} rows={len(df)}")
    else:
        print(f"have {csv_path}")


if __name__ == "__main__":
    main()
