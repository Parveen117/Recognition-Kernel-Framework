# RD-06 — Cost-aware adaptive recognition, robust coverage frontier and refinement of the cut

20 December 2026. Continuation of [RD-05](../rd05/THEOREM.md) at
`356179f75da4a59b5415dde6415d63be4fda8280`, not a new claim of general
spectral theory or a derivation of proprietary AI. Written scope and
finite exact checks separate.

## 0. Native admission and lineage

Use the declared finite source-world set X. Each world retains its source,
initial state, complementary channels and target tau(x). A cut a has
specified nonempty feasible reading set I_a(x), and positive rational cost
c_a. Here the world itself is STATIC, so querying appends (a,y) to the
ordered Smriti without changing the retained source or underlying state.
The endpoint projection on the underlying state commutes with every
static query update (identity state transition), and a word's retained
candidate set is the intersection of its compatibility conditions. The
admitted target is not the reading and is not learned from a spectrum.
Actions are always available at the same cost; errors may be chosen
adversarially per query within I_a(x), conditional on the SAME actual
world, without further cross-reading restrictions. In examples I_a(x)
is a closed scalar interval h_a(x) ± eta, eta>=0. Source uncertainty
is represented by including distinct persistent worlds, not by changing
a world between queries. Costs are acquisition units, not physical time,
computational FLOPs, or a universal information metric. This is a finite
local recognition adapter, not the completed native Lambda carrier.

RD05 section 6 gives unweighted adaptive depth. MR04 gives the word
recognition quotient; T31 gives target-relative repair rank; RD01 gives
anchored correctness and RD05 gives finite-resolution calibration gates.
These frozen results are not rewritten. The decision-tree and weighted
hitting-set aspects have established lineage; e.g.
[Cicalese, Laber and Saettler, diagnosis determination (2014)](
https://proceedings.mlr.press/v32/cicalese14.html) and
[Golovin et al., equivalence-class edge cutting (2010)](
https://www.cs.cmu.edu/~dgolovin/papers/nips10.pdf). Their expected-cost/
approximation and probabilistic noise settings are not replicated here.
The new scoped continuation in this programme is the exact
worst-case budget/coverage antichain with overlapping response sets,
source-persistent certification, cost-based cut choice and its
greedy/refusal obstructions. Do not assert priority for decision trees,
Bayesian active learning, abstention or set cover.

## 1. Target conflict and the two different observer costs

A nonempty candidate set S⊆X retains precisely all worlds compatible
with available readings. Define its cross-target conflict edges

    P(S) = {{x,x'}⊆S : tau(x)!=tau(x')}.

The target is recognized iff P(S) is empty. For action a and compatible
reply y, successor T=S_{a,y}={x∈S:y∈I_a(x)}. Keep all nonempty feasible
T. A scalar interval family has finitely many distinct successor
subsets; enumerate every interval endpoint (closed intervals) and
one interior point in each consecutive gap. This represents every
possible nonempty subset. There are at most 4|S|-1 representative
readings, with duplicates removed.

### T1 — Fixed cost is a target-pair transversal

For each action a let D_a contain those cross-target pairs with
I_a(x)∩I_a(x') empty. A fixed bank B guarantees exact target
recognition iff union_(a∈B) D_a covers P(S). Necessity: an uncovered
pair has a shared admissible reply for every selected action; choose
these replies independently, so the pair survives. Sufficiency: each
pair differs in at least one selected action and cannot survive.
Thus fixed optimal cost is min sum c_a over all such covers, or
infinity if no cover. Repeating an action adds no guaranteed pair
separation and positive cost, so duplicates can be removed. This
proof needs the declared independent per-reading adversarial errors;
for persistent correlated errors use an augmented source-world
description or joint admissible packet sets instead of independent
single-reading overlaps.

### T2 — Exact minimax adaptive cost

Let V(S)=0 if no target conflict remains. Otherwise

    V(S)=min_{a : S not among successors}
             [c_a + max_{T feasible after a} V(T)],             (1)

with min of empty set infinity. Because X is finite and every retained
action gives only proper subsets, this is an acyclic recursion over
subset cardinality. Induction proves equality to the least
worst-case cost among sound policies guaranteeing target recognition.
A positive-cost action allowing successor S can be omitted: an
adversary leaves all worlds possible; its S branch is a valid
continuation on unchanged information. Reusing a reply as a numerical
label cannot add information about the source under the stated
independent-error model. Omission of self-loop actions for worst-case
optimization follows. Conversely a strict-subset branch policy that
attains (1) achieves the displayed bound. There are <=2^|X| candidate
sets and finite actions; no asymptotic efficiency guarantee beyond
finite computability. All actions as a fixed bank separate iff each
cross-target pair has at least one disjoint action, by T1; accordingly
a finite optimal adaptive guarantee is possible iff this same
condition holds. Adaptivity can change cost but cannot resolve a
permanently overlapping pair in this model.

V(S')<=V(S) for S'⊆S (restrict a valid policy), so only inclusion-maximal
successor sets need appear in the worst-case max in (1).
For any actual world x choose one fixed reply r_a∈I_a(x) per action.
Let D_{a,r_a}(x) contain opposing-target worlds excluding that reply.
On this adversary's path every exact policy must choose actions whose
sets D cover all opposing worlds. Hence

    V(S) >= max_(x, feasible r-pattern)
               min_cover_cost({opposing worlds}, {D_{a,r_a}(x)}).

This gives a checkable lower bound (finite reply patterns via interval
arrangements), not equality. Counterexample: four noiseless unit-cost
bit readings, 16 complete worlds, target (x1 AND x2) OR (x3 AND x4).
Each world's certificate needs at most two bits (both ones in one
pair, or one zero in each pair); nevertheless any policy has worst
cost four. Adversary replies one to first queried variable in a
pair and zero to its second; until all four have been read a pair can
still be all ones. Per-world recognition certificates are therefore
not automatically a cheap adaptive policy.

## 2. Why the next cut cannot be derived just by greedy ambiguity reduction

Let p(S)=|P(S)|. Greedy rule selects a maximizing

    [p(S)-max_T p(T)] / c_a,

ties smaller cost then admitted action index. Only strict actions are
considered. An alternative conventional heuristic replaces p(S) by
|S| (number of candidate worlds). These are reference policies, not
claimed optimal and not identical to Bayesian edge cutting.

Four distinct targets A,B,C,D with binary noiseless (or eta<1/2)
readings Q0=(0,0,1,1), Q1=(1,0,0,0), Q2=(0,0,1,0), costs (2,1,1).
First greedy scores are 5/2, 3, 3. Greedy chooses a singleton then, on
the mixed branch, the other singleton (gain 2/cost1 vs 2/cost2).
Worst cost is 4: both singletons were queried and final B,D separation
requires Q0. (1) instead selects Q0 at cost2 and the appropriate
singleton at cost1, worst cost3. Every fixed bank requires all three,
since each two-action subset leaves a cross-target pair. Cost 3 is
minimal: the only <=2 cost paths either Q0 alone or both singleton
queries, and some pair remains. The difference is a concrete
myopic-policy counterexample, not a new impossibility for all greedy
approximation methods.

### T3 — Quotient invariance and multiplicity trap

In the admitted static world model, define duplicates x~x' when they
have identical target and identical I_a for every action. Every
possible transcript retains or removes an entire equivalence class
together (assuming the initial set contains it). Collapse each such
class to a single candidate, with aggregated weight if coverage
weights are used. Sound outputs, feasible transcripts, fixed/adaptive
worst-case cost and achievable guarantee sets on classes (with
aggregate weights) are invariant: restrict or lift every policy along
the identical feasible transcript tree. This is not permission to
discard a source label merely because present readings coincide;
sources with any differing admitted response or target remain separate.
If dynamics change state under actions, equivalence must be stable
under all admitted continuations, not merely current readings.

With costs all1 in the above four-world example, optimal cost2.
Replace A by M duplicate copies (M>=4). Exact cost remains2. Raw
pair-count greedy Q0 gain 2M+3, Q1 gain 3M, Q2 gain M+2
(all same costs), so Q1 now wins (M>3), worst cost3. Thus cardinality
of unquotiented conflicting world-pairs is not an invariant criterion
for intelligence. Quotient first or explicitly choose justified
world weights. Quotienting by target alone would be unsound, as
different source-worlds with that target can have different future
responses.

## 3. Refusal is a recognition outcome, not a fabricated answer

Only emit a point target on a nonempty homogeneous candidate set.
If still mixed, output the certified feasible target set or refuse a
point answer. For a live reading compatible with no admitted world,
refuse as model mismatch; cannot infer the actual absent world.
This does NOT guarantee out-of-model detection: an absent world may
produce a perfectly compatible transcript of the wrong target.

A **uniform refusal penalty** lambda>0 in minimax cost is degenerate:
minimize worst path sum of costs plus lambda if it refuses. On a mixed
set, immediate refusal costs lambda. A policy querying and refusing
on any path incurs strictly more than lambda on that path. A policy
never refusing has cost at least V(S). Consequently exact value on a
mixed set is min(lambda,V(S)); on homogeneous sets it is zero.
Uniform worst-case refusal cost does not incentivize partial querying.
One can choose ambiguity-dependent terminal loss (a separately
declared objective) or use the following hard-budget coverage criterion
instead of confusing the two.

## 4. T4 — Robust budget/coverage antichain with overlapping replies

Declare a hard pathwise budget B>=0, world importance weights >=0
(optional; a declared objective not statistical frequencies), and
require soundness for EVERY admitted world. The policy must stop
within budget, emitting only when homogeneous or refusing.
For one policy let G⊆S be worlds for which EVERY admissible reply
sequence (persistent actual world) leads to a certified target,
rather than refusal. Worlds in S\G may be solved on some replies;
they are not counted as guaranteed.

Let F_B(S) be the family of inclusion-maximal achievable guaranteed
world subsets. Base: if homogeneous, F={S}; otherwise immediate
refusal provides empty. For each strict action a of cost c_a<=B,
choose ONE branch policy per distinct feasible successor T, with
G_T∈F_(B-c_a)(T). Form

    G = S \ union_{T feasible} (T \ G_T).                 (2)

Collect these G and the empty set, then discard any strict subset
of another retained G. This is the exact Pareto frontier by set
inclusion. For proof take any policy's first action. For a world x,
a reply compatible with x can produce each T containing x. It is
guaranteed only if x is guaranteed by EVERY such branch policy.
This is exactly (2). Conversely choose branch policies realizing the
chosen G_T and combine them; their success set obeys (2).
Because increasing G_T by inclusion can only increase the parent's
G, nonmaximal child sets cannot improve the frontier, even if weights
later change. Positive cost and strict subset make recursion finite.
An action with a feasible S outcome is dominated: the G of that
policy is a subset of the guaranteed-world set of its S branch,
which can be executed directly at lower cost and no less guarantee.
Hence omitting such actions preserves the entire inclusion frontier,
not merely the optimal scalar weighted sum. Multiple replies yielding
the same T may be handled by a common continuation: intersection
over their guaranteed sets cannot improve over selecting any one.
All budgets here are fixed rational values and all costs positive,
so remaining reachable budgets are finite; a static useful query
also strictly decreases the candidate count.

For nonnegative weights w_x, max_(G∈F_B(S)) sum_{x∈G} w_x is the
maximum weight provably covered by a sound hard-budget policy;
a selected maximizer is realized by its recorded branch policies.
When weights represent a specified world distribution, it is a
lower bound (indeed worst-case coverage per-world for independent
reply adversaries) on probability of sound recognition over that
distribution. No distribution is inferred by this theorem.

**Why simple child coverage sums are wrong.** Three distinct worlds
A,B,C with one available reading (0,4/5,3) and eta=1/2. A and B
overlap on [3/10,1/2], each also has singleton replies. C is isolated.
Budget one action: emit on singleton branches, refuse on the
overlap. Even though A and B both have individually resolving replies,
only C is guaranteed. Formula (2) removes A and B using their
shared failing branch, rather than counting them from singleton
branches. A or B cannot be declared covered by a greedy average of
favorable replies. Under completely unknown source/noise there is
no distribution-free OOD guarantee, separate from coverage within S.

For the weighted four-world greedy trap above and unit world weights,
budgets 0,1,2,3 permit optimum guaranteed counts 0,1,2,4 respectively.
The budget of 2 permits recognition of A and C on singleton
branches; B,D require refusal. Budget of 3 suffices for all four.
This illustrates genuine partial acquisition and selective
recognition even though the uniform minimax refusal penalty in
section 3 prefers immediate refusal or full success.

## 5. Scope of experiments

Finite exact enumeration of binary tables, cost triples and two
target maps; overlapping noisy interval and persistent calibration
fixtures; antichain recurrence checked against explicitly enumerated
unpruned policy-success sets for small instances; learned sensor
table experiment separately scoped. These are tests of declared
finite models. No source-world assumption, cost, or admissible
operator is inferred for GPT or Claude. No general theorem of
intelligence, proof assistant, external peer review, actual field
measurement or production deployment.
