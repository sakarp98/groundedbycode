# Verification of the 32 flagged airline-days, 2015-2017 (method run unchanged)
Answer key locked 2026-12-17T03:05Z (sha256 f2918a51...) before detection was run.

| Label | Days | Cost ($M, central, 2024 dollars) | Share of cost |
|---|---|---|---|
| IT outage (answer-key events) | 8 | 492.4 | 64.0% |
| IT outage, regional partner knock-on (ExpressJet, 2016-08-08) | 1 | 7.7 | 1.0% |
| Airline operational failure after weather (Delta Apr 6-7 2017; Frontier Dec 20, 22 2016) | 4 | 170.1 | 22.1% |
| Labor dispute (Spirit 2017-05-08) | 1 | 5.9 | 0.8% |
| Weather (American 2015-03-06; Spirit 2017-09-14) | 2 | 12.3 | 1.6% |
| No public explanation found | 16 | 81.3 | 10.6% |
| Total | 32 | 769.7 | 100% |

Costs recomputed in constant 2024 dollars (run label_flags.py to reproduce).

Unexplained flags by airline: Spirit 7, ExpressJet 2, Frontier 2, Alaska 1, JetBlue 1, Hawaiian 1, United 1, Southwest 1.

Additional documented IT outages found during verification (NOT in the pre-registered key; reported separately):
- JetBlue 2016-01-14, Verizon data-center power outage: not flagged (z=2.1, carrier cancel rate 0.9%).
- JetBlue 2015-03-30, systems outage, check-in delays: not flagged (z=5.4 but carrier cancel rate 0.3% < 2% rule).
