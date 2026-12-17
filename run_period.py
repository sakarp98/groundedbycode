"""
Run the frozen method on one period and save the results.

  python run_period.py --name 2015_2017 --ontime "data/ontime/2015_2017/*.csv" --t100 "data/t100/*.csv"

Writes
  results/<name>_all_days.csv     every airline-day with its scores (input to the other scripts)
  results/<name>_outage_days.csv  flagged airline-days with costs (2024 dollars)

Periods used in the paper: dev_recent (Dec 2022, Jan 2023, Jul 2024, Oct 2025 - Sep 2026),
2015_2017 and 2018_2019. Each on-time file is read and summarised one at a time to save memory.
"""
import argparse
import glob
from pathlib import Path

import pandas as pd

import outage_cost as oc

ap = argparse.ArgumentParser()
ap.add_argument("--name", required=True)
ap.add_argument("--ontime", required=True, help="glob of BTS on-time CSVs")
ap.add_argument("--t100", required=True, help="glob of BTS T-100 CSVs")
a = ap.parse_args()

files = sorted(glob.glob(a.ontime))
t100 = sorted(glob.glob(a.t100))
if not files or not t100:
    raise SystemExit("No input files found; check the --ontime and --t100 paths.")

Path("results").mkdir(exist_ok=True)
daily = pd.concat([oc.daily(oc.load([f])) for f in files], ignore_index=True)
days = oc.flag_outages(daily)
days.to_csv(f"results/{a.name}_all_days.csv", index=False)
out = oc.cost(days, oc.load_t100(t100)).sort_values(["FlightDate", "Reporting_Airline"])
out.to_csv(f"results/{a.name}_outage_days.csv", index=False)
print(f"{a.name}: {len(files)} files, {int(daily.flights.sum()):,} flights, "
      f"{len(out)} flagged airline-days, ${out.total_cost_usd.sum()/1e6:,.1f} million (2024 dollars)")
