"""
Grounded by Code: detecting airline-caused disruptions in public BTS flight data
and estimating their cost.

This module holds the method. It is imported by run_period.py and the analysis
scripts; it is not run on its own.

Inputs
  - BTS Reporting Carrier On-Time Performance CSVs (one file per month)
  - BTS T-100 Domestic Segment (U.S. Carriers) CSVs, for passengers per flight

Method (Sections 4.1 to 4.4 of the paper)
  1. For each airline and day, an airline signal (carrier-caused plus late-aircraft
     delay minutes per flight, plus 60 x carrier-caused cancellations per flight)
     and an external signal built the same way from weather and NAS causes.
  2. A robust z-score of each signal against a lagged baseline (the 28 days ending
     10 days earlier, at least 7 days, MAD x 1.4826).
  3. A candidate day has an airline score of at least 4 and a carrier cancellation
     rate of at least 2%. On a disturbed day (national NAS score >= 3, national
     weather score >= 6 on the day or the 3 days before, or the airline's own
     external score >= 2) only a clear outlier is flagged (cancellation rate >= 20%
     and >= 3 x the median airline).
  4. Flags must be material (excess cancellations >= 2% of flights or excess delay
     >= 10 minutes per flight). Costs are in constant 2024 U.S. dollars.

A flag is a candidate airline-caused disruption, not proof of an IT outage.
The thresholds were frozen before the independent tests; do not change them
when reproducing the paper.
"""
import sys

import numpy as np
import pandas as pd

# ---- Cost parameters (all costs reported in constant 2024 U.S. dollars) -------
# CPI-U, U.S. city average, all items, annual averages (BLS): 2015 = 237.017, 2024 = 313.689
CPI_2015, CPI_2024 = 237.017, 313.689
PARAMS = {
    # DOT/FAA recommended value of travel time, air, intercity all purposes: $47.10 per
    # person-hour in 2015 dollars (FAA Economic Values, Sec. 1, Table 1-1; DOT 2016 guidance),
    # converted to 2024 dollars with CPI-U as the FAA guide recommends (= $62.34)
    "value_of_time_per_hr": 47.10 * CPI_2024 / CPI_2015,
    # Barnhart, Fearing & Vaze (2014), Operations Research 62(3), Table 3.4:
    # average delay per disrupted passenger in 2007 = 448.63 minutes (a time, no price year)
    "cancel_hours_lost": 448.63 / 60,
    # A4A (2025): 2024 average direct cost of aircraft block time, U.S. passenger airlines,
    # $/minute, 2024 dollars (DOT Form 41). Applied to all years as a 2024 resource cost.
    "airline_cost_per_delay_min": 100.76,
}
Z_THRESHOLD = 4.0       # airline score needed for a candidate day
WEATHER_Z_MAX = 2.0     # own external (weather + NAS) score at or above this => disturbed day
MIN_FLIGHTS = 100       # ignore airline-days with fewer flights
MIN_EXCESS_CANCEL_RATE = 0.02
MIN_EXCESS_DELAY_PER_FLIGHT = 10

COLS = ["FlightDate", "Reporting_Airline", "Cancelled", "CancellationCode",
        "CarrierDelay", "WeatherDelay", "NASDelay", "LateAircraftDelay", "ArrDelay"]


# BTS's download page uses these raw column names; map them to the names above.
RENAME = {
    "FL_DATE": "FlightDate", "OP_UNIQUE_CARRIER": "Reporting_Airline",
    "CANCELLED": "Cancelled", "CANCELLATION_CODE": "CancellationCode",
    "CARRIER_DELAY": "CarrierDelay", "WEATHER_DELAY": "WeatherDelay",
    "NAS_DELAY": "NASDelay", "LATE_AIRCRAFT_DELAY": "LateAircraftDelay",
    "ARR_DELAY": "ArrDelay",
}


def load_t100(paths):
    """Average passengers per departure, by carrier and month, from BTS T-100
    Domestic Segment (U.S. Carriers), scheduled passenger service only (CLASS F)."""
    t = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    t = t[t["CLASS"] == "F"]
    g = t.groupby(["UNIQUE_CARRIER", "YEAR", "MONTH"])[["PASSENGERS", "DEPARTURES_PERFORMED"]].sum()
    g = g[g["DEPARTURES_PERFORMED"] > 0]
    ppf = (g["PASSENGERS"] / g["DEPARTURES_PERFORMED"]).rename("pax_per_flight").reset_index()
    return ppf.rename(columns={"UNIQUE_CARRIER": "Reporting_Airline"})


def load(paths):
    frames = []
    for p in paths:
        df = pd.read_csv(p, low_memory=False).rename(columns=RENAME)
        frames.append(df[[c for c in COLS if c in df.columns]])
    df = pd.concat(frames, ignore_index=True)
    df["FlightDate"] = pd.to_datetime(df["FlightDate"].astype(str).str.split(" ").str[0],
                                      format="mixed")
    for c in ["CarrierDelay", "WeatherDelay", "NASDelay", "LateAircraftDelay", "ArrDelay"]:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    df["Cancelled"] = pd.to_numeric(df["Cancelled"], errors="coerce").fillna(0)
    df["carrier_cancel"] = ((df["Cancelled"] == 1) & (df["CancellationCode"] == "A")).astype(int)
    df["weather_cancel"] = ((df["Cancelled"] == 1) & (df["CancellationCode"] == "B")).astype(int)
    df["nas_cancel"] = ((df["Cancelled"] == 1) & (df["CancellationCode"] == "C")).astype(int)
    return df


def daily(df):
    g = df.groupby(["Reporting_Airline", "FlightDate"])
    d = g.agg(
        flights=("Cancelled", "size"),
        carrier_delay_min=("CarrierDelay", "sum"),
        late_aircraft_min=("LateAircraftDelay", "sum"),
        weather_min=("WeatherDelay", "sum"),
        nas_min=("NASDelay", "sum"),
        carrier_cancels=("carrier_cancel", "sum"),
        weather_cancels=("weather_cancel", "sum"),
        nas_cancels=("nas_cancel", "sum"),
    ).reset_index()
    # Outage knock-on delays show up as late-aircraft delay, so include them.
    d["airline_signal"] = (d["carrier_delay_min"] + d["late_aircraft_min"]) / d["flights"] \
        + 60 * d["carrier_cancels"] / d["flights"]
    d["external_signal"] = (d["weather_min"] + d["nas_min"]) / d["flights"] \
        + 60 * (d["weather_cancels"] + d["nas_cancels"]) / d["flights"]
    return d[d["flights"] >= MIN_FLIGHTS]


WINDOW, MIN_DAYS = 28, 7
# Baseline = the 28 days ending LAG days ago, so a multi-day meltdown cannot
# make itself look "normal" (Southwest's ran ~9 days in Dec 2022).
LAG = 10
SYSTEM_NAS_Z = 3.0       # national air-traffic (NAS) spike => FAA/system event, not airline IT
MULTI_AIRLINE_SHARE = 0.30  # spiking airlines carry >= 30% of national flights => multi-airline label
MIN_CARRIER_CANCEL_RATE = 0.02  # >=2% of the airline's flights cancelled for carrier reasons
STORM_Z = 6.0               # major national weather spike (today or past 3 days) => storm window
STORM_MIN_CANCEL_RATE = 0.20  # on a storm/system day, airline must cancel >=20% of its own flights
STORM_OUTLIER_X = 3.0         # ...and at least 3x the median airline's carrier-cancel rate


def _base(s):
    return s.shift(LAG).rolling(WINDOW, min_periods=MIN_DAYS)


def robust_z(s):
    med = _base(s).median()
    mad = _base(s).apply(lambda x: np.nanmedian(np.abs(x - np.nanmedian(x))), raw=True)
    return (s - med) / (1.4826 * mad.replace(0, np.nan))


def flag_outages(d):
    out = []
    for airline, g in d.sort_values("FlightDate").groupby("Reporting_Airline"):
        g = g.copy().set_index("FlightDate").asfreq("D").reset_index()   # keep calendar gaps honest
        g["Reporting_Airline"] = airline
        g["z_airline"] = robust_z(g["airline_signal"])
        g["z_external"] = robust_z(g["external_signal"])
        for col, base in [("carrier_delay_min", "baseline_carrier_min"),
                          ("late_aircraft_min", "baseline_late_min"),
                          ("carrier_cancels", "baseline_cancels")]:
            g[base] = _base(g[col]).median()
        out.append(g.dropna(subset=["flights"]))
    d = pd.concat(out)

    # National view of each day: is the FAA system (NAS) itself in trouble, and
    # how many airlines are spiking together?
    nat = d.groupby("FlightDate").agg(
        nas=("nas_min", "sum"), nas_c=("nas_cancels", "sum"),
        wx=("weather_min", "sum"), wx_c=("weather_cancels", "sum"),
        fl=("flights", "sum")).asfreq("D")
    nat["nas_signal"] = nat["nas"] / nat["fl"] + 60 * nat["nas_c"] / nat["fl"]
    nat["wx_signal"] = nat["wx"] / nat["fl"] + 60 * nat["wx_c"] / nat["fl"]
    nat["z_nas"] = robust_z(nat["nas_signal"])
    # Storm days plus the 3 days after: airlines log storm knock-on delays as their own.
    nat["z_wx_window"] = robust_z(nat["wx_signal"]).rolling(4, min_periods=1).max()
    spiking = d[d["z_airline"] >= 3].groupby("FlightDate")["flights"].sum()
    nat["spike_share"] = (spiking / nat["fl"]).fillna(0)
    d = d.merge(nat[["z_nas", "z_wx_window", "spike_share"]],
                left_on="FlightDate", right_index=True, how="left")

    # Cross-airline outlier test: this airline's own cancel rate vs the median airline that day.
    d["cancel_rate"] = d["carrier_cancels"] / d["flights"]
    peer_median = d.groupby("FlightDate")["cancel_rate"].transform("median")
    outlier = (d["cancel_rate"] >= STORM_MIN_CANCEL_RATE) & \
              (d["cancel_rate"] >= STORM_OUTLIER_X * peer_median.clip(lower=0.005))

    # An IT outage must make the airline cancel flights for its own reasons (code A).
    base_spike = (d["z_airline"] >= Z_THRESHOLD) & (d["cancel_rate"] >= MIN_CARRIER_CANCEL_RATE)
    system_day = d["z_nas"].fillna(0) >= SYSTEM_NAS_Z
    storm_window = d["z_wx_window"].fillna(0) >= STORM_Z
    own_weather = d["z_external"].fillna(0) >= WEATHER_Z_MAX
    disturbed = system_day | storm_window | own_weather
    # On a disturbed day, only a clear outlier versus other airlines counts.
    d["is_outage"] = base_spike & (~disturbed | outlier)
    d["event_type"] = np.select(
        [base_spike & disturbed & outlier,
         base_spike & system_day,
         base_spike & disturbed,
         d["is_outage"] & (d["spike_share"] >= MULTI_AIRLINE_SHARE),
         d["is_outage"]],
        ["Airline failure during storm/system event",
         "FAA/system event (excluded)",
         "Storm knock-on (excluded)",
         "Multi-airline disruption",
         "Single-airline disruption"],
        default="")
    return d


def cost(days, ppf, p=PARAMS):
    o = days[days["is_outage"]].copy()
    o["YEAR"], o["MONTH"] = o["FlightDate"].dt.year, o["FlightDate"].dt.month
    o = o.merge(ppf, on=["Reporting_Airline", "YEAR", "MONTH"], how="left")
    missing = o[o["pax_per_flight"].isna()]
    if len(missing):
        sys.exit(f"No T-100 passengers for: {missing[['Reporting_Airline','YEAR','MONTH']].drop_duplicates().values.tolist()}")
    o["excess_delay_min"] = ((o["carrier_delay_min"] - o["baseline_carrier_min"])
                             + (o["late_aircraft_min"] - o["baseline_late_min"])).clip(lower=0)
    o["excess_cancels"] = (o["carrier_cancels"] - o["baseline_cancels"]).clip(lower=0)
    # Materiality: an outage must be big enough to matter (>=2% extra cancellations
    # or >=10 extra delay minutes per flight); this drops tiny statistical blips.
    o = o[(o["excess_cancels"] / o["flights"] >= MIN_EXCESS_CANCEL_RATE)
          | (o["excess_delay_min"] / o["flights"] >= MIN_EXCESS_DELAY_PER_FLIGHT)].copy()
    o["pax_delay_hours"] = o["excess_delay_min"] / 60 * o["pax_per_flight"]
    o["pax_cancelled"] = o["excess_cancels"] * o["pax_per_flight"]
    o["passenger_cost_usd"] = (o["pax_delay_hours"] + o["pax_cancelled"] * p["cancel_hours_lost"]) \
        * p["value_of_time_per_hr"]
    o["airline_cost_usd"] = o["excess_delay_min"] * p["airline_cost_per_delay_min"]
    o["total_cost_usd"] = o["passenger_cost_usd"] + o["airline_cost_usd"]
    return o
