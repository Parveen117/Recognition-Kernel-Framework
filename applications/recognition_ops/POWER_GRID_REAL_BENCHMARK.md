# Power-grid real-data benchmark: California demand forecast

## Scope and source

This is an additive **retrospective** demand-forecast correction benchmark, not a fault/outage predictor or operational controller. It complements the fixed-population warning pilot; no outage outcomes are manufactured from demand values.

Source: US EIA Form-930 hourly balancing-authority records, through the October 2019 release of the [EIA Cleaned Hourly Electricity Demand Data](https://github.com/truggles/EIA_Cleaned_Hourly_Electricity_Demand_Data/tree/b80145df5f92aba56c52ed45281831b93543fb3b). The release documents the original published balancing-authority day-ahead forecast separately from the raw observed demand and cleaned/imputed demand. [Pinned CISO CSV](https://github.com/truggles/EIA_Cleaned_Hourly_Electricity_Demand_Data/blob/b80145df5f92aba56c52ed45281831b93543fb3b/data/release_2019_Oct/balancing_authorities/CISO.csv); Git blob SHA-1 `9cae9594d298147ea901c4c25d3d2df5c44cbe6c`. No source dataset is redistributed here.

Use all 8,760 UTC hours of 2018, with January–June as initial history and July–December as test targets. These dates and model settings were selected for this exploratory retrospective run, not publicly preregistered. Use only positive integer **raw** demand labeled OKAY and positive integer published forecast values; do not use imputed outcomes. Source quality categories were determined retrospectively by the archive; they are not an independent quality feed available at forecast time. Values or publication timestamps could have been revised. The 48-hour lag is a conservative declared availability assumption, not proof of point-in-time availability. No prospective claim follows.

## Recognition construction and controls

For operator forecast F(t) and observed demand Y(t), retain the signed residual r(t)=Y(t)-F(t), rather than discarding it after the evaluation. The readout context is (UTC hour, weekday/weekend). The additive correction uses the rounded median of admitted residuals in the preceding 56 days and no later than t-48 hours, with at least eight matched residuals. Compare the corrected forecast against the identical-context rolling arithmetic mean, an initial-history context mean (frozen at the test boundary with the same 48-hour lag), same-hour-last-week persistence, and the actual published operator forecast. All use the same matched score population. Rounding is nearest integer MW, ties to even; errors and aggregate numerators are exact integers.

This is a classical robust residual estimator interpreted as a recognition cut with retained relation. It is not a new native dynamical law, a demonstration of superiority over statistical learning, or a derivation of grid physics. A native selection rule would require an explicitly constructed carrier, declared specialization compatibility, and independently justified physical inputs.

The frozen test population contains 4,416 hours; 4,349 are jointly evaluated, 27 lack usable actuals, and 40 have insufficient matched history (including missing weekly observations or context support). No missing forecasts occur among hours with usable actuals. Coverage is 98.48%; excluded hours remain part of the digest and denominator report.

| Predictor | MAE (MW) | RMSE (MW) |
|---|---:|---:|
| Published balancing-authority forecast | 541.84 | 731.00 |
| Weekly persistence | 1362.79 | 2076.24 |
| Frozen training context mean correction | 542.77 | 750.86 |
| Rolling context mean correction | **528.82** | **706.70** |
| Recognition context median correction | 531.67 | 712.08 |

The candidate improves MAE over the operator by 1.88% on this matched population, but is 0.54% worse than the matched rolling mean. The rolling mean wins; the adverse comparison is retained. These point estimates do not establish statistical significance, field reliability or generalization. ARIMA, weather-aware regression, boosted trees and external untouched authorities/seasons are not evaluated in this stage.

## Exact Python replay

From this directory download the pinned full CISO CSV from the linked source (raw file, not the GitHub HTML view), then run:

```sh
python3.12 -IB power_grid_benchmark.py /path/to/CISO.csv --verify power_grid_certificate.json
```

The script checks the full Git blob content hash before extracting lines 21938–30697 inclusive, plus the original header, with LF line endings. Alternatively provide precisely that slice with the header and final LF. The slice SHA-256 is pinned. The run reported here used that source-pinned slice, not a full downloaded CSV; the full-blob extraction route was not executed here. No external dependencies are needed.

The certificate binds code, source, full cohort statuses, exact summed absolute/squared/signed errors and a sequential SHA-256 commitment over target records. Controls mutate unavailable outcomes and future forecasts, compare prefix predictions, check robust median behavior and reject altered source bytes. The chain is a replay commitment rather than authentication of the original observations. The replay passed twice in CPython 3.12.16.

## Next gates

1. Preregister fixed comparison settings for multiple untouched authorities and future periods; add weekly-block uncertainty intervals, weather-aware and stronger regression baselines and an explicit archived forecast issuance/observation receipt policy.
2. Measure model coverage separately from archive coverage and account for time-dependent data quality, drift and operational costs. Do not select a model based on this test and then report the same holdout as untouched evidence.
3. For the actual grid warning contract, obtain time-stamped warnings and independently recorded outages for a complete declared asset/window population, including quiet windows. Use the existing [power-grid pilot](POWER_GRID_PILOT.md) to retain records and assess precision/recall. Neither this demand benchmark nor operator forecast error substitutes for those labels.

No live grid connection, production deployment or control instructions are provided.
