"""
Figures 1 and 2 of the paper.

  python make_figs.py

Uses results/dev_recent_all_days.csv and results/dev_recent_outage_days.csv.
Writes figures/figure1_southwest_dec2022.png and figures/figure2_crowdstrike_jul2024.png.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

BLUE, GREY, TEXT, MUTED = "#257de0", "#9a9a9a", "#191919", "#666666"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False})

d = pd.read_csv("results/dev_recent_all_days.csv", parse_dates=["FlightDate"])
d["rate"] = 100 * d.carrier_cancels / d.flights
flags = pd.read_csv("results/dev_recent_outage_days.csv", parse_dates=["FlightDate"])
Path("figures").mkdir(exist_ok=True)


def flagged(airline, a, b):
    f = flags[(flags.Reporting_Airline == airline) & flags.FlightDate.between(a, b)]
    return d.merge(f[["Reporting_Airline", "FlightDate"]], on=["Reporting_Airline", "FlightDate"])


def fmt(ax):
    loc = mdates.AutoDateLocator(maxticks=7)
    ax.xaxis.set_major_locator(loc)
    f = mdates.ConciseDateFormatter(loc)
    f.offset_formats = [""] * 6
    ax.xaxis.set_major_formatter(f)
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)


# Figure 1: Southwest, December 2022 - January 2023
a, b = "2022-12-01", "2023-01-31"
p = d[d.FlightDate.between(a, b)]
wn = p[p.Reporting_Airline == "WN"].sort_values("FlightDate")
others = p[p.Reporting_Airline != "WN"].groupby("FlightDate").rate.median()
n_others = p[p.Reporting_Airline != "WN"].Reporting_Airline.nunique()
fig, ax = plt.subplots(figsize=(7.0, 3.2))
ax.axvspan(pd.Timestamp("2022-12-21"), pd.Timestamp("2023-01-02"), color="#efefef", lw=0)
ax.text(pd.Timestamp("2022-12-20"), 79, "Winter Storm Elliott\nperiod (DOT) ", color=MUTED, fontsize=8, va="top", ha="right")
ax.axvline(pd.Timestamp("2023-01-11"), color=MUTED, ls="--", lw=1)
ax.text(pd.Timestamp("2023-01-11"), 79, " FAA NOTAM failure", color=MUTED, fontsize=8, va="top")
ax.plot(others.index, others.values, color=GREY, lw=1.5, label=f"Median of other {n_others} carriers")
ax.plot(wn.FlightDate, wn.rate, color=BLUE, lw=2, label="Southwest")
fw = flagged("WN", a, b)
ax.scatter(fw.FlightDate, fw.rate, s=36, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3,
           label="Flagged airline-caused disruption")
ax.set_ylim(0, 80)
ax.set_ylabel("Carrier-caused cancellations (% of flights)")
ax.set_xlabel("December 2022 – January 2023")
fmt(ax)
ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.66, 0.84), fontsize=8)
fig.tight_layout()
fig.savefig("figures/figure1_southwest_dec2022.png", dpi=300)

# Figure 2: four airlines, July 12-31, 2024 (same vertical scale)
a, b = "2024-07-12", "2024-07-31"
names = {"DL": "Delta", "UA": "United", "AA": "American", "NK": "Spirit"}
p = d[d.FlightDate.between(a, b)]
ymax = p[p.Reporting_Airline.isin(names)].rate.max() * 1.1
fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.4), sharex=True, sharey=True)
for ax, (code, name) in zip(axes.flat, names.items()):
    s = p[p.Reporting_Airline == code].sort_values("FlightDate")
    ax.axvline(pd.Timestamp("2024-07-19"), color=MUTED, ls="--", lw=1)
    ax.plot(s.FlightDate, s.rate, color=BLUE, lw=2)
    f = flagged(code, a, b)
    ax.scatter(f.FlightDate, f.rate, s=30, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
    ax.set_title(name, loc="left", fontsize=9, color=TEXT)
    ax.set_ylim(0, ymax)
    fmt(ax)
for ax in axes[1, :]:
    ax.set_xlabel("July 2024")
for ax in axes[:, 0]:
    ax.set_ylabel("Carrier-caused\ncancellations (%)")
fig.tight_layout()
fig.savefig("figures/figure2_crowdstrike_jul2024.png", dpi=300)
print(f"Saved two figures; Figure 1 compares Southwest with {n_others} other carriers.")
