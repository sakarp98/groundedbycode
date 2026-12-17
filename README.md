# Grounded by Code

Code and validation files for the paper *Grounded by Code? Detecting Airline-Caused Disruptions and
Measuring Their Cost to U.S. Air Travel from Public Flight Data*.

The method finds airline-days with unusually large airline-caused delays and cancellations in public
Bureau of Transportation Statistics (BTS) flight data, separates them from weather and air traffic
system events, and estimates their passenger and airline cost in constant 2024 U.S. dollars.
A flagged day is a **candidate** airline-caused disruption, not proof of an IT outage; every flag in the
paper's test periods was checked against public evidence (see `validation/`).

## Repository contents

| File | What it does | Paper section |
|---|---|---|
| `outage_cost.py` | The method: signals, robust scores, flagging rules, cost formula | 4.1 to 4.4 |
| `run_period.py` | Runs the method on one period and saves results | 3, 5, 6 |
| `label_flags.py` | Joins public-evidence labels to the flags; precision and cost shares | 5.6, 5.8, 5.9 |
| `recall.py` | Detection of the documented outages by size, primary and conservative, with 95% Wilson intervals | 5.5, 5.8, 5.9 |
| `southwest_check.py` | Attribution check for the two Southwest detections in 2019 | 5.8 |
| `robustness_sweep.py` | 24 threshold settings on both test periods | 5.10 |
| `cost_tests.py` | Cost totals, sensitivity, airline-cost tests and the worked example | 4.4, 6.1 to 6.4 |
| `make_figs.py` | Figures 1 and 2 | 5.1, 5.3 |
| `validation/` | Locked answer keys with SHA-256 checksums, the 2018-2019 search protocol, flag labels and their sources | 5.5 to 5.9 |
| `results/` | Outputs of the scripts, as reported in the paper | |

## Data

The raw data are public and are not included because of their size. Download them from BTS TranStats
(https://www.transtats.bts.gov) and place them as follows:

```
data/ontime/dev_recent/   On-Time: Reporting Carrier On-Time Performance (1987-present), one CSV per month:
                          December 2022, January 2023, July 2024, October 2025 to September 2026
data/ontime/2015_2017/    the same table, January 2015 to December 2017
data/ontime/2018_2019/    the same table, January 2018 to December 2019
data/t100/                T-100 Domestic Segment (U.S. Carriers), 2015 to 2019 and 2022 to 2026
```

On-time fields needed: `FL_DATE, OP_UNIQUE_CARRIER, CANCELLED, CANCELLATION_CODE, CARRIER_DELAY,
WEATHER_DELAY, NAS_DELAY, LATE_AIRCRAFT_DELAY, ARR_DELAY`.
T-100 fields needed: `PASSENGERS, DEPARTURES_PERFORMED, UNIQUE_CARRIER, CLASS, YEAR, MONTH`.

## Reproduce the paper

```
pip install -r requirements.txt

python run_period.py --name dev_recent --ontime "data/ontime/dev_recent/*.csv" --t100 "data/t100/*.csv"
python run_period.py --name 2015_2017  --ontime "data/ontime/2015_2017/*.csv"  --t100 "data/t100/*.csv"
python run_period.py --name 2018_2019  --ontime "data/ontime/2018_2019/*.csv"  --t100 "data/t100/*.csv"

python label_flags.py
python recall.py
python southwest_check.py
python cost_tests.py
python robustness_sweep.py     # needs data/t100 for passengers per flight
python make_figs.py
```

The scripts after `run_period.py` read only `results/` (plus `data/t100` for the sweep), so the
results can be checked without downloading the on-time data.

Expected headline results: 2015-2017, 32 flagged airline-days, $769.7 million; 2018-2019, 25 flagged
airline-days, $233.1 million; October 2025 to September 2026, 5 flagged airline-days, $73.9 million.

## Validation files

- `validation/2015_2017/answer_key_2015_2017.csv` was written and locked (2026-12-17 03:05 UTC) before the
  method was run on 2015-2017. Check it with `sha256sum -c answer_key.sha256` inside that folder.
- `validation/2018_2019/answer_key_2018_2019.csv` and `search_protocol.md` were written and locked
  (2026-12-17 03:51 UTC) before any 2018-2019 statistics were computed.
- `labels_<period>.csv` gives the public explanation found for each flagged day, and
  `flag_verification_<period>.md` summarises the explanations and the sources consulted.
- The thresholds in `outage_cost.py` were frozen before both tests and must not be changed when
  reproducing the paper.

## Cost inputs (2024 dollars)

| Input | Value | Source |
|---|---|---|
| Value of passenger time | $62.34 per hour ($47.10 in 2015 dollars, CPI-U adjusted) | FAA Economic Values, Section 1; BLS CPI-U |
| Airline cost of aircraft block time | $100.76 per minute (2024) | Airlines for America (2025) |
| Delay per disrupted passenger | 448.63 minutes (range 368.66 to 516.93) | Barnhart, Fearing and Vaze (2014), Table 3.4 |
| Passengers per flight | by airline and month | BTS T-100 |

## License

Code: MIT License (see `LICENSE`). The BTS data are public U.S. government data.
