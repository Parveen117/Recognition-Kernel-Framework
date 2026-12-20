# Model challenge: the same answer can belong to a different world

**A model can calculate its answer exactly and still describe the wrong
system.** The new model-challenge adapter does not equate a singleton under
the nominal model with proof that the model itself is adequate. It retains
explicit competing models, requests a separating observation where feasible,
and otherwise withholds commitment. This is the next gate in
[Relational Computing](RELATIONAL_COMPUTING.md).

## Exact counterexample and limit

Let M be the nominal candidate set and A the declared alternative candidate
set, disjoint as labeled hypotheses. A readout map E sends each candidate to
its observation signature. If there exist x in M and y in A with E(x)=E(y),
then no deterministic decoder on that signature can return the correct
membership label on both; the identical input would have to yield two
different output labels. Randomized decoding cannot guarantee correctness
on both either. This is the finite separation criterion already developed
in [Recognition Completion](RECOGNITION_COMPLETION.md), now applied to the
membership target rather than a target defined exclusively inside M.
It is not a novel impossibility theorem. If an extra declared observation
separates the alternatives, it can repair that finite ambiguity; if all probes
collide, the controller must keep an irreducible witness. This does not
construct the full native lambda/compass carrier or establish adequacy
against unenumerated models.

The quantum calculator independently verified the following exact ideal
distributed expectation signatures (at widths 2 and 2056):

| Declared preparation | All-X | Y on first site, X elsewhere | Endpoint ZZ |
| --- | ---: | ---: | ---: |
| GHZ+ | 1 | 0 | 1 |
| Product of plus states | 1 | 0 | 0 |

The all-X and YX readings give the same confident answer if the system
assumes the eight-phase GHZ family; the outside product preparation is
indistinguishable using those two readings. Endpoint ZZ distinguishes the
two specified preparations. This is separate from claims of entanglement
certification for arbitrary states. These are distribution expectations,
not individual shots, real hardware results or general state tomography.
See [native exact replay](https://github.com/Parveen117/quantum-classical-provisional/blob/master/native_relational_qc/model_adequacy_native.py).

Run from the repository root:

```sh
python3.12 applications/external_benchmarks/model_adequacy_challenge.py
python3.12 applications/external_benchmarks/model_adequacy_challenge.py --verify applications/external_benchmarks/model_adequacy_challenge_result.json
```

The demonstration first gives the nominal model answer but explicitly
withholds a scoped commitment. It requests ZZ; if ZZ=0 the nominal model
is rejected, if ZZ=1 the **declared alternative** is excluded. The controller
does not claim all possible alternatives were excluded. Six local controls
test an unresolved model collision, separating observation, irreducible
counterexample, out-of-catalogue reading and a rehashed false commitment.

## Noisy simulated quantum measurement validation

[Independent validation-copy experiment](https://github.com/Parveen117/quantum-classical-provisional/blob/master/native_relational_qc/model_adequacy_quantum_methodology.md)
uses fresh seeded ideal draws from native exact expectation signatures,
with a separate discovery sample and a predeclared equivalence-tolerance
test on independent confirmation copies. It compares the prior no-validation
policy to relational and conventional policies using the same validation gate.

Across 2,048 off-grid midpoint phase and 2,048 dephased trials (4,096
materially out-of-model simulated cases), the relational no-validation
policy falsely admitted 2,035 + 1,588 = 3,623. With independent confirmation
it admitted 1 + 0 = 1. The conventional balanced discovery with the same
gate also admitted one in these two populations. In-family confirmation
admitted 2,521/4,096, all correct in this sample, versus 4,085 correct
without confirmation; abstentions and confirmation costs are not removed.
The gate uses tolerance of 1/8 in probability coordinates and conditional
tail bounds; it is not exact model membership. The near-grid control still
admitted 872/2,048. No physical hardware result, unique performance advantage
or universal out-of-distribution guarantee is claimed.

## Real-data model mismatch

[Optical digits class-holdout experiment](model_adequacy_real_digits.md):
1,797 held-out-class samples are used once each across five predetermined
held-pair splits. The class-conditioned support-set gate commits on 159
(8.85%) of the outside-class samples, versus 570 (31.72%) for calibrated
logistic confidence. However the conventional global nearest-distance
gate commits on just 53 (2.95%) and admits more in-domain samples. Conventional
model-adequacy checks remain strong comparators. This benchmark demonstrates
the importance of accepting or refusing the model, not a unique learning
algorithm or universal reliability. This is empirical and separate from
the exact finite impossibility witness.

## Boundary

The contribution is a direct, testable integration: distinguish answer
verification, finite model discrimination and statistical model-validation
evidence. The exact collision is certified; model adequacy against arbitrary
unmodeled states is still open. Independent confirmation can dramatically
change a false-admission rate in a declared experiment but costs observations
and coverage. A future independent, blinded validation on natural questions
and physical measurements remains necessary.
