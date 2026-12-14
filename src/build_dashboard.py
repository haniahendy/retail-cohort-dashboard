"""Build the self-contained dashboard: aggregates are computed here and inlined."""
import json
import os

import pandas as pd
from plotly.offline import get_plotlyjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "dashboard")
TOP_COUNTRIES = 5


def segment_frame(df):
    cust = df.groupby("CustomerID").agg(revenue=("revenue", "sum"), invoices=("InvoiceNo", "nunique"),
                                        last=("InvoiceDate", "max"))
    end = df["InvoiceDate"].max()
    cust["recency"] = (end - cust["last"]).dt.days
    cust["r"] = pd.qcut(cust["recency"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    cust["f"] = pd.qcut(cust["invoices"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)

    def seg(row):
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

    cust["segment"] = cust.apply(seg, axis=1)
    return cust


def block(df):
    cust = segment_frame(df)
    total = cust["revenue"].sum()
    srt = cust["revenue"].sort_values(ascending=False).to_numpy()
    cum = srt.cumsum() / total
    xs = [(i + 1) / len(srt) for i in range(len(srt))]
    step = max(1, len(xs) // 220)
    lorenz = [[round(xs[i], 4), round(float(cum[i]), 4)] for i in range(0, len(xs), step)]
    lorenz.append([1.0, 1.0])
    marks = {}
    for pct in (0.01, 0.05, 0.10, 0.20):
        k = max(1, int(round(len(srt) * pct)))
        marks[str(pct)] = round(float(cum[k - 1]), 4)

    d = df.copy()
    d["month"] = d["InvoiceDate"].dt.to_period("M")
    first = d.groupby("CustomerID")["month"].min().rename("cohort")
    d = d.join(first, on="CustomerID")
    d["idx"] = (d["month"].dt.year - d["cohort"].dt.year) * 12 + (d["month"].dt.month - d["cohort"].dt.month)
    size = d.groupby("cohort")["CustomerID"].nunique()
    ret = d.groupby(["cohort", "idx"])["CustomerID"].nunique().unstack(fill_value=0)
    rate = ret.div(size, axis=0)
    cohorts = [str(c) for c in size.index]
    months = sorted(rate.columns)
    matrix = [[None if m == 0 else
               (round(float(rate.loc[c, m]) * 100, 1) if m in rate.columns and not pd.isna(rate.loc[c, m]) else None)
               for m in range(0, max(months) + 1)] for c in size.index]
    sizes = [int(size.loc[c]) for c in size.index]

    monthly = d.groupby("month").agg(revenue=("revenue", "sum"), customers=("CustomerID", "nunique"))
    seg = cust.groupby("segment").agg(customers=("revenue", "size"), revenue=("revenue", "sum"))
    seg["share"] = seg["revenue"] / seg["revenue"].sum()

    return {
        "customers": int(len(cust)),
        "invoices": int(df["InvoiceNo"].nunique()),
        "revenue": round(float(total), 2),
        "one_time_share": round(float((cust["invoices"] == 1).mean()), 4),
        "repeat_revenue_share": round(float(1 - cust.loc[cust["invoices"] == 1, "revenue"].sum() / total), 4),
        "median_customer": round(float(cust["revenue"].median()), 2),
        "lorenz": lorenz,
        "marks": marks,
        "cohorts": cohorts,
        "cohort_sizes": sizes,
        "cohort_matrix": matrix,
        "months": [str(m) for m in monthly.index],
        "monthly_revenue": [round(float(v), 2) for v in monthly["revenue"]],
        "monthly_customers": [int(v) for v in monthly["customers"]],
        "segments": {k: {"customers": int(v["customers"]), "revenue": round(float(v["revenue"]), 2),
                         "share": round(float(v["share"]), 4)} for k, v in seg.iterrows()},
    }


def main():
    df = pd.read_csv(os.path.join(DATA, "sales.csv"), dtype={"InvoiceNo": str, "StockCode": str},
                     parse_dates=["InvoiceDate"])
    summary = json.load(open(os.path.join(DATA, "summary.json")))
    countries = (df.groupby("Country")["revenue"].sum().sort_values(ascending=False))
    top = [c for c in countries.index[:TOP_COUNTRIES]]
    data = {"all": block(df)}
    for c in top:
        data[c] = block(df[df["Country"] == c])
    payload = {"data": data, "countries": ["all"] + top,
               "summary": summary, "country_share": {c: round(float(countries[c] / countries.sum()), 4) for c in top}}

    html = (TEMPLATE.replace("__PLOTLY__", get_plotlyjs())
                    .replace("__DATA__", json.dumps(payload, separators=(",", ":")))
                    .replace("__REVENUE__", f"{summary['revenue']:,.0f}")
                    .replace("__ROWS__", f"{summary['raw_rows']:,}")
                    .replace("__FIRST__", summary["first_invoice"][:10])
                    .replace("__LAST__", summary["last_invoice"][:10])
                    .replace("__RETURNS__", f"{abs(summary['returns_value']):,.0f}"))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "index.html")
    open(path, "w").write(html)
    print(f"wrote {path} ({os.path.getsize(path)/1e6:.1f} MB)")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Where the revenue comes from: a year of a UK online retailer</title>
<style>
  :root { --ink:#1f2933; --muted:#5f6b7a; --line:#dfe3e8; --accent:#1f6f8b; --bg:#fbfbfa; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink);
         font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
  .wrap { max-width:1180px; margin:0 auto; padding:28px 20px 60px; }
  header h1 { font-size:26px; line-height:1.25; margin:0 0 6px; letter-spacing:-0.01em; }
  header p { color:var(--muted); margin:0 0 4px; font-size:14px; max-width:840px; }
  .src { color:var(--muted); font-size:12.5px; }
  .kpis { display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin:22px 0 8px; }
  .card { background:#fff; border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
  .card .v { font-size:22px; font-weight:600; letter-spacing:-0.02em; }
  .card .l { font-size:12px; color:var(--muted); margin-top:3px; line-height:1.35; }
  .controls { display:flex; flex-wrap:wrap; gap:14px; align-items:flex-end; background:#fff;
              border:1px solid var(--line); border-radius:8px; padding:12px 14px; margin:16px 0; }
  .ctl { display:flex; flex-direction:column; gap:4px; }
  .ctl label { font-size:11.5px; text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); }
  select { font:inherit; font-size:13.5px; padding:6px 8px; border:1px solid var(--line);
           border-radius:6px; background:#fff; color:var(--ink); min-width:190px; }
  .panel { background:#fff; border:1px solid var(--line); border-radius:8px; padding:8px 10px 2px; margin-bottom:14px; }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
  .panel h2 { font-size:13.5px; margin:8px 4px 2px; font-weight:600; }
  .panel .note { font-size:12px; color:var(--muted); margin:0 4px 6px; }
  .plot { width:100%; }
  footer { margin-top:18px; font-size:12.5px; color:var(--muted); line-height:1.55; }
  @media (max-width:860px) { .kpis { grid-template-columns:1fr 1fr; } .grid2 { grid-template-columns:1fr; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>Where the revenue comes from: one year of a UK online gift retailer</h1>
    <p>__ROWS__ invoice lines from __FIRST__ to __LAST__, __REVENUE__ pounds of sales to identified customers.
       The question: how concentrated is that revenue in a few buyers, and what happens to a new customer
       after their first order?</p>
    <div class="src">Source: UCI Machine Learning Repository, Online Retail dataset (CC BY 4.0), a UK online
       retailer's transactions. Cancellations (__RETURNS__ pounds) are excluded from sales and analysed separately
       in the repository README.</div>
  </header>

  <div class="kpis">
    <div class="card"><div class="v" id="k-rev">-</div><div class="l">Revenue in this view</div></div>
    <div class="card"><div class="v" id="k-cust">-</div><div class="l">Customers</div></div>
    <div class="card"><div class="v" id="k-repeat">-</div><div class="l">Share of revenue from repeat customers</div></div>
    <div class="card"><div class="v" id="k-top">-</div><div class="l">Share of revenue from the top 5% of customers</div></div>
  </div>

  <div class="controls">
    <div class="ctl"><label for="country">Country</label><select id="country"></select></div>
    <div class="ctl"><label for="view">Chart measure</label><select id="view"></select></div>
  </div>

  <div class="panel">
    <h2>How concentrated the revenue is</h2>
    <div class="note">Cumulative share of revenue against customers ranked from biggest to smallest spenders.</div>
    <div id="lorenz" class="plot" style="height:340px"></div>
  </div>

  <div class="panel">
    <h2>What a cohort does after its first month</h2>
    <div class="note">Each row is the set of customers whose first purchase was in that month; the cells are the share of them who bought again that many months later. Month 0 is the cohort itself and is left blank.</div>
    <div id="cohort" class="plot" style="height:380px"></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h2>Month by month</h2>
      <div class="note">The measure chosen above, per calendar month in this view.</div>
      <div id="monthly" class="plot" style="height:330px"></div>
    </div>
    <div class="panel">
      <h2>Who the customers are</h2>
      <div class="note">Recency and frequency quintiles on the last day of the data; bars show customers, the line shows revenue share.</div>
      <div id="segments" class="plot" style="height:330px"></div>
    </div>
  </div>

  <footer>
    Built from the UCI Online Retail dataset (CC BY 4.0). Rows without a customer id, cancellations, zero prices and
    non-positive quantities are excluded from the customer analysis and counted in the README. Recency is measured
    from the last invoice in the file, so a customer who stopped buying early looks dormant by definition.
  </footer>
</div>
<script>__PLOTLY__</script>
<script>
const P = __DATA__;
const FONT = {family:'-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif', size:12, color:'#1f2933'};
const BASE = {font:FONT, margin:{l:56,r:16,t:8,b:40}, paper_bgcolor:'#fff', plot_bgcolor:'#fff',
              hoverlabel:{bgcolor:'#fff', bordercolor:'#dfe3e8', font:FONT}};
const CONFIG = {displayModeBar:false, responsive:true};
const el = id => document.getElementById(id);
const ACCENT = '#1f6f8b', WARM = '#a4452f';
const gbp = v => '£' + v.toLocaleString('en-GB', {maximumFractionDigits:0});

function block() { return P.data[el('country').value]; }

function kpis() {
  const b = block();
  el('k-rev').textContent = gbp(b.revenue);
  el('k-cust').textContent = b.customers.toLocaleString('en-GB');
  el('k-repeat').textContent = (100 * b.repeat_revenue_share).toFixed(1) + '%';
  el('k-top').textContent = (100 * b.marks['0.05']).toFixed(1) + '%';
}

function lorenz() {
  const b = block();
  const pts = b.lorenz;
  const marks = [[0.01,'top 1%'],[0.05,'top 5%'],[0.10,'top 10%'],[0.20,'top 20%']];
  const traces = [
    {type:'scatter', mode:'lines', x:pts.map(p=>p[0]), y:pts.map(p=>p[1]), line:{color:ACCENT, width:2.2},
     name:'actual', hovertemplate:'%{x:.0%} of customers<br>%{y:.0%} of revenue<extra></extra>'},
    {type:'scatter', mode:'lines', x:[0,1], y:[0,1], line:{color:'#c9ced4', width:1, dash:'dash'},
     name:'perfect equality', hoverinfo:'skip'},
    {type:'scatter', mode:'markers', x:marks.map(m=>m[0]), y:marks.map(m=>b.marks[String(m[0])]),
     marker:{size:8, color:WARM}, text:marks.map(m=>m[1]),
     hovertemplate:'%{text}<br>%{y:.0%} of revenue<extra></extra>', showlegend:false}
  ];
  Plotly.react('lorenz', traces, Object.assign({}, BASE, {margin:{l:56,r:16,t:8,b:44},
    xaxis:{title:{text:'share of customers, largest first', font:{size:11}}, tickformat:'.0%', gridcolor:'#eceff1'},
    yaxis:{title:{text:'share of revenue', font:{size:11}}, tickformat:'.0%', gridcolor:'#eceff1'},
    legend:{orientation:'h', y:-0.24, font:{size:11}}}), CONFIG);
}

function cohort() {
  const b = block();
  const z = b.cohort_matrix;
  Plotly.react('cohort', [{type:'heatmap', z:z, x:[...Array(z[0].length).keys()], y:b.cohorts,
    colorscale:[[0,'#ffffff'],[0.35,'#cfe0e6'],[0.7,'#7fa9ba'],[1,'#12475a']], zmin:0, zmax:60,
    hovertemplate:'cohort %{y}<br>month %{x}<br>%{z}% still buying<extra></extra>',
    colorbar:{title:{text:'%', side:'right'}, thickness:10, len:0.8}}],
    Object.assign({}, BASE, {margin:{l:70,r:10,t:8,b:44},
      xaxis:{title:{text:'months since first purchase', font:{size:11}}, dtick:1},
      yaxis:{tickfont:{size:10.5}, autorange:'reversed'}}), CONFIG);
}

function monthly() {
  const b = block(), view = el('view').value;
  const y = view === 'revenue' ? b.monthly_revenue : b.monthly_customers;
  Plotly.react('monthly', [{type:'bar', x:b.months, y:y, marker:{color:ACCENT},
    hovertemplate:'%{x}<br>%{y:,.0f}<extra></extra>'}],
    Object.assign({}, BASE, {margin:{l:64,r:10,t:8,b:56},
      xaxis:{tickangle:-45, tickfont:{size:10}},
      yaxis:{title:{text: view === 'revenue' ? 'revenue' : 'customers', font:{size:11}}, gridcolor:'#eceff1'}}), CONFIG);
}

function segments() {
  const b = block();
  const order = ['champions','loyal','new','needs attention','at risk','hibernating'];
  const names = order.filter(k => b.segments[k]);
  const cust = names.map(k => b.segments[k].customers);
  const share = names.map(k => 100 * b.segments[k].share);
  Plotly.react('segments', [
    {type:'bar', x:names, y:cust, marker:{color:'#7fa9ba'}, name:'customers',
     hovertemplate:'%{x}<br>%{y:,} customers<extra></extra>'},
    {type:'scatter', mode:'lines+markers', x:names, y:share, yaxis:'y2', name:'revenue share',
     line:{color:WARM, width:2}, marker:{size:6},
     hovertemplate:'%{x}<br>%{y:.1f}% of revenue<extra></extra>'}
  ], Object.assign({}, BASE, {margin:{l:56,r:48,t:8,b:64},
    xaxis:{tickangle:-20, tickfont:{size:10.5}},
    yaxis:{title:{text:'customers', font:{size:11}}, gridcolor:'#eceff1'},
    yaxis2:{title:{text:'% of revenue', font:{size:11}}, overlaying:'y', side:'right', showgrid:false, range:[0,75]},
    legend:{orientation:'h', y:-0.3, font:{size:11}}}), CONFIG);
}

function render() { kpis(); lorenz(); cohort(); monthly(); segments(); }

function init() {
  const c = el('country');
  P.countries.forEach(k => { const o = document.createElement('option'); o.value = k;
    o.textContent = k === 'all' ? 'all countries' : k + ' (' + (100 * P.country_share[k]).toFixed(1) + '%)'; c.appendChild(o); });
  const v = el('view');
  [['revenue','revenue'],['customers','customers']].forEach(([val, label]) => {
    const o = document.createElement('option'); o.value = val; o.textContent = label; v.appendChild(o); });
  c.value = 'all'; v.value = 'revenue';
  ['country','view'].forEach(id => el(id).addEventListener('change', render));
  render();
}
init();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
