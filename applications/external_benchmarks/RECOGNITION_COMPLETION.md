# Recognition Completion — from a point reading to a target-preserving relation

The active question is not whether coordinates, traditional computation or
quantum mechanics should be discarded. It is whether an available reading
preserves the distinctions that matter to the declared target. A correct
number can be insufficient; equal present readings need not mean equal future
responses. This is an operational extension of the framework's existing
[MR-04 Future-Complete Linear Recognition](../../theorum/morphic_recognition/04_future_complete_linear_recognition.md)
(source parent `aefd064d423a7d7005bdada948226b89f96ccfae`), not a new claim
of novelty for quotient spaces, observability, experiment design or decision
trees. MR-04 establishes a linear rank theorem; the present adapter instead
uses a declared finite collection of possible worlds and explicit readout costs.

**New: [WG-01 — witness-guided next observation](WITNESS_GUIDED_PLANNING.md)** proves a sufficient condition for selecting a first observation without loss of exact minimax optimality, with a separate matched search certificate (22 December 2026).

## 1. Carrier and distinction criterion

Let X be a finite set of declared candidate states (possible worlds, not an
enumeration of all reality). Each available observation p has a total
deterministic readout E_p: X -> V_p. A target T: X -> Y identifies exactly the
question to resolve. Let A be the subset of observations already obtained,
with readings e, and let X_e be the states compatible with those readings.
The full model retains state identity, all available probes, the target, and
the observation history; the present readout is only its projection. Treat
this as an explicit finite operational adapter, not a construction of the
full native lambda/compass carrier or a new physical law.

Define the observation equivalence relation x ~_S y iff E_p(x)=E_p(y) for
every p in S.

**Proposition (finite target separation).** A decoder of T from the readouts
of S exists on X_e exactly when x ~_S y implies T(x)=T(y) on X_e.

Proof: if the decoder exists, equal inputs give equal outputs. Conversely
assign each observed signature its unique target; the stated property makes
that assignment well-defined. An empty compatible population is handled as
an inconsistent model/readout, never as vacuous certainty. A distinct-target
pair with identical signatures is a directly replayable counterexample.

This is a finite version of the recognition question in MR-04, without claiming
the linear theorem and this discrete model are identical. Retaining the
complete candidate/readout table makes specialization to the present readings
explicit: filtering by observed readings then projecting to T gives the same
possible-target set as projecting the corresponding compatible states. The
operations do not create new physical observations.

## 2. Minimum completion, static and adaptive

For each remaining candidate probe p assign a positive integer cost c_p.
The cost is supplied and may represent abstract query effort; this implementation
does not infer actual dollars, runtime, experimental latency or shot counts.

A static plan selects a set S whose joint signature separates every pair
with different targets. This is a finite weighted pair-separation problem.
Enumerating all subsets returns the smallest cost (or an indistinguishable
pair for the complete catalogue, proving infeasibility).

An adaptive plan chooses the next probe based on earlier observations.
Let C be the currently compatible worlds, P the remaining probes.
If T is constant on nonempty C, the cost is zero. Otherwise for each probe
that nontrivially splits C into outcome groups C_v, compute:

`D(C,P) = min_p [c_p + max_v D(C_v, P \\ {p})]`.

No feasible branch has infinite/undefined cost admitted. A missing separator
returns no plan and an irreducible witness. By induction on the remaining
probe count, every feasible tree has a first probe and one subtree for each
outcome; the formula evaluates its worst branch, and choosing the minimum
attains optimal worst-case cost. A static plan is an admissible adaptive plan
that does not use branching to select its next probe, hence adaptive optimum
cannot exceed static optimum. The verifier separately traverses the chosen
tree, checks static set separation and searches for strictly cheaper
integer-budget policies. These are bounded exact algorithms, not scalable
optimization or evidence-authentication claims.

## 3. Executed exact controls

| Fixture | Point/readout condition | Minimum static cost | Minimum adaptive worst-case cost |
|---|---|---:|---:|
| Synthetic question/evidence review | All four candidates have identical co-occurrence reading | 4 | 3 |
| Quantum distribution | Z readout p(0)=1/2 for either plus or minus | 1 | 1 |
| Quantum Z-only catalogue | Repeating the same Z distribution | impossible | impossible |

In the first fixture, two relevant evidence routes have individual costs 2,
while an initial route-identification query costs 1. The static plan needs
both reviews (cost 4); an adaptive policy identifies the route then requests
only its corresponding review (worst-case cost 3). That is a **25% lower
declared worst-case cost in this constructed example**, not measured speed,
field accuracy or an advantage over an optimized conventional solver.

In the second fixture, use the textbook states
`|+>=(|0>+|1>)/sqrt(2)` and `|->=(|0>-|1>)/sqrt(2)`.
Their computational-basis (Z) distributions are identical. The target is the
probability of the 0 outcome after a Hadamard; it is 1 for plus and 0 for
minus. An X-basis distribution distinguishes them. Repeating ideal Z readings
cannot recover the missing phase distinction. These are exact distribution
signatures of declared state preparations, not single random outcomes, not
simultaneous incompatible measurements of one specimen, and not a quantum
advantage or hardware claim. Experimental estimation would require a separate
confidence/shot-noise contract.

Replay:
```sh
python3.12 recognition_completion.py
python3.12 recognition_completion.py --json
python3.12 -m unittest -v test_recognition_completion
```

Eight controls passed in Python 3.12, including 100 fixed-seed finite model
cross-checks, failure of changed/rehashed certificates, refusal of a valid but
nonminimal policy, irreducible ambiguity, and inconsistent observations.
See recognition_completion_result.json for candidate tables, witness pairs,
minimum plans, input digests and replay records. SHA-256 binds the records;
the independent checker recomputes validity and optimality relative to the
declared table. It does not authenticate the table, quantify missing worlds,
or guarantee source reliability. The finite search is limited to 256 worlds
and 14 probes (worst-case combinatorial).

## 4. What changes in AI and in a calculator?

- In AI, an answer candidate is not a fact merely because it is plausible.
  A relational completion layer identifies distinct targets that survive the
  same evidence and either requests a separating observation, abstains, or
  records unresolved conflict. The four evidence states remain distinct
  from the set of model-compatible worlds. Natural text extraction remains
  a separate empirical problem.
- In the quantum calculator, an exact output probability is not a complete
  state description. The decision target and admissible observables determine
  which phase or correlation must be retained. The same separation contract
  can help choose the next readout. Native calculator arithmetic and standard
  quantum measurement laws remain in place; this layer audits sufficiency.

Conventional solvers, numerical arithmetic, language models and quantum
calculators remain useful engines. The proposed architecture changes the
commitment rule and how a next query is selected. The distinction criterion
is established mathematics; the contribution here is the explicit,
replayable cross-domain adapter and its declared assumptions. A larger
scientific claim must compare against standard active learning,
decision-tree/experimental-design and quantum-state discrimination baselines
on independently specified tasks.

## 5. Shared policy replay on actual NRQC signatures

The [native calculator experiment](https://github.com/Parveen117/quantum-classical-provisional/blob/master/native_relational_qc/RELATIONAL_QUANTUM_CALCULATOR.md)
uses the existing exact calculation backend on eight GHZ relative-phase
hypotheses at widths 2 and 2056, not the toy one-qubit table above. Across
both widths it computes 80 exact expectation values and compares them to
analytic signatures. The archived calculator certificate is replayed in
that repository. This repository's separate `completion_quantum_bridge.py`
authenticates the archive's internal content digest (not its source truth)
and passes the exact archived signatures through the *same* general
completion algorithm used for the synthetic question-review fixture.

For both widths, the generic optimizer returns minimum static cost 2,
optimal worst-case adaptive cost 2 and total 14 conditional ideal query
requests over the equally weighted eight hypotheses, agreeing with the
calculator's specialized policy. A fixed two-query schedule totals 16.
These are finite exact **query-planning counts**, not observed runtime or
physical measurement counts. Actual certificate construction computed all
80 values. No new general ability to simulate arbitrary 2056-qubit states
or quantum speedup follows.

Reproduce against the calculator's archived certificate:
```sh
python3.12 completion_quantum_bridge.py /path/to/quantum-classical-provisional/native_relational_qc/relational_quantum_result.json
python3.12 -m unittest -v test_completion_quantum_bridge
```

The bridge result binds the archive certificate and file SHA-256 and records
both shared policies. Two additional controls verify that altered archives and
a rehashed false minimum fail. The backend proof replay remains a separate
required step and is documented in the calculator repository.
