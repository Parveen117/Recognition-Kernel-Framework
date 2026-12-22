# Which history improves a one-day forecast?

On the German archive the existing online learner reduced mean absolute error
from **34.82555 to 29.43174 GWh/day** when given three more forecasts based on
weekly changes. Keeping the old model settings while adding those forecasts
already produced 30.19338. All four comparisons below use the existing
[context learner](self_learning.py), with updated forecast inputs in a
[separate offline experiment](memory_learning.py).

## Framework source and precise claim

M. Dabas, *Recognition Kernel Framework*, v3.4,
[doi:10.5281/zenodo.25281563](https://doi.org/10.5281/zenodo.25281563).
[MR-02, Theorems 4.1 and 6.1](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md#L110-L320)
give the endpoint test and the minimum linear repair. The cited text matches
the [release source](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/486bd638b580a5598576611fef66b2c890680bab/theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md).
The [RRC guide](../../../RECOGNITION_RESIDUE_CALCULUS.md) gives the wider
framework. Cite the [protocol](memory_protocol.json) and [experiment
certificate](memory_learning_certificate.json) separately for the new
measurements of forecast error. The release above predates this experiment.

For a day t on complete history, declare the ordered vector
`x=(y[t−7],y[t−1],y[t−8])`, visible weekly reading `E=x1`, retained
difference `G=x2−x3` and target pair `(E+G,E+G/2)` before rounding or
clipping. Changing x2 changes the target without changing E. On the kernel
of E both changes are multiples of G, so the rank is one. By MR-02 one
additional scalar suffices and is necessary for this linear pair relative
to E. This refers to the weekly anchor alone. The old learner already has
some temporal information. No minimum is claimed for the full bank, the
nonlinear median, the underlying process, or tomorrow's unknown consumption.

The power experts return the weekly anchor plus the last weekly difference,
plus half the difference, or plus the median of the last three such
differences. Each expert adds one correction to the anchor. Zero differences
recover the anchor. With an unavailable anchor use the origin. An unavailable
weekly difference gives zero correction. If three differences are unavailable,
use the last correction. Each issued level is clipped below at zero.

For rainfall, the same question motivates comparing histories with the same
visible event. The original weather learner receives only the indicator of
at least 10 mm precipitation. The extension uses dry, light and heavy days
in ordered contexts of length 1, 2 and 3. Each observation updates the
preceding context before issuing the next forecast. The global probability
starts from a Beta(1,1) prior. For each successive context order the estimate
is `(events + 8 × previous probability)/(count + 8)`. A gap clears the
recent context. The running counts and shrinkage are statistical choices.
The linear theorem supplies no guarantee of better weather forecasts.

## Evaluation and comparisons

| Daily series | Evaluation | Paired / planned | Old online | Expanded online | Relative decrease | Single expert selected on development |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Seattle, Brier | 2015 | 365/365 | 0.081229 | 0.076455 | 5.88% | **0.073760** |
| New York, Brier | 2015 | 365/365 | 0.087916 | **0.077200** | 12.19% | 0.077596 |
| Germany, MAE GWh/day | 2015–2017 | 1,096/1,096 | 34.82555 | **29.43174** | 15.49% | 36.74494 |
| PJM, MAE MW daily mean | 2001 | 361/365 | 1,420.34856 | **1,343.20608** | 5.43% | 1,633.26725 |

The independently coded conventional conditional EWMA ranker uses the same
forecasts, selected configuration, prior, rounding and tie order. It matches
the expanded learner on every issued prediction. These results support a
change to the forecast inputs on these archives. The experiment finds no
advantage over the corresponding conventional estimator. Seattle's single
selected expert beats the combined forecast. The earlier [standalone
Seattle estimate](DISCOVERED_FOUNDATIONS_APPLICATIONS.md) used frozen
conditional tables. The new estimates update after each observed outcome.

### Separating information from model selection

| Series | Old bank, old settings | Old bank, new settings | Expanded bank, old settings | Expanded bank, new settings |
| --- | ---: | ---: | ---: | ---: |
| Seattle | 0.081229 | 0.084914 | 0.073568 | 0.076455 |
| New York | 0.087916 | 0.088775 | 0.077257 | 0.077200 |
| Germany | 34.82555 | 42.39091 | 30.19338 | 29.43174 |
| PJM | 1,420.34856 | 1,420.34856 | 1,343.20608 | 1,343.20608 |

The additional inputs reduce measured loss on all four archives even with
the original settings fixed. The two cross-combinations are diagnostic
comparisons added after the primary run. They do not determine the reported
model. In Germany, changing only the settings actually worsens performance.

| Rainfall Brier | Original | Add only binary histories | Add only a one-day three-category context | Add all three categorical histories |
| --- | ---: | ---: | ---: | ---: |
| Seattle | 0.081229 | 0.077151 | 0.077740 | 0.076455 |
| New York | 0.087916 | 0.078134 | 0.077282 | 0.077200 |

These additional diagnostics use the same development search in each column.
A binary-only history already helps. In New York the full model improves
only slightly over using one three-category day. Feature detail, estimator
choice and history depth can each contribute.

## Protocol and limits

- Start from the pinned [eight-expert learner](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/applications/external_benchmarks/global_challenge_pilots/self_learning.py)
  and [first complementary-memory adapter](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/894e64c811b0a5344b266d70bf19308008131f0e/applications/external_benchmarks/global_challenge_pilots/discovery_memory.py).
  The latter supplies the category cut and conditional-count primitives.
  Each site trains independently. Dates are logical archive order. Only the
  current and preceding observations are available at issue. The learner
  updates previous forecasts when the corresponding result arrives.
- Both banks search 18 settings on development, in the same order of
  trend, calendar phase and joint context, EWMA rates 2%, 10% and 30%,
  and ensemble sizes 1 and 3. The prior count is 16. Omit development
  labels at or beyond the first held-out issue. Select the expanded bank
  only for strictly lower development loss, which happened for all four sites.
  No holdout losses enter configuration selection.
- The [protocol](memory_protocol.json) records the exact archive mirrors,
  file hashes, units and dates. Seattle and Germany revisit prior research.
  New York and PJM are additional historical cohorts in this experiment.
  No independent registration or prospective trial is claimed. Source
  coverage, revisions and operational publication times require separate
  verification. A rain indicator measures a proxy. The power series measure
  electricity consumption or load. These results cannot validate weather
  alerts or outage alarms.
- For the PJM archive, group by the stored calendar date and accept exactly
  24 distinct hourly labels. The daily mean is formed in integer milli-MW
  ticks with ties to even. No timezone reassignment is made. On 1 April and
  28 October 2001 an incomplete day removes a target and the following
  origin. Four planned forecasts are excluded. The certificate retains
  missing counts and a digest covering every planned record.
- Loss numerators use exact integers with measurements and probabilities
  in thousandths. Divide by paired count times 1,000 for MAE or 1,000,000
  for Brier. Percentage decrease is 100 times the difference divided by the
  old loss. No pooled score or claim of statistical significance is made.

## Replay with Python 3.12

Obtain the four unmodified files at the [pinned URLs](memory_protocol.json)
and name them weather.csv, cities.csv, power.csv and pjm.csv as listed in the
protocol. Raw data remain external. From this directory run

```sh
MEMORY_DATA=/path/to/archives python3.12 -B -m unittest -v test_memory_learning
python3.12 -B memory_learning.py verify --data /path/to/archives
```

The [tests](test_memory_learning.py) compare the original bank with the
unchanged learner on each site, perturb future observations, exercise
missing inputs and the issue boundary, and reject altered data and
certificates. Without MEMORY_DATA the three full-archive tests skip.
The verifier recomputes the complete packet. Use a new path with
`bench --data /path/to/archives --certificate /new/path.json` for a separate
test. No application service or upstream certificate is changed.
