"""
Detection of the documented outages in the two locked answer keys (Sections 5.5, 5.8, 5.9).

  python recall.py

An outage counts as detected if any listed airline is flagged between the outage's
start date and one day after its end date (the pre-registered rule).
The conservative classification also excludes the two Southwest detections that
coincided with other problems at the airline (F5 and F7; Section 5.8).
"""
import math

import pandas as pd

KEYS = {"2015_2017": "validation/2015_2017/answer_key_2015_2017.csv",
        "2018_2019": "validation/2018_2019/answer_key_2018_2019.csv"}
CONSERVATIVE_EXCLUDE = {"F5", "F7"}

# Size groups used in the paper. The locked keys use slightly different tier words;
# this mapping is the only place they are grouped. Note: E10 (Delta, January 2017)
# is tiered "moderate-cancel" in the locked key and grouped with the large,
# cancellation-heavy outages in the paper (see ALT_GROUP below for the other reading).
GROUP = {"major-cancel": "Large, mainly cancellations",
         "cancellation-heavy": "Large, mainly cancellations",
         "moderate-cancel": "Large, mainly cancellations",
         "major-delay": "Large, mainly delays",
         "delay-heavy": "Large, mainly delays",
         "moderate": "Moderate",
         "minor": "Minor"}
ALT_GROUP = {**GROUP, "moderate-cancel": "Moderate"}
ORDER = ["Large, mainly cancellations", "Large, mainly delays", "Moderate", "Minor"]


def wilson(k, n, z=1.959964):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


rows = []
for per, path in KEYS.items():
    key = pd.read_csv(path, parse_dates=["start_date", "end_date"])
    flags = pd.read_csv(f"results/{per}_outage_days.csv", parse_dates=["FlightDate"])
    for e in key.itertuples():
        hit = flags[flags.Reporting_Airline.isin(e.airline_code.split(";"))
                    & (flags.FlightDate >= e.start_date)
                    & (flags.FlightDate <= e.end_date + pd.Timedelta(days=1))]
        rows.append({"event_id": e.event_id, "airline": e.airline, "start": e.start_date.date(),
                     "tier": e.tier, "detected": len(hit) > 0,
                     "flag_dates": " ".join(sorted({f"{r.Reporting_Airline} {r.FlightDate.date()}" for r in hit.itertuples()}))})
ev = pd.DataFrame(rows)
print(ev.to_string(index=False))


def table(groups, title):
    ev["group"] = ev.tier.map(groups)
    print(f"\n{title}")
    print(f"{'Outage size':30s} {'Primary':>9s} {'95% interval':>14s} {'Conservative':>13s} {'95% interval':>14s}")
    def line(name, sub):
        k1 = int(sub.detected.sum())
        k2 = int((sub.detected & ~sub.event_id.isin(CONSERVATIVE_EXCLUDE)).sum())
        n = len(sub)
        a, b = wilson(k1, n)
        c, d = wilson(k2, n)
        print(f"{name:30s} {f'{k1} of {n}':>9s} {f'{a:.0%} to {b:.0%}':>14s} {f'{k2} of {n}':>13s} {f'{c:.0%} to {d:.0%}':>14s}")
    for g in ORDER:
        line(g, ev[ev.group == g])
    line("All large", ev[ev.group.str.startswith("Large")])
    line("All listed outages", ev)


table(GROUP, "Size groups as in the paper (Section 5.9)")
table(ALT_GROUP, "Alternative: E10 kept in its locked tier (moderate)")
