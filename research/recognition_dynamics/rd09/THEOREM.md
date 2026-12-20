# RD-09 — Self-learning observers: target-first calibration and the price of universal prediction

20 December 2026. Continuation of [RD-08](../rd08/THEOREM.md) at
`e75014c93a502fdac59b42f70cacb94ae4c72289`.

## 0. Admission and lineage

Use the restricted Lambda-word carrier from [RD-07](../rd07/THEOREM.md)
and RD08: source, initial source-world, complementary channels, endpoint
and ordered operator/readout Smriti. Each admitted calibration or target
experiment lifts by retaining the source and original state and appending
actual experiment/readout and endpoint. Endpoint specialization pi0
commutes with lawful lifted actions and words. Only admitted readings,
probe preparations and labels are accessible to the observer. Unknown
law is persistent across the specified reference and target experiments.
Independent known preparations or reset/access are required where stated.
This is a declared finite-dimensional local adapter, not the full
primitive Lambda compass or derivation of a physical clock.

RD08's unknown-gain gauge shows that a successful constructed cut does
not identify its interaction law. Unknown G here is a declared linear
interaction chart after an interface such as an effective synthesized
readout. Neither G nor reference preparation is inferred from spectra.
Distinguish full law identification, prediction of a particular law
response, unknown-state recovery, safe next-action selection, and
revision of the source/model class. Training or coherence inside a
misspecified class cannot certify the truth of the external world.

Lineage includes linear identifiability and LP duality/optimal recovery,
and set-membership estimation (e.g. Piet-Lahanier & Walter, 1990,
[Exact recursive characterization of feasible parameter sets](https://doi.org/10.1016/0378-4754(90)90005-4)).
These are established methods. The scoped extension assembles target-first
calibration, exact source gauges, effort/error laws from RD08, noisy
state feasibility and safe-action conflicts. [RD06](../rd06/THEOREM.md)
static planning, RD07/RD08 remain frozen. No general priority claim.

## SL1 — Target-first calibration of an unknown linear law

V=R^d, Y=R^m, unknown linear G:V->Y of known rank r. Read known reference
preparations h_i exactly obtaining Gh_i, defining consistent restriction
L=G|U on U=span{h_i}, s=dim U, r0=rank L. At least one rank-r extension
exists, so r0<=r<=min(m,r0+d-s). For unknown x we read y=Gx under the
SAME persistent G. No bound/distribution assumed for x.

If x lies in U, precisely Lx=y is necessary and sufficient. If x
outside U, put r1=dim span(L(U),y). Such x is compatible iff

    r1 <= r <= min(m, r1+d-s-1).                          (1)

Proof: extend L to U+span{x} by x|->y, obtaining rank r1 there; rank
can grow by at most one per unused basis direction. If (1) holds,
extend with r-r1 independent image vectors outside the image and
map the remaining unused basis vectors to zero. This works for
EVERY x outside U. Thus the exact candidate set for x is the
affine fibre of L inside U, union all V\U when s<d and (1) holds.
If empty, model mismatch; if outside states are feasible no nonzero
linear target can be constant on the open nonempty V\U. Otherwise
on a nonempty inside fibre it is constant iff it kills ker(L:U->Y).
Target identifiability and law identifiability differ.

### SL1b — Invertible case and worst-case adaptive anchor depth

For m=d, r=d, L is injective. If y in L(U), uniquely recover
x=L^-1 y in U; outside extension violates (1). Otherwise all
x outside U are compatible by (1), even with invertibility.
For invertible S fixing each anchor, (G,x) and (G S^-1,Sx)
give identical exact reference and target records. This gauge
exposes why an insufficiently calibrated inverse can be unsound.

Full law requires d independent anchors, but particular targets
may be learned earlier. Even adaptive reference choices need d
independent anchors in worst case for any fixed nonzero linear
target with unconstrained unknown invertible G,x. Fix nonzero
target reading y. At each novel reference before dimension d,
adversarially extend the injective partial map with an independent
image keeping y outside their span; possible until rank d.
Dependent references get forced responses. Every finite partial
transcript extends to a persistent invertible law and compatible
state; by (1) all outside states remain possible and any nonzero
linear target varies. At d, full calibration suffices. This is
a full-vector exact model, not a lower bound with structural priors.

## SL2 — Sharp prediction of one requested law response

DIFFERENT model: G:R^d->R^m arbitrary linear, no rank/norm prior.
For known anchors h_j observe b_j=G h_j+e_j, each independent
deterministic error ||e_j||_2<=eta (eta>=0). Fixed nonzero output
covector q (as column), known input direction v. Target is q^T G v,
NOT unknown-state recovery. Let H have columns h_j.

If v outside im H, error unbounded even at eta=0: choose z with
H^T z=0,z^T v!=0; add arbitrary multiples of q z^T to law,
preserving entire anchor packet but changing target. For v in
im H the exact minimax absolute error is

    R(H,v,q)=eta ||q||_2 min_(H a=v) ||a||_1.              (2)

Proof upper: estimator sum_j a_j q^T b_j using any H a=v.
Triangle inequality bounds error by eta||q|| ||a||_1.
Minimum attained on feasible affine space by compact l1 sublevel.
LP duality gives min||a||_1=max_{||H^T z||_infty<=1} z^T v,
finite optimum attained when feasible. Laws
G_±=±eta (q/||q||) z^T have ||G_± h_j||<=eta and permit identical
all-zero records. Targets ±eta||q|| z^T v yield lower bound half
their separation. For eta=0 and v in span exact error zero.
This is an unrestricted source model, deterministic bounded errors,
not an iid noise or least-squares optimality claim.

For fixed known target, adaptive calibration cannot improve
the optimal worst-case error over the best fixed bank when
bank feasibility/budget is independent of observations and all
G above allowed. Follow all-zero transcript (possible for G=0)
of any deterministic budgeted policy. Its realized bank admits
the same pair of indistinguishable laws used in (2): they really
follow that path, forcing its bound, at least the infimum over
feasible fixed banks. Fixed banks achieve their own bound.
If path lacks v in span, worst error unbounded. Thus optimal
infima agree for this target and resource model, not nonlinear
joint law/state prediction, Bayesian objectives or stochastic
seed-averaged policies.

### SL2b — Sharp effort/error law from GC2

Assume any probe h in R^d is actually executable by RD08 closed
two-shear protocol with minimum effort 4 sqrt(p_A p_B ||h||_2),
p_A,p_B>0. This declares arbitrary unit input directions with the
same calibration. Noise eta bounds the resulting law response
(e.g. twice the raw scalar read error for two paired readings);
no fixed pulse charges. Total effort <=E>0.
For any H a=v, ||v||<=max_j ||h_j|| ||a||_1.
Each probe has norm <=E²/(16 p_A p_B). By (2) the exact optimum is

    R_target(E)=16 p_A p_B eta ||q|| ||v|| / E².           (3)

For v!=0 choose a single maximal aligned probe, coefficient
||v||/||h|| and output projection q; for v=0 no observation needed.
For adaptive design use the same zero-transcript lower bound.
Control caps, varying noise with amplitude or fixed charges can
change this law. It is not a physical energy law.

### SL2c — Exact universal calibration price with at most d probes

Now future v is ANY unit direction, chosen AFTER calibration, fixed
q, desired uniform scalar prediction for all such directions. At most
d probes permitted. A finite guarantee needs d independent anchors.
Square invertible H then has exact worst-direction error
eta||q|| ||H^-1||_(2->1) by (2).
The identity

    ||H^-1||_(2->1) = max_{s in {±1}^d} ||H^-T s||_2

follows from maximizing the sign formula of l1 norm over unit v.
Averaging the squared norms over sign vectors gives ||H^-1||_F²;
the maximum is at least the mean. Row j of H^-1 has dot product
one with h_j, so its norm >=1/||h_j||. Thus the squared worst norm
is at least sum_j 1/||h_j||².
With t_j=sqrt(||h_j||)>0, cost implies sum t_j<=E/(4 sqrt(p_A p_B)).
Jensen for t^-4 yields sum t_j^-4>=d^5 (4 sqrt(p_A p_B)/E)^4.
Orthogonal equal-length anchors ||h_j||=(E/(4d sqrt(p_A p_B)))²
attain all bounds. Consequently

    R_all(E)=16 p_A p_B eta ||q|| d^(5/2)/E².              (4)

The zero-transcript lower argument also works for adaptive
calibration before v chosen: choose worst direction for that
path's bank, use its dual witness and permit the same path.
The ratio d^(5/2) against one KNOWN unit direction is for
AT MOST d probes, per-response hard noise, arbitrary G,
specified effort and future arbitrary unit direction. If eta=0,
both errors are zero; interpret coefficient ratio only for
positive noise. No claim for redundant designs, stochastic
noise, full unknown-state recovery or physical/LLM complexity.

## SL3 — Exact noise-feasible target set for calibrated unknown state

Return now to square invertible unknown interaction G, known invertible
reference matrix H0 (columns an anchor basis), unknown x, observed
calibration matrix B=G H0+E, observed target y=G x+e.
Declare one spectral-norm error bound ||E||_op<=delta and separate
Euclidean vector bound ||e||<=eta. They are a different access/noise
model from SL2's per-column error. Assume B invertible and
0<=delta<sigma_min(B), so all admissible B-E are invertible.
Put c=H0^-1 x, the anchor coordinates. Then the EXACT feasible set is

    F={ c : ||y-Bc|| <= eta + delta ||c|| }.                (5)

Necessity by y-Bc=e-Ec. Sufficiency: write residual r=y-Bc
as e+z with ||e||<=eta, ||z||<=delta||c|| (split its magnitude
along r, including r=0). If c!=0 set E=-z c^T/||c||²; rank
one with operator norm ||z||/||c||<=delta. Then Ec=-z, so
G=(B-E) H0^-1 is invertible and realizes both packets with
allowed errors. If c=0 feasibility requires ||y||<=eta,
choose E=0,e=y. This proves no convexity/ellipsoid approximation
is being substituted for actual compatibility. The feasible set
is generally specified by this norm inequality; no assertion
that it is convex for every eta>0.

If eta=0 (exact target packet, uncertain calibrated law), square
(5). D=B^T B-delta² I positive definite. Complete the square:

    c0=D^-1 B^T y,
    r2=y^T B D^-1 B^T y - ||y||² >=0,
    F={c:(c-c0)^T D (c-c0)<=r2}.                         (6)

Nonnegativity follows e.g. from c=B^-1 y being feasible.
For any physical scalar target l^T x use a=H0^T l; exact range is

    [a^T c0 - sqrt(r2 a^T D^-1 a),
     a^T c0 + sqrt(r2 a^T D^-1 a)].                       (7)

Cauchy-Schwarz in positive D metric gives bound and equality at
the two corresponding normalized ±D^-1 a directions (degenerate
cases radius=0 trivial). Both extrema genuinely occur for an
admissible G by sufficiency of (5); this is not an error ellipse
under a Gaussian prior. Minimax absolute estimate at the fixed
packet is its interval midpoint. For eta>0 take union of the
sets for exact y' with ||y'-y||<=eta; (5) describes that union.
A sufficient estimate bound with chat=B^-1 y is
||c-chat|| <= (eta+delta||chat||)/(sigma_min(B)-delta).
Derivation: (B-E)(c-chat)= -e+E chat and its inverse norm is
<=1/(sigma_min(B)-delta). This bound is not asserted sharp
except in special cases. If delta>=sigma_min(B), no unconditional
invertibility certificate from these data; no division by zero or
automatic answer. The law/anchor and norm assumptions are external
measurement commitments.

## SL4 — Learning enough of a law to choose a safe next cut

In a finite persistent candidate-world set, each x (one source-law
and possible target state) has a declared nonempty set A(x) of
acceptable next interventions from finite catalogue. Recognition
of a safe action at posterior S is equivalent to intersection
over x in S of A(x) being nonempty; choose only from that intersection.
Missing or empty posterior means refusal/mismatch, not success.
Different source laws may recommend different allowed sets.
Pairwise common choices are insufficient: A1={a,b}, A2={b,c},
A3={a,c} share a choice in every pair but none across all three.
Call an inclusion-minimal nonempty subset H with empty common
action intersection an obstruction hyperedge. If the catalogue
has m actions, |H|<=m: for each catalogue action choose one
world excluding it; these worlds already have empty intersection,
and minimality gives the bound. This is the set-valued extension
of single-label cross-target pairs in RD06.

For a static bank of independent per-query adversarial feasible
reply sets I_q(x), a selected bank guarantees a safe action iff
for each obstruction hyperedge H some selected query q satisfies

    intersection_(x in H) I_q(x) = empty.                 (8)

Proof necessity: if no selected query has empty intersection over
this H, choose independently a common reply to each query; the
whole unsafe H remains feasible. Sufficiency: every unsafe posterior
contains a minimal obstruction H, which (8) eliminates for at least
one selected query. Weighted minimum fixed bank is exactly a cover
of obstruction hyperedges by such elimination sets. Independent
per-query errors, static law-worlds and retained actual records
are load-bearing; correlated reply laws require joint packets.
Adaptive strict-subset minimax and hard-budget guarantee recursion
of RD06 use the safe-intersection predicate as terminal condition
in place of single target agreement. When actions change world
states irreversibly use RD07's transported belief construction,
not the static cover theorem. Safety here means admissibility
under all retained laws, not actual physical safety or proof
of a new law. Misspecification can still give confidently unsafe
external decisions.

## SL5 — Exact finite unknown-source controls and matched calibration

See [finite controls](finite_controls.py), [frozen result](finite_result.json).
The 16-world example has a persistent law (g0,g1) in {±1}², unknown
selector s in {0,1}, target x in {±1}, observable p=g_s x.
Queries read s,p at cost 1 each, known reference calibrations g0,g1
at cost 2 each. All target values require p and matching gain:
with s fixed omitting p permits flipping x; omitting matching gain
permits flipping both. A cost<=3 path without selector that reads
p and one gain also leaves the other channel possible with a
suitably chosen free gain. Target-aware policy cost4 reads s,p
and matching gain. A fixed bank must read both gains to handle
both selectors and read s,p (otherwise opposite-gain laws and
opposite targets can agree); cost6. Full-law-before-answer
and joint law/target require both calibrations, cost6.
Greedy target-pair chooses optimally here, a deliberate baseline.
Each single initial exact-center query is statistically independent
of uniform target sign; joint calibration is needed. At independent
error eta=1/2, same g=(+1,-1), opposite x and respective
s=0,1 yield common selector reading 1/2 and same p; no bank
distinguishes. For eta<1/2 all discrete labels separated by
intervals. This is a finite constructed law family, not population
accuracy. Truncated law and reference-target sign mismatch witnesses
test false certainty. Safe-action hyperedge sweep independently
compares fixed bank against full posterior enumeration.

[Separate synthetic calibration experiment](learned/README.md)
adds source offsets, held target values, all feasible interval
branches and learned/calibrated conventional LS comparators under
matched readings, budgets and source families, including
misspecification controls. See frozen protocol/result; no real
field, neural mechanism or natural-language data claimed.

## Evidence and boundary

Written proofs concern declared finite-dimensional charts, persistent
source and stated noise/cost/access contracts. [Exact linear/robust
controls](verify.py), [result](result.json) test their finite witnesses;
the finite law/safe-action controls and separate synthetic calibration
experiment have separate runners and frozen results. The mathematical
feasibility and resource statements do not derive primitive source
laws from arbitrary data, establish a universal learning principle,
provide physical actuator access, or explain unobserved GPT/Claude
internal circuits. Missing source class, chosen metrics, independent
calibration and model validity remain explicit obligations.
