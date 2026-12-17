"""
Attribution check for the two Southwest detections in 2018-2019 (Section 5.8).

  python southwest_check.py

Compares Southwest's carrier cancellation rate, delay per flight and spike score on
February 22 and April 1, 2019 with its surrounding days, and shows every airline on
April 1, 2019 (the AeroData outage). Uses results/2018_2019_all_days.csv.
"""
import pandas as pd

d = pd.read_csv("results/2018_2019_all_days.csv", parse_dates=["FlightDate"])
d["cancel_pct"] = 100 * d.carrier_cancels / d.flights
d["delay_per_flight"] = (d.carrier_delay_min + d.late_aircraft_min) / d.flights
w = d[d.Reporting_Airline == "WN"].set_index("FlightDate")


def span(a, b):
    s = w.loc[a:b]
    return (f"{s.cancel_pct.min():.1f}% to {s.cancel_pct.max():.1f}%",
            f"median {s.delay_per_flight.median():.1f}, max {s.delay_per_flight.max():.1f}",
            f"{s.z_airline.min():.1f} to {s.z_airline.max():.1f}")


def day(t):
    r = w.loc[t]
    return f"{r.cancel_pct:.1f}%", f"{r.delay_per_flight:.1f}", f"{r.z_airline:.1f}"


print("Southwest, by day: carrier cancellation rate | delay min per flight | spike score")
for name, vals in [("Feb 12-21, 2019", span("2019-02-12", "2019-02-21")),
                   ("Feb 22, 2019 (flight-plan software outage)", day("2019-02-22")),
                   ("Mar 15-31, 2019", span("2019-03-15", "2019-03-31")),
                   ("Apr 1, 2019 (AeroData outage)", day("2019-04-01"))]:
    print(f"  {name:45s} {' | '.join(vals)}")
print(f"  Median carrier cancellation rate, Jan 1 - Feb 11, 2019: {w.loc['2019-01-01':'2019-02-11'].cancel_pct.median():.2f}%")
print(f"  National weather score on Feb 22, 2019: {w.loc['2019-02-22'].z_wx_window:.1f} (storm threshold 6)")

a = d[d.FlightDate == "2019-04-01"][["Reporting_Airline", "flights", "cancel_pct", "delay_per_flight", "z_airline", "z_external"]]
base = (d[d.FlightDate.between("2019-03-18", "2019-03-31")]
        .groupby("Reporting_Airline").delay_per_flight.median().rename("delay_median_Mar18_31"))
a = a.merge(base, on="Reporting_Airline").sort_values("z_airline", ascending=False).round(2)
print("\nAll airlines on April 1, 2019")
print(a.to_string(index=False))
n = d[d.FlightDate == "2019-04-01"].iloc[0]
print(f"National NAS score {n.z_nas:.1f}, national weather score {n.z_wx_window:.1f}")
