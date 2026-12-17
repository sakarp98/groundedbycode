"""
Cost results and cost-assumption tests (Sections 4.4, 6.1 to 6.4).

  python cost_tests.py

All values are in constant 2024 U.S. dollars. The flagged days are held fixed;
only the cost inputs change. Sources for each input are given in the paper.
"""
import pandas as pd

import outage_cost as oc

V = oc.PARAMS["value_of_time_per_hr"]          # $62.34 per passenger-hour (2024 dollars)
A = oc.PARAMS["airline_cost_per_delay_min"]    # $100.76 per block minute (A4A, 2024)
CPI = {2015: 237.017, 2018: 251.107, 2024: 313.689}   # BLS CPI-U annual averages
A4A_2015, A4A_2018 = 65.43, 74.20                     # A4A $/block minute, nominal
VARIABLE_SHARE = 5161 / 5799                          # FAA Economic Values, Sec. 4, Table 4-7 (YE June 2023)
DELAY_MIN = {"low": 368.66, "central": 448.63, "high": 516.93}   # Barnhart et al. (2014), Table 3.4


def load(name):
    return pd.read_csv(f"results/{name}_outage_days.csv", parse_dates=["FlightDate"])


dev = load("dev_recent")
periods = {
    "Independent test 1: 2015-2017": load("2015_2017"),
    "Independent test 2: 2018-2019": load("2018_2019"),
    "Recent: Oct 2025 - Sep 2026": dev[dev.FlightDate >= "2025-10-01"],
    "Development: Dec 2022 - Jan 2023": dev[dev.FlightDate < "2023-02-01"],
    "Development: Jul 2024": dev[dev.FlightDate.between("2024-07-01", "2024-07-31")],
}


def total(o, minutes=448.63, airline_scale=1.0):
    passenger = (o.pax_delay_hours + o.pax_cancelled * minutes / 60) * V
    return (passenger + o.airline_cost_usd * airline_scale).sum() / 1e6


print(f"Value of passenger time: ${V:.2f} per hour (2024 dollars)\n")
print("Totals by period, $ million (delay per disrupted passenger: low / central / high)")
for name, o in periods.items():
    print(f"  {name:36s} {len(o):3d} days  " + "  ".join(f"{total(o, m):8.1f}" for m in DELAY_MIN.values()))

r2015 = A4A_2015 * CPI[2024] / CPI[2015] / A
r2018 = A4A_2018 * CPI[2024] / CPI[2018] / A
print(f"\nA4A block-minute cost in 2024 dollars: 2015 ${A4A_2015*CPI[2024]/CPI[2015]:.2f}, "
      f"2018 ${A4A_2018*CPI[2024]/CPI[2018]:.2f} (2024: ${A:.2f}); variable share {VARIABLE_SHARE:.1%}")
print("Airline-cost tests, $ million: main | 2015 A4A | 2018 A4A | variable only | share from cancelled passengers")
for name, o in list(periods.items())[:3]:
    cancel_share = (o.pax_cancelled * DELAY_MIN["central"] / 60 * V).sum() / 1e6 / total(o)
    print(f"  {name:36s} {total(o):8.1f} {total(o, airline_scale=r2015):8.1f} {total(o, airline_scale=r2018):8.1f} "
          f"{total(o, airline_scale=VARIABLE_SHARE):8.1f} {cancel_share:8.1%}")

# Passenger and airline split, passengers and passenger-hours (Sections 6.1 and 6.3)
print("\nSplit (central): passenger $M | airline $M | passengers on cancelled flights | passenger-hours of delay")
for name, o in list(periods.items())[:3]:
    p = (o.pax_delay_hours + o.pax_cancelled * DELAY_MIN["central"] / 60) * V
    print(f"  {name:36s} {p.sum()/1e6:8.1f} {o.airline_cost_usd.sum()/1e6:8.1f} "
          f"{o.pax_cancelled.sum():12,.0f} {o.pax_delay_hours.sum():14,.0f}")

# Worked example (Section 4.4): Alaska Airlines, October 23, 2025
r = dev[(dev.Reporting_Airline == "AS") & (dev.FlightDate == "2025-10-23")].iloc[0]
hours_cancel = r.pax_cancelled * DELAY_MIN["central"] / 60
print(f"\nWorked example, Alaska Airlines 2025-10-23: {r.flights:.0f} flights, excess delay {r.excess_delay_min:,.0f} min, "
      f"excess cancellations {r.excess_cancels:.0f}, {r.pax_per_flight:.1f} passengers per flight")
print(f"  passenger delay hours {r.pax_delay_hours:,.0f}; passengers on cancelled flights {r.pax_cancelled:,.0f} "
      f"x 7.48 h = {hours_cancel:,.0f} h; total {r.pax_delay_hours + hours_cancel:,.0f} passenger-hours")
print(f"  passenger cost ${(r.pax_delay_hours + hours_cancel)*V/1e6:.2f}M + airline cost ${r.airline_cost_usd/1e6:.2f}M "
      f"= ${r.total_cost_usd/1e6:.2f}M")
