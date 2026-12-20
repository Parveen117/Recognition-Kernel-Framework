# RD-05 — Target-relative recognition radius, nuisance leakage and adaptive cut completion

20 December 2026. Written proofs under declared hypotheses, exact finite
controls separately. Continuation of [RD-04](../rd04/README.md) at
`049b6c337c15e01aa9b8b45f758ece33959a218f`, [RD-03](../rd03/README.md)
and the already certified source results, not a replacement spectral theorem.

## 0. Source and native admission

- [MR04 future-complete linear Recognition and minimum Smriti](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorum/morphic_recognition/04_future_complete_linear_recognition.md):
  finite word-span closure and distinguishing continuations for a declared
  linear alphabet. Its exact recognition quotient is a predecessor, not
  a stability certificate for moving operators.
- [T31 target-relative observer repair](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorum/31_cut_variational_minimal_observer_theorem.md)
  section 7: exact rank of repair on the target-relevant blind space.
- [T42 cut-graded Lambda tower](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorum/42_cut_graded_lambda_jacobian_tower_theorem.md)
  sections 7–8: nested tower observations and rank-change cuts.
- [NSB1](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/nonlinear-spectral-blindness/NSB1_NONLINEAR_SPECTRAL_BLINDNESS.md):
  finite origin-jet characteristic spectra and marker recovery; see its
  Spectral I/II source audit. RD04 extended the specific analytic sign-pair
  law and its fragility under odd leakage.

Common observability, pseudoinverse, low-rank perturbation and decision-tree
methods have established literature, e.g. [functional observability in
networks](https://arxiv.org/abs/2201.07256) and
[Eckart–Young low-rank approximation](https://doi.org/10.1007/BF02288367).
No priority claim for these notions. The contribution here is the exact
admitted-cut stability radius comparison, isospectral all-depth destruction
of a chosen target, finite-resolution and calibration distinction, the
metric increment extension and a finite adaptive cut continuation.

For this stage admit a finite real coefficient/word chart X with already
declared positive Euclidean pairing in its observation coordinates; do not
claim its metric is forced by all native systems. A world retains source
theta, initial x, ordered word, current x_w and relevant target L(x).
Appending a typed action retains the history and applies its endpoint map.
The endpoint specialization forgets Smriti but satisfies
pi_0(Lift_A s)=A(pi_0(s)); composition preserves it. The packet H maps the
retained histories to their declared readings (for MR04 a finite bank of
E A_w). Noise or uncertain calibration belongs to the observation layer,
not a replacement for the native operator carrier. Target L is fixed
throughout a comparison; it is not inferred from spectral data.
In a declared Euclidean **target/nuisance chart** write x=(u,n) in
Z ⊕ N, target Lx=u and L|_Z=I. A general surjective linear target has
a right inverse and such a chart; the norms/budgets below are in the
specified chart, not invariant under arbitrary non-isometric rescaling.
In a general original Euclidean chart substitute W=L^dagger for the
inclusion and use H W in the formula for gamma. Word length, Lambda
derivative order and physical time are different types.

## 1. Linear target quotient and the sharp radius comparison

Let H=[B,C]:Z ⊕ N→Y be any linear observation packet, Z nonzero,
finite Euclidean spaces. P orthogonally projects onto range(C), Q=I-P.
Write A=QB and

    gamma = min_(||u||=1) ||A u||
          = inf_(||Lx||=1) ||H x||.                     (1)

Indeed, for given u, projecting B u away from range(C) gives the exact
minimum over n of ||B u+C n||, attained by a solution cancelling
P B u. Target recognition ker H⊂ker L holds iff gamma>0. If gamma=0,
a unit u attaining the minimum and suitable n give an exact collision.

If gamma>0 the decoder D=A^dagger Q satisfies DH=L and ||D||=1/gamma.
With an observed packet Hx+e, ||e||≤eta, its worst-case target error
is eta/gamma. This is minimax even over nonlinear decoders on the
unbounded declared carrier: take unit u attaining gamma, cancel the
nuisance component and scale the resulting direction to have packet
difference 2eta. The midpoint can arise from both states with noise
norm eta; their target distance 2eta/gamma forces worst error at least
eta/gamma. For eta=0 the bound is exact. If gamma=0 the minimax error
is unbounded even without reading noise, by scaling a target collision.
This is standard finite-dimensional quotient/least-squares reasoning;
the stability question is which perturbations are admitted.

### T1a: exact target-compatible stability radius

If E=K L (equivalently E vanishes on nuisance N), measure perturbation
in target coordinates ||K||≤d. The nuisance image range(C) is fixed.
Then gamma(H+K L)≥max(0,gamma(H)-d). The bound is sharp for each
d≤gamma: choose unit u_* minimizing ||A u||=gamma and
K=-d (A u_*/gamma) u_*^T, using the declared Euclidean structure.
It gives ||K||=d and new quotient margin at u_* equal gamma-d.
At d=gamma the target fails. Thus the precise distance to a
target-blind packet in this perturbation class is gamma, attained
when gamma>0 (gamma=0 is already blind). The uniform threshold for
finite worst-case error with a calibrated perturbed observer is d<gamma.
For the worst calibrated source within the ball the minimax error is
eta/(gamma-d) in this region. A decoder calibrated only at the
unperturbed source does NOT in general achieve that bound.

### T1b: unrestricted packet perturbations

For nonzero target L the distance (infimum) to target recognition failure
under unrestricted Euclidean packet operator perturbations is

    r_all = inf_(Lx !=0) ||Hx||/||x|| = min_(||x||=1)||Hx||.       (2)

Necessity: (H+E)x=0, Lx!=0 forces ||E||≥||Hx||/||x||.
Sufficiency for each chosen x: the rank-one E=-Hx x^T/||x||² kills x
and has that norm. Directions with Lx!=0 are dense on the unit sphere;
continuity gives the second equality. This includes a rectangular H
with domain kernel (right minimum gain zero). The infimum need not
be attained at the boundary if every minimizing direction is in ker L.
In particular any exactly target-faithful packet with a nonzero hidden
kernel has ZERO unrestricted structural margin. H=[1,0] is faithful
to u, with gamma=1, but H+E=[1,d], d!=0, is not: x=(1,-1/d) is a
target-different collision. Target-compatible radius is 1; unrestricted
radius is zero. This is a change in the admitted perturbation class,
not a contradiction and not an assertion about all neural layers.

## 2. An isospectral dynamical failure at every depth

In a three-role declared chart (u,v,w), fixed seam O(u,v,w)=u and
target L(u,v,w)=v, take rho,mu>0, a!=0 and family

    A_d = [[rho,a,d],[0,mu,0],[0,0,mu]].

The two equal-rate latent roles are the target and nuisance. All d
have characteristic polynomial (z-rho)(z-mu)^2; they are even similar
via replacing v by v+(d/a)w, but the *declared target and observer are
not transported* with that change of basis. This example can use
rho=e^theta, mu=e^(-theta), and a repeated complementary role of
RD03's hyperbolic coordinate adapter; the 3-role carrier is admitted,
not derived from the original two-component exponential alone.

At d=0, two readings u0,u1 recover v0=(u1-rho*u0)/a. For the fixed
observer over every nonnegative word depth k,

    u_k=rho^k u0+(a v0+d w0) sum_(j=0)^(k-1) rho^(k-1-j) mu^j.

The empty sum is zero. For d!=0, the nonzero target difference
x=(0,-d/a,1) has u_k=0 for EVERY k. Thus recognition of v is destroyed
by arbitrarily small isospectral changes of the evolution, even with
unbounded observation depth. This is not a claim that the full state
lost information; another observer can reveal w. It complements RD04,
where spectrally invisible odd leakage made a selected distinction appear
earlier. Spectrum alone certifies neither direction of stability.

For d known and |w0|≤W, with u0,v0 unrestricted and Euclidean noise
||e||≤eta in two seam readings, the exact minimax target error is

    |d| W/|a| + eta sqrt(1+rho²)/|a|.                 (3)

Upper: calculate (measured u1-rho*measured u0)/a; the nuisance and noise
terms satisfy the stated bounds. Lower: two worlds choose w0 at opposite
extremes ±W so nuisance displacements have opposite signs along the
target, and choose opposite noise vectors of norm eta aligned with
(-rho,1) in observation space. For any common observed y, solve
u0=y0-e0 and v0=(y1-e1-rho*u0-d*w0)/a. Both worlds are admitted;
choose the signs of w0 and e so their target difference is twice (3).
This proves sharpness. At d=0 (1) has gamma=|a|/sqrt(1+rho²) for the
two-read packet. Formula (3) concerns the two specified noisy readings,
not the minimax noise model for infinitely many correlated readings.

## 3. Finite resolution: exact two-sector perturbation/noise threshold

Let K={ (u,n):||u||≤R_T, ||n||≤R_N }, R_T>0,R_N≥0, compact.
A target resolution tau>0 means all pairs with ||u-u'||≥tau must be
distinguishable; tau≤2 R_T. One actual calibrated source H+E on K,
admit independent block budgets ||E_T||≤d_T, ||E_N||≤d_N (nonnegative).
Use independent additive observation errors of norm at most eta
per reading, and compare two hypotheses under the SAME source.

For z=(u,n) a state difference the exact least observation gap over
admitted E is

    G(z)=[ ||H z||-d_T||u||-d_N||n|| ]_+.

The lower bound is triangle inequality. Each channel can produce
any vector in a closed ball of radius d_T||u|| or d_N||n|| by a
rank-one operator applied to that fixed channel (zero radius if the
channel vanishes). Their sum is exactly the ball of summed radii;
choose anti-parallel cancellation to attain the lower bound, including
zero if the radius exceeds ||Hz||. A single E suffices for the pair.
Every difference with ||u||≤2R_T and ||n||≤2R_N arises from ±z/2 in K.
The compact minimum for the robust calibrated gap is consequently

    M_tau = tau min_(||w||=1, ||m||≤2R_N/tau)
                 [ ||H(w,m)||-d_T-d_N||m|| ]_+.       (4)

To see the equality, start from differences of target norm between
tau and 2R_T. By positive homogeneity rescale them to exactly tau;
this decreases the objective or leaves zero, and respects all domain
bounds. Substitute z=tau(w,m). The minimum is attained. Guarantee
against both block perturbations and reading noise holds iff
M_tau>2eta: the two closed observation balls are disjoint exactly
when their centres have a gap greater than 2eta. Necessity uses a
minimizing pair and single E, with noise balls meeting at a midpoint.
This is a pair-distinguishability criterion; it is not a normed-vector
minimax decoder radius without an additional geometry argument.

For H=[h,0] and scalar target/nuisance, (4) gives

    M_tau = [ (|h|-d_T) tau - 2 d_N R_N ]_+.

Thus a zero unrestricted radius on the unbounded carrier does not
preclude meaningful bounded-task resolution. Declare the target
scale, noise and nuisance budget before claiming robust recognition.

### Unknown calibration is a different gate

If H+E is not known to the decoder and there are no other calibration
readings, each x has the feasible observation ball centred at Hx
of radius

    r(x)=d_T||u_x||+d_N||n_x||+eta.

This follows from the same rank-one construction; noise adds the
last radius. Exact robust distinguishability at resolution tau is
equivalent to disjoint balls for all target-separated x,x':
||H(x-x')||>r(x)+r(x'). Unlike (4), competing hypotheses may involve
different persistent source parameters. They need not correspond
to the same E: e.g. H=1,d_T=1/2, x=1 vs x'=1/2, noiseless, actual
source gains 1/2 and 1 respectively produce the same 1/2 reading.
Every individually calibrated source is faithful, yet the uncalibrated
observer cannot guarantee even this difference. This is why a
source-anchoring certificate cannot be substituted by a spectral one.

## 4. Metric nonlinear continuation: exact compatible increment radius

For arbitrary metric target space (Z,d_Z), nonconstant target tau:X→Z,
and packet H:X→Y into a normed real vector space, define for 0<s≤1

    gamma_s=inf_(tau(x)!=tau(x'))
        ||H(x)-H(x')|| / d_Z(tau(x),tau(x'))^s.

This has a meaningful positive value only for suitably separated
target/readout charts; may be zero even with injective H. Admit
perturbations E constant on target fibres, with increment seminorm
||E(x)-E(x')||≤delta d_Z(tau(x),tau(x'))^s for all x,x'.
Triangle inequality yields margin ≥max(0,gamma_s-delta).
The exact infimum compatible increment seminorm to a cross-target
collision is gamma_s. Lower bound as above. Upper: for any pair x,x'
with distinct targets put t=tau(x), t'=tau(x'), r=d_Z(t,t')^s and
define for every z

    E(z)=-[H(x)-H(x')] d_Z(tau(z),t')^s/r.

The powered metric for 0<s≤1 satisfies the triangle inequality
(subadditivity of real powers s), whence the reverse triangle
inequality bounds the seminorm by ||H(x)-H(x')||/r. Its difference
between x and x' is minus the packet difference. Taking an infimum
over pairs gives sharpness; boundary attainment not guaranteed.
This is an architecture-free sufficient stability condition and
sharp radius for the specified increment class, not a generic
global theorem on arbitrary smooth perturbations. Perturbations
can be continuous if tau,H and metric data are continuous, but no
analyticity restriction was imposed here.

The restriction s≤1 is load-bearing: powering a metric above one
does not in general preserve the triangle inequality. RD03/RD04's
order N>1 concerns a parametrized sign pair; it must be treated as
a scale-dependent separation, not silently as a metric.

## 5. High-order cut recovery with a finite calibration radius

For a smooth parameterized sign-pair packet D(lambda,v), nominal
nonzero leading coefficient of order k at lambda0, its order stays
k on a neighborhood of admitted source parameters iff all lower
Taylor coefficients vanish throughout some neighborhood and the
k-th coefficient never vanishes there. One direction follows from
coefficients defining order; the other follows immediately from
the first nonzero coefficient. If the coefficients are continuous,
the leading coefficient at lambda0 is nonzero, and the family has
uniform bounded (k+1)-th derivative on a compact local parameter
neighborhood, the norm of D admits uniform lower and upper
positive multiples of |v|^k for sufficiently small v: shrink to
bound the k-th coefficient away from zero, then use Taylor's
uniform remainder bound. For analytic families the hypotheses hold
on a compact sub-neighborhood of a joint analytic chart. Without
lower-coefficient vanishing the order need not persist. This is a
local restricted-family statement, not a guaranteed order for AI.

In RD03's unit quadratic map with rho=1, the paired initial states
(0,±v) have equal seam readings depth 0,1,2 and exact third difference
4v^5. Consider an explicitly different, **retained-source calibration**
perturbation only of the third-reading cut: O3^e=u3+e*v0, |e|≤delta.
The source chart contains v0 before readout; the actual evolution
is untouched, as are all earlier readings. The class is declared,
not deduced from a neural model. The exact robust packet gap is

    M(v;delta) = [4v^5-2 delta v]_+, v>0.             (5)

Use triangle inequality and set e=-2v^4 for zero when permitted;
otherwise e=-delta attains the positive minimum. Thus signs can be
made exactly indistinguishable within the class at every v satisfying
v^4≤delta/2. The complete packet has a sharp critical scale
v_c=(delta/2)^(1/4), not just a nominal exact recovered depth.
Reading noise eta adds the separate condition M(v;delta)>2eta.
This calibrated last-cut cancellation is different from RD04's
odd perturbation of *dynamics*, where earlier cuts may distinguish
the pair; (5) does not claim that such an earlier distinction is
canceled. The distinction between operator and observer perturbation
is load-bearing.

## 6. Adaptive finite-cut continuation with persistent world candidates

Admit a finite set S of source-worlds, each retaining initial target,
source and present state/history. Actions are specified deterministic
transitions with specified scalar readings h_a(z) and independent
closed bounded noise |e|≤eta at each action. With candidate world set
S, action a and reply y, retain the candidates with |y-h_a(z)|≤eta
and advance their histories by that action; preserve the identity of
the source parameter across all observations. Let resulting S_{a,y}
include those distinct retained worlds even when endpoints coincide.
An exact target (finite target labels) is recognized iff the target
is constant over S. Define R_0 accordingly. Then

    R_(k+1)(S) = R_0(S) OR
      exists a such that R_k(S_{a,y}) is true for EVERY feasible y.

Induction on the maximum remaining cut budget proves necessity
(first action of any successful policy must allow success on every
reply) and sufficiency (choose that action and for each reply a
successful continuation). Finite candidate filtering is explicit:
for a scalar action only finitely many different candidate sets
arise, as membership changes at interval endpoints h_a(z)±eta;
test all endpoints and one representative of each intervening open
interval, ignoring empty intersections. Actions may be chosen
adaptively but must remain in the admitted alphabet. Source-worlds
are not independently reselected at later steps. This is a decision
tree criterion under a declared finite source model; it does not
establish a global adaptive optimum for arbitrary neural systems.

Example with unchanged world states A,B,C,D and their targets
distinct, three action readings (in that order):

    Q0=(0,0,1,1), Q1=(1,0,0,0), Q2=(0,0,1,0).

For eta<1/2, each binary reading is identified. First Q0, then Q1
on branch A/B or Q2 on C/D distinguishes all four in two cuts,
minimum because no single action does. Every fixed two-action
packet misses a pair, and all three actions separate all four.
For eta≥1/2, the reply 1/2 is admissible for every world at every
action, so no finite or infinite adaptive policy can guarantee
distinction. This exact contrast between fixed and adaptive cut
depth is separate from RD04's layer depth in a trained network.

## 7. Evidence boundary

Finite rational controls check selected linear quotient witnesses,
same-spectrum all-depth algebraic collisions, exact sector thresholds,
nonlinear compatible increment construction, Taylor coefficient
cancellation, and finite action tables, not all worlds or all real
inputs. The proofs above supply stated universal quantifiers within
their hypotheses. No physical interpretation, no pretrained model
experiment, no new RH/Yang--Mills claim, no complete native compass,
no proof assistant or external peer review. The intended AI research
dock is to specify the target, nuisance, perturbation family and
calibration protocol before comparing observers, then attempt
prospective tests on accessible trained models rather than infer
proprietary internals from outputs.
