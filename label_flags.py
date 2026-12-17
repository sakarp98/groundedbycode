"""
Join the public-evidence labels to the flagged airline-days and report what the
flags turned out to be (Sections 5.6, 5.8 and 5.9).

  python label_flags.py

Labels and their sources were assigned by hand from public reports; the sources for
each flagged day are in validation/<period>/flag_verification_<period>.md.
Writes results/<period>_outage_days_labeled.csv.
"""
import math

import pandas as pd

PERIODS = ["2015_2017", "2018_2019"]
# Southwest detections that coincided with other problems at the airline (Section 5.8)
UNCERTAIN = {("WN", "2019-02-22"), ("WN", "2019-04-01")}


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


both = []
for per in PERIODS:
    o = pd.read_csv(f"results/{per}_outage_days.csv", dtype={"FlightDate": str})
    lab = pd.read_csv(f"validation/{per}/labels_{per}.csv", dtype={"FlightDate": str})
    m = o.merge(lab, on=["Reporting_Airline", "FlightDate"], how="left", validate="1:1")
    if m["category"].isna().any():
        raise SystemExit(f"{per}: flags without a label:\n{m[m.category.isna()][['Reporting_Airline','FlightDate']]}")
    m.to_csv(f"results/{per}_outage_days_labeled.csv", index=False)
    t = m.groupby("category").agg(days=("FlightDate", "size"), cost=("total_cost_usd", "sum"))
    t["share_%"] = (100 * t["cost"] / t["cost"].sum()).round(1)
    t["cost"] = (t["cost"] / 1e6).round(1)
    print(f"\n{per}: {len(m)} flagged airline-days, ${m.total_cost_usd.sum()/1e6:,.1f} million")
    print(t.rename(columns={"cost": "cost_$M"}).to_string())
    both.append(m)

a = pd.concat(both, ignore_index=True)
n, tot = len(a), a.total_cost_usd.sum()
it = a[a.is_it == 1]
lo, hi = wilson(len(it), n)
print(f"\nBoth tests: {n} flags, ${tot/1e6:,.1f} million")
print(f"  Confirmed IT outages: {len(it)} ({100*len(it)/n:.0f}%; 95% interval {100*lo:.0f}% to {100*hi:.0f}%), "
      f"${it.total_cost_usd.sum()/1e6:,.1f} million ({100*it.total_cost_usd.sum()/tot:.1f}% of cost)")
unc = a.apply(lambda r: (r.Reporting_Airline, r.FlightDate) in UNCERTAIN, axis=1)
itc = a[(a.is_it == 1) & ~unc]
print(f"  Conservative (two Southwest days uncertain): {len(itc)} flags, ${itc.total_cost_usd.sum()/1e6:,.1f} million "
      f"({100*itc.total_cost_usd.sum()/tot:.1f}%)")
ac = a[a.airline_caused == 1]
print(f"  Airline-caused of any kind: {100*ac.total_cost_usd.sum()/tot:.1f}% of cost")
ne = a[a.category == "No public explanation found"]
print(f"  No public explanation: {len(ne)} flags ({100*len(ne)/n:.0f}%), {100*ne.total_cost_usd.sum()/tot:.1f}% of cost")
