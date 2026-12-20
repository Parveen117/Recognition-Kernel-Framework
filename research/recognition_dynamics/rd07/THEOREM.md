# RD-07 — Birth of recognizable relations: access, transport and irreversible cuts

20 December 2026. Continuation of [RD-06](../rd06/THEOREM.md), parent
`5071dc0bd77be3ec94428903acb0a4f871fc7369`. Written proofs and separate
exact finite checks; no general novelty, physical-law or GPT/Claude claim.

## 0. Native admission

Which retained difference in a complementary channel can the next lawful
relation expose, and what does forming that relation make unavailable?
Use the restricted Lambda-word carrier (source s, initial anchored state
x0, endpoint x, complementary channel, ordered operator/readout Smriti).
A typed intervention acts on the whole endpoint, retains source and x0
in the mathematical carrier, and appends new state and reading. Observer
access is only the admitted readings and action labels, NOT the hidden
record by fiat. Projection pi0 to the endpoint commutes with the lifted
action and therefore finite compositions. The further Cut C of the
endpoint (e.g. seam channel u with v complementary) need not commute.
This is a restricted local operator carrier, not completion of the
full Lambda compass or a physical clock. Target tau(x0) stays anchored;
a property created after an action is a different target.

Frozen lineage at the parent revision:
[MR04](../../../theorum/morphic_recognition/04_future_complete_linear_recognition.md)
(future-complete linear recognition), [T31](../../../theorum/31_cut_variational_minimal_observer_theorem.md)
(minimal faithful observer), [T41](../../../theorum/41_cut_graded_universal_generator_theorem.md)
(cut grading), [T48](../../../theorum/48_emk_algebra_cut_graded_curvature_theorem.md)
and [T55](../../../theorum/55_generalized_euler_emk_dock_theorem.md)
(EMK and Euler/transport with distinct gradings),
[RD04](../rd04/THEOREM.md) and [RD05](../rd05/THEOREM.md) (spectral
blindness and target stability). RD06 treats static persistent-world
cost; the dynamic extension below does not overwrite it.
Established mathematical lineage includes information-theoretic data
processing (Cover and Thomas, Elements of Information Theory, §2.8),
linear observability/Kalman invariant unobservable subspace, and
adaptive distinguishing sequences (Lee and Yannakakis, Principles and
Methods of Testing Finite State Machines: A Survey, 1996).
The scoped extension is target-relative transport rank, joint birth,
intervention-count filtration, and access-sensitive dynamic recognition.
No broad priority search has been performed. The same programme already
has [Spectral I/II lineage and shortest distinguishing experiments](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/uncut-cut-measurement/README.md),
[nonlinear spectral blindness/marker recovery](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/nonlinear-spectral-blindness/README.md)
and [GE4 minimal memory](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/generalized-euler-evolution/GE4_MINIMAL_OBSERVER_MEMORY.md).
The future-word closure and information obstruction are reused, not
presented as first discoveries. RB2b and RB3 isolate exact target
alignment and new-action-count quantities for this research stage;
RB4 adds the explicit distinction between a resettable bank and an
irreversible experiment. Their ingredient methods have established lineage.

## RB1 — No new source distinction by recoding

Let X be the declared source-world set, C:X->Y the accessible packet,
tau:X->D the target. Recognition quotient x~y iff C(x)=C(y).
An exact decoder exists iff tau is constant on each fibre: equality of
decoder outputs is necessary, and defining g(C(x))=tau(x) is sufficient.
Every deterministic construction exclusively from C, including any
adaptive calculation with no additional source, factors through C.
A random algorithm whose conditional law depends only on C gives
identical output distributions on equivalent worlds, and cannot be
surely correct for two opposing targets in one fibre. Retaining C
alongside such outputs leaves the quotient unchanged.

Distinguish expressive emergence (new decoder, e.g. two signs determine
their product though an affine threshold cannot separate its parity
classes), newly accessible distinction (additional source access or
transport BEFORE readout), and a newly created post-action target.
New independently justified evidence may restrict X; an unjustified
guess deleting the actual world cannot certify the answer.
For finite nonempty X an unrestricted auxiliary q-symbol readout H can
complete the target iff q >= max_y |tau(C^-1(y))|. Each fibre needs
different symbols for different target values; local enumeration of
target values attains the bound. This is an oracle/access lower bound,
not construction of H from C. A declared static bank instead must
separate all baseline target-conflicting pairs (RD06).

## RB2 — Cut-birth rank of a newly admitted intervention

Finite linear chart X=F^d (F=Q or R), old total linear alphabet A, cut C.
Let R be a basis bank of the old future response row space, as MR04
constructs, and K=ker R. It is the largest common A-invariant subspace
contained in ker C: blindness to ALL old words, not merely C now.
The old operators and their linear combinations/products preserve K
(as do their matrix exponentials over R by the convergent series).
So all old words remain blind to every difference z in K. More
generally for total deterministic actions the relation x~y iff all
old word responses agree is an old-action congruence by prefixing.
Induction along equal transcripts shows that adaptive choices using
only those readings cannot separate an equivalent pair, also with
coupled private random seeds.

Now independently admit intervention T acting on the whole source,
not on R(x). Write pi:X->X/K. The birth map is

    beta_T: K -> X/K, z |-> pi(Tz);
    Gamma_T = (R T)|K.

There is an old-blind pair separated by T followed by an old word
iff beta_T is nonzero. Proof: after T the difference is Tz; an old
word reads it nontrivially iff Tz not in K. Conversely T preserving
K induces a map on the old quotient; no combination with old actions
can refine it. Likewise in the general deterministic case, T can
break the old equivalence precisely when it fails to preserve it.

For a bank with independent identical preparations/resets, retain
the old complete packet and the old packet after T, [R;RT].
Its blind space is K'=K intersect T^-1(K)=ker Gamma_T inside K.
Therefore

    dim K - dim K' = rank Gamma_T.                       (1)

This count of independent newly accessible directions is invariant
under invertible changes of coordinates on K and the old quotient.
It is not a physical energy or entropy. Independent bank availability
is an assumption, not an outcome of the algebra.

### RB2b — Target birth is not total birth

For an anchored linear target L, put D=L|K; for a bank of interventions
stack Gamma_T into Gamma. Target ambiguity dimensions before and after
are d0=rank D and d1=rank(D|ker Gamma). Then

    d0 - d1 = rank D + rank Gamma - rank([Gamma;D])
            = dim(row Gamma intersect row D).             (2)

Proof: rank([Gamma;D])-rank Gamma =
dim ker Gamma - dim(ker Gamma intersect ker D) =
rank(D|ker Gamma), by rank-nullity; the row-space dimension formula
gives (2). Complete target recognition iff row D subset row Gamma.
A positive total birth rank can be irrelevant to the target.
At least d0 additional scalar readings are needed for full recognition;
d0 suffice in the unrestricted linear reading class by taking a basis
of row D extended to X (not necessarily physically accessible).
Coordinate invariance follows from the row-space intersection formula.

Joint recognition: K=F^2, D=(1,1), Gamma1=(1,0), Gamma2=(0,1).
Each single intervention has total rank1 and target gain0. Both
together have total rank2 and target gain1: they resolve the sum.
Realize this with R=(1,0,0), old identity alphabet and T1,T2 swapping
coordinate 0 with 1 and 2 respectively; L(x)=x1+x2. Target gain is
monotone but NOT submodular, unlike the total rank of the fixed bank
(which has diminishing rank increments under inclusion). Greedy
termination at zero immediate target gain can therefore fail. In
the nonlinear finite two-sign example, each independent uniform
sign alone is statistically independent of their product, but their
joint packet gives it exactly. No new information is created by
recoding the identical full packet.

## RB3 — Exact new-intervention count filtration

Assume arbitrarily many old actions can be interleaved with new T,
and word banks independently evaluated on identical preparations.
Define K_j as the blind space to ALL words with <=j occurrences of T.
K_0=K. Let A_old be the unital algebra spanned by old words including
identity. Then

    K_(j+1) = K_j intersect
              intersection_{B in A_old} B^-1(T^-1(K_j)).  (3)

Inverse means preimage, no invertibility assumption. Proof: split a
word at its first T, preceded by an old word B and followed by a
word with <=j occurrences of T. Every such reading vanishes iff
T B z belongs to K_j for every B. Linearity makes a basis of the
old word algebra sufficient. K_j is old-invariant by prefixing
an old action. If K_(j+1)=K_j, T K_j subset K_j (include identity);
then the whole enlarged alphabet preserves K_j, so it is blind
forever. Before plateau each strict step decreases dimension by
at least one. Thus <=dim K strict rounds; terminal space is the
enlarged universal blind space. The old unital algebra has dim
<=d^2; iteratively span I and products with old generators, stop
at equality. This yields finite rational algebra for (3).

A pair difference z first becomes accessible at least j with
z not in K_j. The resettable bank recovers linear target L at
least j with K_j subset ker L. If none, the pair or target
is permanently blind in the admitted alphabet.
Sharp witness: old identity, C=e0^T, T e_i=e_(i-1) for
1<=i<=k, T e0=0. K_j=span(e_(j+1),...,e_k) for j<=k,
so e_k requires exactly k T-actions. Independently admit a
single pulse exp(tT): C exp(tT)e_k=t^k/k! by nilpotence,
nonzero for t!=0. Discrete intervention count is not the
analytic order, measurement count or elapsed physical time.
Under independent scalar bounded error eta, the +/-v e_k
pulse separates exactly when |v t^k/k!|>eta.

## EMK seam witness — exponential activation and aliasing

Use RD03 seam coordinates J=diag(1,-1), C=(1,0), complementary
sign pair z_+=v e_-, z_-=-v e_-, v!=0. Choose quarter-turn
R0=[[0,1],[-1,0]] in this chart (orientation choice relative
to T48); J^2=I, R0^2=-I, JR0=-R0J. Cut and dagger gradings
are not the same. Set X=a R0+b J, X^2=delta I, delta=b^2-a^2.
By separating even and odd powers,

    exp(h X)=C_delta(h) I + S_delta(h) X,

where (C_delta,S_delta) equals
(cosh(h sqrt(delta)), sinh(h sqrt(delta))/sqrt(delta)) when
delta>0, (1,h) when delta=0, and
(cos(h sqrt(-delta)), sin(h sqrt(-delta))/sqrt(-delta)) when
delta<0. Usual hyperbolic, parabolic/nilpotent, and
elliptic/circular sectors of this chart, not three new scalar
arithmetic laws or the definition of the full UGD carrier.
The observed difference after transport is exactly
C exp(h X)(z_+-z_-)=2 v a S_delta(h).

If a!=0, hyperbolic and nilpotent sectors expose the sign
at every nonzero h; circular sector exposes it except when
h sqrt(-delta) is an integer multiple of pi. At such an alias
the sampled transition is +/-I, and every integer word of it
stays blind. An actually accessible nonaliased sample changes
the alphabet. Purely seam-diagonal generator (a=0) remains
blind for all h. For independent scalar error bound eta>=0,
the two closed reading intervals are disjoint exactly when
|v a S_delta(h)|>eta. Equality is not separation.

Exact arithmetic checks use the separate rational Cayley
representative U_t=(I+tX)(I-tX)^-1 for 1-t^2 delta!=0.
Multiplication gives
U_t=((1+t^2 delta)I+2tX)/(1-t^2 delta); half-gap is
|2tva/(1-t^2 delta)|. The certificate checks this identity,
normalization, and exact interval boundary. This is not
h=t; Cayley and exponential are distinct admitted protocols.
The quarter-turn and +/-I controls are exact matrices at
circular quarter-turn and alias, not float trig calculations.
No physical clock identification made.

## RB4 — Relation birth can destroy future recognition

RB2–RB3 concern independently available initial-state word banks.
Pairwise separation by such a bank need NOT suffice in one
irreversible run. Let finite initial anchored worlds W, target
tau(w), finite endpoint Q and readout C:Q->Y be given.
A belief B is the nonempty set of (w,q) retaining each candidate's
current endpoint. Initially restrict by the first observed C(q).
A total deterministic action a transforms q to F_a(q); branch
by reply C(F_a(q)), retaining all compatible pairs at their
new state. Anchors and complementary channels are tracked in
the model, not known to observer. A point answer is allowed only
when candidate targets agree. Candidate count may remain constant
even though current endpoints change.

Let W_0 consist of all target-homogeneous beliefs. Recursively

    W_(j+1) = W_j union
        {B : some action has EVERY nonempty successor in W_j}. (4)

By induction on first action and feasible replies, B belongs
to W_j iff a sound policy guarantees recognition in <=j further
actions. The finite belief-space increasing iteration reaches a
fixed point; outside it no finite worst-case successful policy
exists. Indeed for any fixed deterministic policy there are
only finitely many anchored worlds, each with one trajectory,
so all-trajectory finite termination implies bounded depth.
For positive rational costs one can recurse on remaining budget,
with finite depth at bounded budget. Do not use RD06's strict
subset-only recurrence: identical candidate labels with moved
endpoints may enable a future distinction. If two conflicting
anchors reach the SAME current state in one branch, all common
future words have identical readings; that branch cannot recover.

Destructive example: four worlds (b0,b1), common initial C=0,
target the ordered pair. A reads b0, B reads b1; either sends
to the bit-labelled absorbing sink, which is fixed by both
actions. Every pair differing in target is separated by some
word; resettable two-word bank A,B recognizes all four. Yet
either first action collapses two conflicting worlds into
each sink, and no single-run policy guarantees recognition.
With target b0 instead A alone recovers. This refutes promotion
of counterfactual distinguishability to executable recognition,
not general measurement or physics. A distinct finite witness
in the certificate has no immediate candidate-count reduction,
but a transported endpoint enables recovery at the next action.

## Boundaries

The above proofs establish finite declared model claims.
A new relation can be computed, exposed, or physically created;
the third needs its own interaction law and target. New cut labels
or internally coherent model output are not independent access.
The practical hypotheses are source validity, admissible real
interventions, reset/copy availability, readout and noise.
No universal new law of intelligence, proven physics identity,
full Lambda-carrier construction, general stochastic/nonlinear
dynamic noise theorem, or pretrained AI mechanism. Written
proofs are separate from finite certificates and external review.
