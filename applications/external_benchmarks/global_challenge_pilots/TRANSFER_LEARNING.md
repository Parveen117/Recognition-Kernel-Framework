# Recognition Self-Learning — transferable relations

**Learn a useful relation in one place, carry the experience to another, and let new evidence determine whether to keep it.**

This increment extends the [trained contextual learning programme](SELF_LEARNING.md).
The goal is not to copy demand, measurement units or physical parameters from one
region to another. Instead, the system carries the learned comparative
reliability of forecasting relations: which expert works in which prior-observation
context. A receiving environment has its own measurements and can continue
learning, selectively retaining or retiring the transferred experience.

## First cross-region result

Source: the pinned Open Power System Data German daily-consumption archive,
using **2006-01-01 through 2011-12-29 only**.
All 2,188 matured source forecasts train the final source relationship state.
The 2010–2011 source development segment supplies 728 paired targets for
configuration selection. Neither target archive participates in that selection.

Two fresh-to-this-campaign target archives start after the German source cutoff:

- Victoria, Australia, 2012–2014: AEMO operational electricity demand, from the
  [tsibbledata documentation](https://tsibbledata.tidyverts.org/reference/vic_elec.html)
  and pinned Rdatasets mirror. Complete UTC days are aggregated to the daily
  mean of the archived half-hour demand readings.
- Spain, 2019: [hourly power_demand project archive](https://github.com/ignaciopr/Energy-Analysis-of-Spain-in-2019),
  aggregated to complete UTC-day means. The archive labels Spain and 2019;
  original monitoring provenance and the absolute physical unit are not
  independently established in that mirror. We retain its native reading units
  rather than assigning a unit or an official source not documented there.

The [protocol](transfer_manifest.json) binds the immutable input mirrors,
source cutoff, calendar cohort, 30- and 90-day diagnostic windows, candidate
configuration grid, transfer prior and gate. No target configuration is
selected using target outcomes.

### Complete target cohorts

Lower MAE is better. Columns are independent site-native units and are not
averaged together. All nine methods score the same paired targets.

| Forecast rule | Victoria (1,094 / 1,095) | Spain archive (363 / 364) |
|---|---:|---:|
| Persistence (zero-learning reading) | 311.67215 | 1712.27994 |
| Conventional weekly seasonal naive | 303.53502 | 1184.34588 |
| Static expert selected on German development | 303.53502 | 1184.34588 |
| Global ranking frozen from Germany | 303.53502 | 1184.34588 |
| **Contextual ranking frozen from Germany** | 245.13960 | **775.92339** |
| Conventional global rank learner, trained online on target | 282.18374 | 1175.31899 |
| Matched contextual learner, cold at target | 245.63828 | 993.32189 |
| **Transferred contextual learner**, continuing online | 236.80384 | 792.44707 |
| **Learner with adaptive transfer gate** | **231.70941** | 815.87861 |

Across the two targets, 1,457 of 1,459 planned next-day pairs are evaluable.
The first calendar day is an origin only, not a forecast target. Each target
archive has one incomplete or absent last planned UTC day; those outcomes are
explicitly missing, not zeros or selectively removed. Victoria has 1,095 complete
days and Spain has 364 complete days.

**Victoria:** the feedback-controlled gate reduces error by **23.66%** against
weekly seasonal naive and **5.67%** against the otherwise identical target-only
contextual learner. The ungated warm transfer also improves against the
target-only learner (3.60%).

**Spain archive:** the frozen German contextual ranking requires **zero target
outcomes to train its ranking state** and gives 34.49% lower MAE than weekly
seasonal naive and 21.89% lower MAE than the matched cold contextual learner.
It still uses target readings available at each origin to compute expert
forecasts. Continuing warm transfer gives 20.22% lower error than the matched
cold learner, and the adaptive gate gives 17.86% lower error. The fixed source
ranking happens to perform best on this archive; learning is not assumed to
improve every subsequent step.

### First 30 and 90 forecast targets

The receiving context may initially be sparse and seasonal lags may fall back
to persistence. Early windows were fixed before scoring. Their results model
the practical question of how quickly useful experience becomes available.

| Archive / window | Persistence | Weekly | Cold contextual | Frozen source contextual | Warm transfer | Gated transfer |
|---|---:|---:|---:|---:|---:|---:|
| Victoria, 30 | 428.57 | 527.10 | 526.49 | 474.45 | 459.68 | 482.49 |
| Victoria, 90 | 329.18 | 435.69 | 370.73 | 383.38 | 364.67 | 358.99 |
| Spain, 30 | 1989.92 | 1924.15 | 1706.47 | 1433.11 | 1433.11 | 1527.41 |
| Spain, 90 | 1786.27 | 1061.79 | 1002.49 | 803.61 | 803.61 | 835.04 |

Victoria's short-window persistence is valuable; across the complete cohort,
the gate chooses the warm relation on 617 of 1,094 paired days. Spain's gate
chooses it on 332 of 363. This preserves a route for context-specific adaptation
without asserting one policy should replace all existing specialist predictors.

## Typed carrier and scale-independent cut

At each ordered issue origin retain the site identity, expert forecast vector,
observed trend, origin weekday and quarter, target identity and later matured
outcome. The complementary expert channels remain present even when the
forecast selects only one. Geography and measurement units remain attached to
their source readings. Cross-site transport acts on a dimensionless reliability
state rather than on raw measurements.

For an admitted forecast vector x and matured outcome y, let the error of
expert e be d_e = |x_e - y|. Let the integer midrank reading be

    r_e = 1000 [2 # {j: d_j < d_e} + # {j: d_j = d_e} - 1].

Tied experts retain equal ranks. For an exact positive affine change of the
forecast vector and outcome, x'_e = a x_e + b and y' = a y + b, with a > 0,
each error becomes a d_e. Thus every strict ordering and equality is retained,
and the rank vector is exactly unchanged. This establishes unit independence
of the rank operation on exact admitted values; it does not claim the entire
quantized forecast pipeline is scale invariant.

For each source or target separately maintain global and conditional
exponentially updated rank vectors. Blend the conditional rank into the global
rank with a prior equivalent to 16 matured context observations. The contextual
modes are trend, weekday, weekday × trend, weekday × quarter, and their joint
relation. The eight identical forecast experts include persistence, trailing
means, horizon drift, level EWMAs and short/long calendar lags. Missing lags
fall back to persistence; a missing origin produces no forecast.
The source-only development run evaluates 30 contextual configurations and
six global configurations (three rank learning rates and two ensemble sizes).
It selects phase (weekday × quarter), rank rate 10%, single expert; the global
selection uses 2%, single expert. The static selection is weekly seasonal naive.

Transport the frozen source conditional score vector S into the receiving
site. If the receiver's conditional score vector is T and its local context
count is n, the warm score is

    W_e = round_even((32 S_e + n T_e)/(32+n))

with source-only fallback for an unobserved context. For general source
strength s >= 0, define s=0 to return the receiver's score exactly, including
the no-history persistence case. The zero-transport specialization is
therefore the original local learning operation. Source and receiver score
updates are distinct; neither raw source demand nor future receiver outcomes
enter the target estimate. State hashes certify the source state remains
unchanged across both evaluations. The rank operator and transfer gate are
finite adapters, not a completed universal construction of the native operator
carrier.

A further controller checks whether warm transfer is actually helpful.
At an issue origin it retains the differences between warm and cold absolute
losses for the most recent 30 **matured paired forecasts** (not future labels).
It selects warm initially until eight paired outcomes are available, and
thereafter selects warm if the sum of those differences is nonpositive;
otherwise it selects cold. These constants are held fixed on both targets.
It does not reselect the reported best method in hindsight.

## Reproduction

Python 3.12, standard library only. No raw archive is redistributed. Download
the three pinned source files from the preceding learning manifest and the
transfer protocol, using their exact filenames; the previous benchmark
source files and certificates remain unchanged.

```sh
cd applications/external_benchmarks/global_challenge_pilots
python3.12 -B -m unittest -v test_relation_transfer
python3.12 -B relation_transfer.py verify --data /absolute/path/to/pilot-data
python3.12 -B relation_transfer.py train --data /absolute/path/to/pilot-data --certificate /tmp/transfer-replay.json
```

[The exact transfer certificate](transfer_certificate.json) records source-only
development scores for all configurations, complete source state and hashes,
every selected comparator, integer loss numerators and denominators, coverage,
causal gate counts and record digests. Python 3.12.16 training completed in
approximately 2.5 seconds on the execution host; seven focused controls passed,
including affine rank invariance, zero transport, state immutability,
suffix perturbation, missingness and full-cohort reconciliation. The exact
certificate replay passed.

**Next research direction:** extend transfer to more independently sourced
regions and then to richer relations across domains. These retrospective
comparisons show a testable mechanism for transporting useful recognition
experience, without implying live grid control, official forecast approval,
or universal forecasting superiority.
