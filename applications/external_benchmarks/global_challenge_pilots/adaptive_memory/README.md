# When does past electricity demand justify correcting tomorrow’s forecast?

Across five Indian regions and four Brazilian subsystems, the revised learner
reduced next-day mean absolute error (MAE) at every site relative to the
original learner and both Ridge controls. **The stronger comparison is with
Ridge given the same weekday and lag inputs.** Mean error fell 3.11% in India
and 2.72% in Brazil. The additional daily adjustment had mixed effects.
These are historical replays with simulated issue times.

[Initial certificate](certificate.json) · [Failure analysis](diagnosis.json) ·
[Revised protocol](validation.json) · [All 13 methods](validation_certificate.json) ·
[Python replay](#reproduce-and-report)

## Why the Eastern and North Eastern regions lost

The [first protocol](protocol.json) selected at most three differences from
91 pairs of lagged readings. A new rule was tried on the following 28 days.
The rule with the lowest recorded absolute error could take over for the next
block if at least 21 paired outcomes were available and it improved on the
incumbent by at least 1%. Yesterday, last week's level and the learned rule
could each win. A decision could then persist through a reversal.

On 26 February 2026, Eastern switched to the same day last week after its
previous 28-day absolute error total of 196.000 MU narrowly beat 198.913 MU.
Over the next block ending 25 March, that choice cost 435.060 MU more than
repeating yesterday's value. On 196 learned days the method instead saved
222.914 MU. The two effects explain the net 212.146 MU loss.

North Eastern used last week's level on 1–28 January and 26 February–25 March.
Those 56 days added 81.780 MU of the total 84.913 MU deficit against yesterday.
The learned days added the remaining 3.133 MU. This identifies the forecast
decisions responsible for the loss. The data do not identify a physical cause.

| Indian 2026 replay, MU/day | Yesterday | Original learner | Replayed without weekly promotion | Original Ridge |
|---|---:|---:|---:|---:|
| Eastern | 16.3191 | 16.9184 | 15.7157 | 15.8342 |
| North Eastern | 2.1378 | 2.3776 | 2.1415 | 2.1020 |
| Five-region mean | 26.7468 | 24.7576 | 24.4699 | 24.4977 |

The original Ridge used continuous weights on all 91 differences and never
switched wholesale to last week's value. Across 1,770 regional forecasts,
the original learner lost 460.057 MU in cumulative absolute error relative to
Ridge. Weekly decisions accounted for +536.439 MU, persistence +278.994 MU and
learned days −355.376 MU. These route totals are descriptive because the
routes cover different dates. [The ablation](diagnose.py) recomputes every
downstream decision, changing 28 Eastern and 84 North Eastern forecasts.
Its small aggregate advantage over Ridge is exploratory. North Eastern still
trailed Ridge and persistence. The initial analysis covered 1 January through
20 December 2026. Its separate 28-state analysis overlaps the regions.

## What changed in the mathematics and code

[MR-02, Theorems 4.1 and 6.1](../../../../theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md)
characterize when a linear observation preserves its target and the minimal
linear repair. [Recognition Completion](../../RECOGNITION_COMPLETION.md)
asks which distinctions a target requires.
[Recognition Residue Calculus](../../../../RECOGNITION_RESIDUE_CALCULUS.md)
motivates carrying the unresolved part of a reading. The following forecast
rules are modelling choices. Those results supply no accuracy guarantee.

1. **Preserve order.** Suppose two forecasts are 0 and 10. Fourteen outcomes
   of 0 followed by fourteen of 10 give the same two absolute-loss totals
   (140, 140) as the reverse history. Recovering the most recent winner is
   impossible from those totals alone. The [exact witness](test_repair.py)
   shows the ordered update distinguishes these two histories. This is a
   finite counterexample to using totals for that target.
2. **Learn a change relative to yesterday.** For 14 readings, all pairwise
   differences are determined by the 13-dimensional centered vector.
   The identity `sum(i<j)(x_i-x_j)^2 = 14 sum(i)(x_i-mean(x))^2` gives
   the lag penalty 0.1/14 corresponding to the original pair penalty 0.1.
   V2 predicts the normalized daily change with these centered lags and
   seven calendar phase indicators. Their penalty is 1. The model refits
   every seven days on up to 168 earlier dates with 84 complete examples
   required. Both Ridge and the robust fit share these inputs. Starting
   from the quadratic fit, the latter uses three Huber reweightings.
   With incomplete inputs, use the median change for that weekday in
   the past 12 weeks if at least four pairs exist, otherwise carry yesterday.
3. **Learn how much to apply.** Let d be the predicted correction to yesterday
   and r the observed daily change. Once r arrives, retain the pair, scale s
   and whether d and the weekday change had strictly positive product.
   Use up to 84 previous calendar days. For age k in days, the weight w is
   `2^(-(k-1)/28)`, doubled if the recorded agreement flag matches today's.
   For a proposed fraction a between 0 and 1, minimize the historical score

   `0.05 |1-a| + sum_i w_i |r_i - a d_i| / s_i`.

   For every nonzero d, factor out its absolute value. This gives a weighted
   median of r/d with weight w|d|/s, including a vote at 1 of weight 0.05.
   Zero corrections add a constant. Clip the lower median to the interval.
   This proves optimality for the stated historical objective before final
   rounding. [The implementation](repair.py) also runs a control with equal
   age and context factors. The forecast error is a residual. No EMK Seam
   Curvature measurement is inferred from it.

## Separate historical tests

The study used a [locked comparison](https://github.com/Parveen117/Recognition-Kernel-Framework/commit/cbaf7e6a06cac767bb9bf29b8382caee581c5cc6)
and [code fixed before scoring](https://github.com/Parveen117/Recognition-Kernel-Framework/commit/2e33121a73c895347b9a3ed4a6c6e186202a7056).
The Indian window predates the diagnosis and uses previously unscored dates
from the same source. Brazil is a different external archive. Dates, schema
and availability were checked in advance. Each forecaster can learn from
earlier outcomes as they mature. No site uses observations from another
test site. The common calendar includes all sites in a panel.

| Method (lower MAE is better) | India 2022, MU/day | Brazil 2024–25, mean MW |
|---|---:|---:|
| Yesterday | 20.8533 | 1084.1796 |
| Last week | 41.0808 | 934.6074 |
| Previous 11-expert learner | 19.2977 | 572.7534 |
| Immediate sparse refit | 20.0002 | 552.6969 |
| Gradient boosting | 23.2269 | 625.2642 |
| Original learner | 19.8269 | 551.2736 |
| Original learner without weekly promotion | 19.6956 | 550.2387 |
| Original Ridge | 19.8566 | 555.2815 |
| Ridge with matching weekday inputs | 16.8782 | 454.7087 |
| Simple median weekday change | **16.0610** | 452.9764 |
| Robust model before daily adjustment | 16.4434 | **441.5831** |
| Uniform age and context factors | 16.4378 | 442.8977 |
| Revised learner | 16.3536 | 442.3227 |

Each Indian region had 356 issues, 356 observed outcomes and 349 paired
dates out of 365. Gaps never compress the calendar. Missing origins cause
abstention across methods. Unavailable outcomes are excluded from scoring
and learning. On the 276 Indian dates with full inputs for both models,
v2 still beat both Ridge controls at each site. All four Brazilian subsystems
had 731 paired days out of 731. In total 4,669 paired site-days were scored.
The trace includes 28 earlier shadow days per site, excluded from these totals.

| Region | V1 | Original Ridge | Weekday Ridge | V2 |
|---|---:|---:|---:|---:|
| India, Northern | 37.2965 | 37.2927 | 32.5399 | 31.2162 |
| India, Western | 22.7698 | 23.2819 | 19.3670 | 18.6603 |
| India, Southern | 26.8754 | 26.2807 | 20.4700 | 20.4620 |
| India, Eastern | 10.3251 | 10.4317 | 10.1082 | 9.6219 |
| India, North Eastern | 1.8674 | 1.9960 | 1.9058 | 1.8075 |
| Brazil, North | 144.8319 | 144.1407 | 120.4792 | 118.2177 |
| Brazil, Northeast | 291.0408 | 296.3797 | 242.2689 | 236.9523 |
| Brazil, South | 570.9553 | 579.9305 | 478.4240 | 472.3194 |
| Brazil, Southeast/Central West | 1198.2663 | 1200.6750 | 977.6626 | 941.8013 |

The predeclared joint criterion passed. Every site had at least 95% coverage
and both panels had upper 95% limits below zero against v1 and original Ridge.
The paired intervals below use 2,000 circular draws of 14-day blocks with
shared date draws within each country. Negative differences favor v2.

| 95% interval for v2 minus control | India, MU/day | Brazil, mean MW |
|---|---:|---:|
| V1 | [−4.002, −2.932] | [−130.878, −85.044] |
| Original Ridge | [−4.075, −2.937] | [−133.307, −91.233] |
| Weekday Ridge | [−0.917, −0.200] | [−17.930, −7.240] |
| Before daily adjustment | [−0.300, +0.069] | [−1.701, +3.178] |
| Uniform age and context | [−0.177, +0.009] | [−1.670, +0.462] |

These intervals condition on issued predictions. Additional comparisons are
descriptive. The change to weekday inputs, anchor, penalties, fallback and
refit cadence explains much of the difference from the original Ridge. The
individual contribution of daily calibration remains unresolved. A useful
next trial would freeze the simple weekday rule and the unadjusted robust
fit as primary competitors and timestamp forecasts before outcomes arrive.

## Reproduce and report

Use Python 3.12 from this directory with an empty data folder. Raw inputs
remain external. The default commands recompute and check committed totals,
model outcomes and trace hashes. A completed check and a favorable model
result are distinct. The trace path must be new.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v test_adaptive_memory test_repair
python compare.py ./data --fetch --trace ./issues.jsonl
python audit_trace.py ./issues.jsonl
python diagnose.py ./data
python replay.py ./data --fetch --verify
```

The last command additionally fetches the state archive. The
[standard-library audit](audit_trace.py) checks each issue and outcome hash
and independently recounts all 13 methods from the trace. It does not
authenticate the source publisher or externally timestamp predictions.
For a reproducibility report, include the commit, environment, command,
input hashes, paired counts and first differing date or successful result.
A failure with a minimal example is as useful as a match. The reported runs
were made during development. Independent replication is still open.

### Source records

- Halcyon Vector (2026), [India Power Grid — NLDC Daily PSP Reports](https://www.kaggle.com/datasets/halcyonvector/india-power-grid-nldc-daily-psp-reports),
  [Grid-India](https://grid-india.in/en/reports/daily-psp-report) via
  [Grid-Sentinel tables and attribution](https://github.com/Deducinnamoroll/Grid-Sentinel/blob/ddd05fbc034f6b22196f4cb81c8a989e8e056d6b/Dataset/README.md),
  CC BY-SA 4.0. We extract regional and state daily energy met. Unserved
  demand is outside that measure.
- Operador Nacional do Sistema Elétrico, [Carga de Energia Diária](https://dados.ons.org.br/dataset/carga-energia),
  CC BY, via [pinned CSV mirror](https://github.com/pemodest0/Assyntrax/tree/d6580b777a45792a62e47953e2da2aca03453189/data/raw/ONS/ons_carga_diaria).
  We take daily mean MW from each subsystem separately.
- [Open Power System Data](https://open-power-system-data.org/) Germany via
  [jenfly](https://github.com/jenfly/opsd/blob/e62374961f90a1accced6d2bbca5afe7f9e05045/opsd_germany_daily.csv)
  supplies the frozen original control. Both protocols pin the necessary
  files by SHA-256 directly or through the earlier record.

We quantize levels to thousandths and derive error summaries. Historical
files may contain revisions. The simulated issue assumes the previous
day's measurement is available. No claim of operational timing, measured
grid savings, independent certification or general superiority follows.
