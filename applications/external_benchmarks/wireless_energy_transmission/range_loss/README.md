# WPT-03 — budget-aware wireless reach and link-loss audit

**23 December 2026 · exact finite certificate and external measured-data distance split.** This extends [WPT-02/02A](../README.md) without changing its frozen model or receiver records. The aim is to deliver more useful energy from a fixed energy budget by declining measurements that cannot pay for themselves and retaining the missing response when it matters.

## Recognition rule: the observer has an energy cost

Source foundation: [MR-02 minimal memory repair](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/b19219eaae5c5c86a2aa82388116b88dfd2a8752/theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md) and [R8 complementary observation](https://github.com/Parveen117/Recognition-Physics-Derivations/blob/4daa97f08292d7a274908d6cc83815d7b515a9bc/02-relational-response/CURVATURE_OBSERVATION_R8.md). Here the cut is the choice to acquire or not acquire the complementary observation; the observer's additional energy enters the objective. The passive two-port Hermitian representation, fixed stationarity, exact known diagonal/real observation, bounded complementary error and an illustrative propagation adapter are admitted assumptions, not derived native field laws. Earlier calibration is shared and its expense excluded, not free in a physical system.

For a passive positive contraction H with real diagonal x,y and off-diagonal a+ib, set d=(x+y)/2, r=d+|a|. Both H and I-H positive semidefinite imply b² ≤ B=min(xy,(1-x)(1-y))-a². The best of four equal-power control commands is d+max(|a|,|b|). For delivery energy N and new pilot-plus-auxiliary energy c, a paid probe can improve net useful fraction above r only if

```
B > ((1+c/N)*r-d)^2.
```

Proof: the no-pilot real optimum is r. No paid observation can yield capture exceeding max(r,d+sqrt(B)); its net fraction is at most N/(N+c) times that capture. If the inequality fails, both terms are at most r after accounting for cost. Since r≥d≥0 and c>0, squaring preserves the inequality. The cut therefore safely declines a probe exactly when its possible net gain is nonpositive. If a probe is acquired, select the quadrature command only if its error-bounded lower capture beats r. This protects capture, not net benefit after a sunk pilot expense. The identical conventional interval/value-of-information inequality is included as an exact matched comparator, not a claimed advantage over it.

## Exact finite result

N=16, c=9/8 illustrative energy units. The original 433-carrier lattice and a disjoint 1,600-carrier validation lattice are evaluated at zero and 1/64 error (distinct error values only). The latter has 4,800 bounded-error cases.

| Policy | Mean net useful fraction, validation (epsilon=1/64) | New pilots | RMS normalized reach* |
|---|---:|---:|---:|
| Fixed first command | 50.0000% | 0 | 2.8278 |
| Known real optimum, no probe | 63.1500% | 0 | 3.1787 |
| Always probe once | 63.7898% | 4,800 | 3.1947 |
| Recognition budget cut | **64.7785%** | **3,798** | **3.2194** |
| Matched conventional interval | 64.7785% | 3,798 | 3.2194 |
| Nondeployable budget oracle | 66.3570% | 1,854 | 3.2584 |

*Illustrative T(rho)=1/rho², minimum useful fraction 1/16 and rho≥1; RMS of reach with infeasible reference cases assigned zero (27 fixed cases, zero for others). Dimensionless, not metres. No change to propagation law. Cut vs always probe: +0.9887 percentage points useful fraction, +1.55% relative, +0.772% RMS normalized reach, 1,002/4,800 pilots safely skipped (20.875%), 1,002 wins, 3,798 ties, zero losses. Cut vs known real-only: +2.58% relative net, but 1,944 cases lose, 1,854 win and 1,002 tie. On the original lattice at epsilon=1/64, mean net 60.1941% vs always-probe 59.9855% **and real-only 60.5658%**: no universal net improvement. Matched conventional ties every case. No unsafe skips relative to the budget oracle. The extra pilot can be unprofitable; the certificate preserves a counterexample.

Path/capture energy closure is checked exactly at rho=1,2,4: T*p + (1-T) + T*(1-p) = 1. All terms nonnegative. Unreceived path energy is not necessarily dissipative loss; the cost of pilots/auxiliaries is counted separately. This audit cannot establish reduced absorption or free-space path loss.

## External measured distance response

Source: Chan-Mi Song, Hong-Jun Lim, Son Trinh-Van, Kang-Yoon Lee, Youngoo Yang and Keum-Cheol Hwang, “Dual-Band RF Wireless Power Transfer System with a Shared-Aperture Dual-Band Tx Array Antenna,” *Energies* 14(13), 3803 (2021), [DOI](https://doi.org/10.3390/en14133803), Tables 2 and 3. [CSV](data/song2021_tables2_3.csv) manually transcribes only the published numerical W entries: two bands, two conventional control modes, seven measured distances from 1 to 3.92 m, reported RF transmission 10 W. This is their experimental apparatus, not ours. Distances 1, 1.5 and 2 m calibrate each band-mode; 2.5, 3, 3.5 and 3.92 m are fixed held-out distances (16 observations). The table was known during protocol construction; this is not a blinded prospective experiment.

| Predictor | Held-distance MAE (mW) | Maximum abs. error (mW) |
|---|---:|---:|
| Source paper calculated | 2.012500 | 5.100000 |
| Empirical inverse square | 1.936983 | 6.461111 |
| Ordinary ratio calibration | 0.837478 | 3.014911 |
| Recognition cut residual calibration | **0.837478** | **3.014911** |

58.386% lower MAE than the reported source calculations, exactly tied with conventional ratio calibration; the correction uses the same training evidence. It is prediction improvement, not increases in physical received power. The trained min/max attenuation envelope covers only 5/16 held-out values; among 112 threshold decisions it abstains once, makes one false admission, zero false denials and 110 correct decisions. It is not a calibrated uncertainty interval or safe deployment gate. The raw cut-calibrated point model makes one false admission, too.

At 3.92 m, both conventional modes measured 22.4 mW at 2.482 GHz (0.224% RF link fraction, 99.776% uncaptured at receiver). At 5.73 GHz they measured 4.8 and 5.0 mW respectively. At a 27 mW threshold, 2.482 GHz source beam-focusing extends the largest tested qualifying distance from 3.0 to 3.5 m; this is the published conventional experiment, not a framework hardware gain. Across all threshold intervals, largest tested extension is 0.5 m for each band; neither continuous nor maximum possible range is inferred. Exact breakpoint intervals and all measured values are in the certificate.

## Reproduce / evidence boundary

```sh
python3.12 -IB range_loss.py --check
```

[Fixed protocol](PROTOCOL.md) · [Exact rational implementation](range_loss.py) · [Certificate (all scenarios aggregated, all held-distance predictions and source range intervals)](range_certificate.json) · [Source numbers](data/song2021_tables2_3.csv).

The certificate is reproducible calculation under declared assumptions and printed source values; it is not an independent experimental verification. Next gate: a separately calibrated, independent low-power laboratory distance sweep with paired coherent measurements and measured source, received, control and auxiliary energy under identical conditions; preregister stronger matched classical steering and drift controls. Measure net DC efficiency and link budget, then test whether any gain survives. No new hardware, deployment, source-field change or physical range extension is claimed.
