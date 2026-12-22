# Discovered foundations in global applications — first execution

**22 December 2026 · archived observations and exact ideal quantum calculations.**
This extends the public discovery guides into a small, reproducible application
adapter. The original application suite, frozen benchmarks, and their sources
are not changed. No live service, hardware controller, or field acceptance is
modified.

## Source-to-application map

| Source (public) | Application target | Present state / next gate |
| --- | --- | --- |
| [RRC overview](../../../RECOGNITION_RESIDUE_CALCULUS.md), [RSC clock-free cut calculus](../../../theorum/24_clock_free_recognition_seam_cut_calculus.md) | Quantum gate verification; sensor trajectories | Exact H-H composition residue and phase-blindness witness below. Repeat on calibrated hardware with separately prepared bases. |
| [MR-02 path repair](../../../theorum/morphic_recognition/02_path_blindness_minimal_memory_repair.md), [MR-04 future closure](../../../theorum/morphic_recognition/04_future_complete_linear_recognition.md) | Power demand, weather, battery health, quantum state representation | Power linear correction and quantum minimal channels checked; weather ordered-state model is an exploratory statistical adapter, not a theorem about rainfall. Battery and other sensors need independent measured protocols. |
| [MR-01 typed residue](../../../theorum/morphic_recognition/01_typed_residue_non_cancellation.md) | AI source support, tool admission, clinical evidence and audit | Require each mandatory evidence gate; compare with conventional conjunctive checks at matched coverage. This packet does not change the existing AI service. |
| [SS1 sectoral signal](../../../research/sectoral_signal/THEOREM.md), [NSB1 nonlinear blindness](https://github.com/Parveen117/Publications/blob/main/papers/nonlinear-spectral-blindness/YANG_MILLS_DOCK.md) | Optical sensing, measurement ambiguity, physical inverse problems | Test independently calibrated complementary readouts and noise; do not infer a full nonlinear physical spectrum from local jets. |
| [R46 resistor ladder](https://github.com/Parveen117/extra-ideas/blob/27bd4a3ea14b915f7ca283bdc90647232c9b226b/02-relational-response/NATIVE_RETURN_PORT_R46.md) | Calibration instrumentation and low-cost device experiment | Freeze two-setting inference, test third setting with calibrated component tolerances. No physical reading reported here. |
| [Madhava–Smriti jet-flow closure](../../../theorum/44_madhava_smriti_bilateral_jet_flow_closure_theorem.md) | Certified approximation, numerical simulation | Compare a declared finite jet plus independently bounded remainder with a conventional interval/Taylor solver; not yet evaluated here. |

The [Specialist deep-reading routes](https://github.com/Parveen117/Publications/blob/main/SPECIALIST_DEEP_READING.md)
have the source-level status of these and other research programmes. The
foundation source revision for this application is
`ecbdc9cb64554911ffc597b42f6a59f1262ace0f`. The models here are declared
finite/archival adapters of those results, using ordinary statistics and Bloch
coordinates. No construction on the unrestricted lambda carrier or universal
physical identification is claimed.

## A. Held-out archived forecasts

| Archive and metric | Selected earlier/comparator | New memory-aware model | Matched conventional estimator | Paired |
| --- | ---: | ---: | ---: | ---: |
| Seattle heavy-rain proxy, Brier | Previous EWMA20 0.080330263 | 0.073817151 | 0.073817151 | 365/365 |
| Seattle, category-aware one-day comparator | 0.074798740 | 0.073817151 | 0.073817151 | 365/365 |
| Germany electricity demand, MAE GWh/day | Weekly seasonal naive 49.234460 | 40.421392 | 40.421392 | 1096/1096 |

The selected weather model improves over the prior EWMA comparator by about
8.11%, and over a strong one-day categorical model by 1.31%. The power model
improves over seasonal naive by 17.90%, but the existing [self-learning result](SELF_LEARNING.md)
(34.62313 frozen) is better. The candidate is a transparent lower-complexity
adapter and a possible new expert to evaluate, not a replacement for that learner.
Both matched estimators tie exactly. Thus the observed gains demonstrate the
value of the declared retained information in these comparisons, not a new
statistical method or superiority to matched conventional methods.

**Timing and coverage.** These are the same source-pinned historical archives
and holdouts already used in previous exploratory research; the data are not
fresh independent evaluation. Weather fits 2012–2013, selects depth on 2014
development, refits fixed depth on 2012–2014 and evaluates 2015. The training tables
for each stage contain only preceding target outcomes; their first three days are
excluded from the conditional-table fits so each context depth has the same
training cohort. Germany selects a deterministic rule using 2013–2014 and
evaluates 2015–2017 with no holdout reselection. All forecasts use only readings
through the preceding day; calendar labels describe archived dates, not
verified publication timestamps. Both files have complete planned test days
and match the earlier independently pinned byte digests. The certificate
contains every model's exact loss numerator, common denominator and hash of
the fully enumerated origin/target/actual/prediction records.

**Weather model:** predict precipitation >=10mm at the next date. The current
precipitation category (dry, nonzero below 10mm, >=10mm) is the visible cut;
the preceding one or two categories are complementary context. Conditional
frequency uses a fixed hierarchical backoff, weight 8 with a beta(1,1)
global prior. No additional weather fields are used. Depth 1 (zero additional
path memory) is included; the 2014 selection chooses depth 2. Conventional
baselines include persistence, trailing means, drift, EWMA, constant and
quarter-conditioned climatology, binary and categorical first-order models.
The same ordered-state backoff written conventionally equals the candidate at
each prediction. The data do not imply the linear MR-02 theorem selects the
true weather distribution.

**Power model:** for target day t let x=(y[t-7], y[t-1], y[t-8]).
The visible weekly anchor is E(x)=x1; the unbounded declared prediction target
is Pi(x)=x1+x2-x3. The kernel direction (0,1,0) is invisible to E and changes
Pi. The rank increment rank([E;Pi])-rank(E)=1; MR-02 supplies a minimum of one
scalar complementary channel x2-x3 for this specified linear target. Setting
the residue to zero specializes to seasonal naive; applying clipping after
reconstruction preserves that bounded specialization. The test selects the
one-day residual from a fixed bank including zero and 3/7/14-day averaged
weekly differences. This is ordinary additive seasonal correction in a cut
representation. It proves target reconstruction on this linear carrier,
not that the predictor is unbiased or optimal for actual electricity demand.

## B. Quantum circuit recognition: exact ideal finite carrier

Take the specified Bloch-coordinate carrier x=(X,Y,Z), visible E=(0,0,1),
and admitted signed-permutation actions H:(X,Y,Z)->(Z,-Y,X),
S:(X,Y,Z)->(-Y,X,Z). This is a conventional qubit representation.
The MR-04 closure of the row span under right action is:

| Allowed actions | Completed rank | Extra memory beyond Z | Exact word/state controls |
| --- | ---: | ---: | ---: |
| H only | 2 (Z,X) | 1 | 35 |
| H and S | 3 (Z,X,-Y) | 2 | 217 |

The invariant row-space calculation proves minimality on the declared entire
linear carrier, not only the seven finite test states. The reduced updates are
checked against full conventional Bloch rotation on all words through length
4 and those states. No advantage over full simulation is claimed; H-only
compression is task-specific and H/S needs all three directions.

Opposite X phases have identical Z=0, then H makes Z=+1 or -1. For input
Z=1, H followed by H yields Z=1 even though each recognized Z-to-Z corner
is zero. The complementary seam product supplies exactly 1, verifying the
RSC recognized-composition identity on this declared example. This is how
omitted information can cause an incorrect verification despite equal earlier
readings. A phase-sensitive quantum experiment requires separate identically
prepared copies, shot-uncertainty accounting and hardware calibration; a
simulation certificate is not a QPU measurement.

## Reproduce

Python 3.12.16, standard library only. Acquire the two original archive bytes
via their pinned mirrors in the existing [initial manifest](manifest.json)
and [learning manifest](learning_manifest.json). Store as weather.csv and
power.csv in an authorized local directory; raw data are not redistributed
here. From this directory in the repository:

```sh
DISCOVERY_DATA=/absolute/path/to/pilot-data python3.12 -B -m unittest -v test_discovery_memory
python3.12 -B discovery_memory.py verify --data /absolute/path/to/pilot-data --certificate DISCOVERY_MEMORY_CERTIFICATE.json
```

Without DISCOVERY_DATA, the archive controls are explicitly skipped and the
quantum controls can run offline. [Source](discovery_memory.py) · [tests](test_discovery_memory.py)
· [exact replay certificate](DISCOVERY_MEMORY_CERTIFICATE.json).

Local result: all eight focused controls pass using the two pinned archives,
including changed bytes rejection, suffix perturbation, development-only
selection, cohort reconciliation, matched conventional equality, power
minimality/zero case, quantum closure, and changed-certificate detection.
Read-only verification recomputes the entire certificate. The original
global applications replay also passed 15 challenges/30 examples/90
transitions with digest
`76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5`
(portable equation replay, not external measurement).

## Promotion gate

Evaluate this retained-residue grid expert and the ordered rain-context expert
against the existing adaptive learners on newly enrolled, untouched regional
cohorts with fixed models and baseline selection; match feature access,
coverage, computation budget, and independent outcomes. Report both failures
and wins. Repeat the quantum phase test with registered shot budgets and raw
hardware records. Keep the application adapters bounded; do not alter
production commitments, the native calculus or frozen evidence merely to
promote a benchmark.
