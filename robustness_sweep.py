"""
Threshold robustness (Section 5.10): rerun detection on both test periods 24 times,
each time changing one setting and keeping the others at their frozen values.

  python robustness_sweep.py

Uses results/<period>_all_days.csv (no raw data needed). Flags that appear only
under an alternative setting were not verified, so the confirmed-IT cost for those
settings counts only flags already labelled as IT outages.
Writes results/robustness_sweep.csv.
"""
import glob

import numpy as np
import pandas as pd

import outage_cost as oc

RAW = ["FlightDate", "Reporting_Airline", "flights", "carrier_delay_min", "late_aircraft_min", "weather_min",
       "nas_min", "carrier_cancels", "weather_cancels", "nas_cancels"]
PERIODS = {p: (f"results/{p}_all_days.csv", f"validation/{p}/answer_key_{p}.csv", f"validation/{p}/labels_{p}.csv")
           for p in ["2015_2017", "2018_2019"]}
LARGE = {"E2", "E4", "E6", "E7", "E10", "F2", "F5", "F7"}   # size groups as in recall.py
DEFAULT = dict(Z_THRESHOLD=4.0, MIN_CARRIER_CANCEL_RATE=0.02, W=60, STORM_Z=6.0, SYSTEM_NAS_Z=3.0,
               WEATHER_Z_MAX=2.0, STORM_MIN_CANCEL_RATE=0.20, LAG=10, WINDOW=28,
               MIN_EXCESS_CANCEL_RATE=0.02, MIN_EXCESS_DELAY_PER_FLIGHT=10)
VARIANTS = [("Main settings", {})] + [(f"{k} = {v}", {k: v}) for k, vs in [
    ("Z_THRESHOLD", [3.0, 3.5, 4.5, 5.0]), ("MIN_CARRIER_CANCEL_RATE", [0.01, 0.03]), ("W", [30, 120]),
    ("STORM_Z", [5.0, 7.0]), ("SYSTEM_NAS_Z", [2.5, 3.5]), ("WEATHER_Z_MAX", [1.5, 2.5]),
    ("STORM_MIN_CANCEL_RATE", [0.15, 0.25]), ("LAG", [7, 14]), ("WINDOW", [21, 35]),
    ("MIN_EXCESS_CANCEL_RATE", [0.01, 0.04]), ("MIN_EXCESS_DELAY_PER_FLIGHT", [5, 20])] for v in vs]

ppf = oc.load_t100(glob.glob("data/t100/*.csv"))
data = {p: (pd.read_csv(a, parse_dates=["FlightDate"])[RAW],
            pd.read_csv(b, parse_dates=["start_date", "end_date"]),
            pd.read_csv(c, parse_dates=["FlightDate"]))
        for p, (a, b, c) in PERIODS.items()}


def run(daily, s):
    for k, v in s.items():
        if k != "W":
            setattr(oc, k, v)
    d = daily.copy()
    d["airline_signal"] = (d.carrier_delay_min + d.late_aircraft_min) / d.flights + s["W"] * d.carrier_cancels / d.flights
    d["external_signal"] = (d.weather_min + d.nas_min) / d.flights + s["W"] * (d.weather_cancels + d.nas_cancels) / d.flights
    return oc.cost(oc.flag_outages(d), ppf)


rows = []
for name, change in VARIANTS:
    s = {**DEFAULT, **change}
    caught, total, nflags, it_cost, unverified = set(), 0.0, 0, 0.0, 0
    r = {"variant": name}
    for per, (daily, key, lab) in data.items():
        o = run(daily, s)
        nflags += len(o)
        total += o.total_cost_usd.sum()
        for e in key.itertuples():
            hit = o[o.Reporting_Airline.isin(e.airline_code.split(";"))
                    & (o.FlightDate >= e.start_date) & (o.FlightDate <= e.end_date + pd.Timedelta(days=1))]
            if len(hit):
                caught.add(e.event_id)
        m = o.merge(lab[["Reporting_Airline", "FlightDate", "is_it"]], on=["Reporting_Airline", "FlightDate"], how="left")
        it_cost += m[m.is_it == 1].total_cost_usd.sum()
        unverified += m.is_it.isna().sum()
        r[f"flags_{per}"] = len(o)
        r[f"cost_{per}_M"] = round(o.total_cost_usd.sum() / 1e6, 1)
    r.update(events_detected=f"{len(caught)}/18", large_detected=f"{len(caught & LARGE)}/8", flags=nflags,
             unverified_flags=int(unverified), total_cost_M=round(total / 1e6, 1),
             confirmed_IT_cost_M=round(it_cost / 1e6, 1), detected=" ".join(sorted(caught)))
    rows.append(r)
    print(f"{name:34s} large {r['large_detected']}  flags {nflags:3d}  total ${r['total_cost_M']:8.1f}M  "
          f"confirmed IT ${r['confirmed_IT_cost_M']:6.1f}M", flush=True)

for k, v in DEFAULT.items():       # restore frozen settings
    if k != "W":
        setattr(oc, k, v)
pd.DataFrame(rows).to_csv("results/robustness_sweep.csv", index=False)
