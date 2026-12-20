# RD-09 calibration experiment: declared protocol

This is a deterministic synthetic calibration exercise, not training a neural
network, measuring a physical sensor, or testing GPT/Claude. It investigates
target-relative source-law learning under a *declared finite law class*.

A persistent sensor has unknown gain g in {-2,-1,1,2} and nuisance offset h
in {-2,-1,0,1,2}. The unknown held target w belongs to {-2,-1,1,2}; report
only sign(w). In a held interaction the readout center is g*w+h (the
declared nuisance input equals one). An independently executable reference
probe observes one of g, h, g+h, g-h, each at unit acquisition cost; these
are known reference stimuli, never the hidden held target. The source
(g,h) persists between calibration and held read, and the reference
commands are assumed to be safe, reproducible and separately admitted.
Each scalar reading has independent adversarial absolute error at most eta.
Primary eta=1/5. Held input is not given to the observer; enumerate all
80 in-family source/target worlds, separately from reference preparations.

The held read is acquired before the calibration choice and treated as
free common information for all methods; compare **additional** reference
reading cost. Exact interval filtering uses every feasible source/target
world, including gain sign. At each posterior, if all targets agree,
emit; otherwise choose one reference using the maximum count of worlds
that would be recognized for *every* admissible response to that reference.
For budget 1 this maximizes guaranteed conditional population coverage on
the finite unweighted admitted set (not an assumed posterior probability).
Ties: lower worst-case remaining cross-target pair count, then smaller
fixed query index g,h,g+h,g-h. A separate greedy comparator selects by
minimum worst-case remaining cross-target pair count, then index.
The exact best nonadaptive one-query baseline maximizes globally
guaranteed coverage over all 80 worlds, using the same safe decision
rule and globally known model; ties by index. Enumerate all six fixed
two-query banks to establish minimal full-coverage fixed cost, if possible
and a best bank even otherwise (maximize guaranteed coverage, then order).
For this exact comparison enumerate every distinct posterior over all
real bounded reply values by closed interval endpoints and adjacent
midpoints. It quantifies adversarial coverage in the declared class, not
field performance.

Separately report finite held trials for **all** 80 worlds crossed with
each boundary/center error choice {-eta,0,+eta} for the held read and
each reference. Match calibration choice and cost for the exact gate
and a conventional minimum-norm least-squares source estimator: solve
reference rows [1,0],[0,1],[1,1],[1,-1] against the observed responses
(using the Moore-Penrose minimum norm for a single row, inverse of the
two-row system for two distinct rows). Infer w=(held-h_hat)/g_hat,
report sign or refuse if zero gain/zero inferred numerator. The LS
baseline is a point estimator, not endowed with a guarantee. Count each
method's correct, wrong, and refused trials; do not mix 720 one-query
trials with 2160 two-query trials as a pooled statistical sample.
Include LS using the same adaptive and same optimal fixed actions
alongside the exact posterior. This distinguishes action choice from
safe commitment. Also report how often the source law is uniquely
identified versus target agreement with multiple source laws, and the
adaptive query-choice histogram. No threshold tuning or data-dependent removal.

Negative controls, with all listed cases retained:
1. actual and declared eta=3/5 (larger, overlapping response intervals);
   repeat exact adaptive and fixed one-query guaranteed-coverage
   analysis and boundary/center trials.
2. actual eta=3/5 but the primary declared eta=1/5 gate and policy fixed
   (understated errors; held/calibration trials).
3. primary eta=1/5, actual g in {-3,3}, all five h and four w
   (out-of-class gains; declared catalogue unchanged).
4. primary eta=1/5, actual held response g*w+h+w^2 but all calibration
   references still use the nominal linear law (unmodeled held
   interaction; catalogue unchanged).

These exact finite tables and rational checks are a reproducible test of
persistent-source calibration and target-aware observation under declared
access; no claim of learning arbitrary continuous laws, robustness to
misspecification, real calibration transfer, LLM mechanism or general
algorithmic dominance. A catalogue may omit the true source even when
the observer's transcript is consistent.
