# RD-08 — Generating effective cuts by relational composition

20 December 2026. Continuation of [RD-07](../rd07/THEOREM.md) at
`fa581e8dfb9c93d49f5b96466209436fa448e6ca`.

## A. Carrier, hypothesis and access ledger

Use the admitted restricted Lambda-word carrier from RD07: source s,
anchored initial state x, typed evolving endpoint, complementary
channels and ordered Smriti of operations/readings. An action lifts to
the history carrier by updating the endpoint, retaining the source and
initial state, and appending the actual operation and state. Endpoint
specialization pi0 commutes with this lift by construction, then with
finite chronological words. The readout is a separate Cut. The source
and hidden coordinates in the mathematical record are not given to the
observer. Keep an initial target fixed through the word. Word length,
acquisition effort, continuous parameter and physical clock are distinct.
This is a finite linear carrier adapter, not a completed native Lambda
compass, quantum measurement model or physical theory.

We distinguish: (i) algebraic formula synthesis from known operator
relations; (ii) executable full-carrier composition of admitted primitive
actions; (iii) observational replay or weighted combinations of
independently available data; (iv) genuinely new actuation or evidence.
No quotient-compatible recoding can refine universal old blindness
(RB1–2). A newly derived word can resolve present or restricted-protocol
blindness, but not a pair blind to ALL words of the very same alphabet.
Signed control amplitudes, inverse pulses, calibration and access costs
are assumptions; no matrix entry is inferred by software alone.

Lineage: [T41](../../../theorum/41_cut_graded_universal_generator_theorem.md)
and [T48](../../../theorum/48_emk_algebra_cut_graded_curvature_theorem.md),
[T55](../../../theorum/55_generalized_euler_emk_dock_theorem.md) give
cut-graded generators, EMK brackets and a finite loop residue;
[MR04](../../../theorum/morphic_recognition/04_future_complete_linear_recognition.md)
gives exact future word closure; RD04–RD07 give target blindness,
stability, adaptive cost and birth rank. Do not rename those results.
The upper-triangular Heisenberg group, central Lie bracket and signed
area are established mathematics (see e.g. [VIASM differential geometry
notes, §4](https://web.math.ucsb.edu/~wei/paper/VIASM.pdf)).
The distinct output here is the explicit recognition target and access
contract, exact closed-vs-open effort/noise comparison, calibration
obstruction, graph synthesis, and adjoint-based construction and its
gates. This is not a general external priority claim.

## GC1 — Exact synthesized target cut

Let V=R^3 with coordinates (u,v,w), C=e0^T, anchored target w.
The original free baseline read C has blind space span(e1,e2).
Admit signed shears

    A(a)=I+a E01,    B(b)=I+b E12.

They are invertible, inverse at negative amplitude. In chronological
notation the rightmost matrix acts first in a product. E01 E12=E02,
E12 E01=0, the squares and all triple generator products vanish.
Neither isolated primitive gives a nonzero reading of pair difference
e2. Applying B(b), A(a) gives u+a v+ab w, exposing the e2 pair if ab
nonzero but not uniquely identifying w for arbitrary nuisance v.

**Word formula.** For a chronological word let alpha be the sum of all
a-increments, beta sum of all b-increments, and Omega the sum over
A-pulses a_i times the beta-prefix at that pulse (i.e. all earlier
B-increments). The endpoint is exactly

    u'=u+alpha v+Omega w,   v'=v+beta w,    w'=w.         (1)

Induction: a B-pulse increments beta; an A-pulse adds a(v+beta w)
to u, incrementing alpha and Omega accordingly. Thus the purely
target-reading transport (alpha=beta=0) is I+Omega E02.

With B(b), A(a), B(-b), A(-a), beta and alpha vanish and
Omega=ab. This realizes the central commutator exactly, not a
truncated Lie expansion. Four nonzero elementary pulses are necessary
for a nonzero closed word: alpha=beta=0 with nonzero Omega requires
at least one positive and negative pulse of each type. Four suffice.
The intermediate and hidden state return, while the visible state
changes by ab w; this is not global identity/physical cyclic return.
All eigenvalues of the constructed 3x3 unitriangular transport are
one, yet the sign of ab w is observable. The originally hidden w is
not newly created. The new *effective operator* is constructed from
available full-carrier actions without admitting E02 separately.
The full two-generator word alphabet has no permanent blindness
for this carrier with independent initial/future banks; hence no
contradiction to RB2.

## GC2 — Sharp closed vs open cut synthesis effort and noise

Declare arbitrary real signed pulse amplitudes, freely switchable
action type, no setup/fixed charge, total variation Avar=sum|a|,
Bvar=sum|b|, effort E=p Avar+q Bvar with p,q>0 in declared units.
Require alpha=beta=0 and |Omega|>=m>0.

Every beta-prefix lies in an interval of width <=Bvar/2:
a closed real path must travel from its minimum to maximum and back
(in either order), total variation at least twice their difference.
Positive and negative a totals each Avar/2. Thus Omega is the
difference between equal mass weighted beta-prefix averages:

    |Omega| <= Avar Bvar/4.                              (2)

AM-GM yields E>=2 sqrt(p q Avar Bvar)>=4 sqrt(p q m).
Attainment: choose a,b with |ab|=m, p|a|=q|b| and signs giving
desired Omega; the four-pulse rectangle realizes it. Hence exact
minimum effort, not just bound:

    E_closed(m)=4 sqrt(p q m).                            (3)

For target-only purity of the final reading require alpha=0 but do
NOT demand beta=0. The prefix width is <=Bvar (no return required).
Then |Omega|<=Avar Bvar/2, E>=2 sqrt(2 p q m). The chronological
three-pulse word A(a),B(b),A(-a) has alpha=0, beta=b,
Omega=-ab. Choose 2p|a|=q|b|, |ab|=m. It attains the bound, and
three nonzero pulses are necessary (two A's plus one B).
Thus endpoint target isolation costs less if the intermediate state
need not return:

    E_open(m)=2 sqrt(2 p q m),   E_closed/E_open=sqrt(2).  (4)

This is the exact price of intermediate return under this effort
model, not a physical work or thermodynamic constant. Neither law
holds automatically with fixed switching cost, restricted amplitudes
or a different objective.

**Sharp observation error.** Take only two readings, initial and
final, each with independent deterministic errors magnitude <=eta,
known nonzero Omega and alpha=0. All of R^3 admissible.
The estimator (y_final-y_initial)/Omega has absolute error <=2eta/|Omega|.
At common recorded packet (0,0), the two admissible states
(u,w)=(eta,-2eta/Omega),(-eta,2eta/Omega) (with any common v)
produce ideal pairs (eta,-eta),(-eta,eta). They both permit records
(0,0); two opposing target values have diameter 4eta/|Omega|.
Any estimator therefore has worst-case error >=2eta/|Omega|.
Consequently the optimal effort for absolute error <=epsilon,
eta>0, epsilon>0, is

    E_closed*=4 sqrt(2 p q eta/epsilon),
    E_open*= 2 sqrt(4 p q eta/epsilon).                  (5)

For two cuts with additional intermediate reads or a known exact
baseline, minimax model changes; the bound is not claimed there.
The exact noise witnesses use rational amplitudes and compare squared
effort identities (not approximated square roots).

### GC2b — Vector relation synthesis and non-universal sharpness

Let carrier be R ⊕ Y ⊕ Z (finite-dimensional real spaces), and
A(u):Y->R, B(v):Z->Y depend linearly on vector controls u in U,
v in V0 with declared norms. Define bilinear Phi(u,v)=A(u)B(v) in Z*.
For total increments sum u=sum v=0, the same word formula yields
pure central target row ell=sum_i Phi(u_i,v_prefix_i). The set of
all attainable central rows is precisely span{Phi(u,v)}: inclusion
by formula, converse by concatenating four-pulse rectangles for any
finite linear decomposition (scalar absorbed in amplitude).
This constructs a target from primitive relational paths iff it lies
in their bilinear span; outside it, no such closed word suffices.

Let P(ell)=inf sum_j||u_j||||v_j|| over decompositions
ell=sum_j Phi(u_j,v_j), infinity outside span (a quotient projective
norm on the span; only use the infimum here). Any closed command
path satisfies P(ell)<=Avar Bvar/4 for vector total variations.
Proof: parameterize the closed polygon of cumulative V0 increments
by arclength on circle of circumference Bvar. Its mean zbar has
distance to every path point <=Bvar/4, by triangle inequality and
averaging the shorter arc distance min(|t-s|,Bvar-|t-s|).
Since sum u=0 we may subtract zbar inside each Phi. This gives
the asserted decomposition bound (zero Bvar yields zero row).
So E>=4 sqrt(p q P(ell)); when a single pair realizes P(ell),
the rectangle attains. General equality is NOT assured.

Witness: U=V0=R² with l1 norms, Z=real 2x2 matrices,
Phi(u,v)(z)=u^T z v, target ell(z)=trace z. For coefficient matrix
diag(1,1), P(ell)=2: upper by two coordinate pairs and lower by
l1 matrix entry sum <= sum ||u_j||_1||v_j||_1. For each coordinate i,
total variations A_i,B_i satisfy |ell_ii|<=A_i B_i/4 by (2)
applied to that coordinate; hence E>=sum_i 4 sqrt(p q |ell_ii|)
=8 sqrt(p q). Separate axis rectangles attain. This is strictly
above the coarse lower bound 4 sqrt(2 p q); target alignment and
resource geometry matter. The same argument gives exact effort for
any diagonal coefficient array of this model. No general vector
optimal control formula asserted.

## GC3 — Exact minimum number of vector pulses from target tensor rank

In GC2b, let Phi#:U tensor V0 -> Z* be the linearization of Phi.
For a nonzero attainable target ell define

    r(ell)=min { tensor matrix rank Q : Phi#(Q)=ell }.

A tensor is viewed as linear map V0*->U (two-factor matrix rank).
There is a minimum integer rank because a preimage exists and ranks
are finite, not because a norm infimum is presumed attained.
In a closed word with n_A,n_B nonzero pulses, its underlying
tensor Q=sum_A u_i tensor v_prefix. The complementary identity is
Q=-sum_B u_prefix tensor v_j since (sum u) tensor (sum v)=0;
each ordered A/B cross term occurs once in their sum.
As sum u=0, subtracting the last v-prefix removes one term;
as sum v=0 the same method on the second sum removes one term.
Thus rank Q<=min(n_A-1,n_B-1). Since Phi#(Q)=ell,
both numbers of pulses must be at least r(ell)+1.

Conversely choose a minimum-rank Q=sum_(i=1)^r u_i tensor v_i,
with independent u_i and independent v_i (from a matrix rank
factorization). Execute, chronologically,

    B(v1), A(u1), B(v2-v1), A(u2), ...,
    B(vr-v_(r-1)), A(ur), B(-vr), A(-sum_i u_i).

All 2r+2 pulses are nonzero by independence, total increments vanish,
and the prefix at A(u_i) is v_i; the final A sees zero prefix.
This yields exactly Q and ell. Therefore, for arbitrary signed vector
amplitudes without upper bound and with closed command coordinates,

    N_min(ell)=2 r(ell)+2 (ell != 0); N_min(0)=0.         (6)

Each type occurs r+1 times, so with fixed per-pulse charges p0,q0
the exact minimum charge is (r+1)(p0+q0) for ell!=0.
If the actuator can only pulse one coordinate at a time, or amplitudes
are bounded, this formula need not apply. Pulse count and amplitude
effort are different optimization objectives. In the trace witness
GC2b, r=2 (Phi# injectively represents the coefficient matrix).
With p=q=1 the six pulses B(e1), A(e1), B(e2-e1), A(e2),
B(-e2), A(-e1-e2) achieve both minimum pulse number 6 and
minimum l1 effort 8. A rank-one target needs four. The result
is a finite algebraic law for the declared control model, not
a general tensor-rank algorithm or information measure.

## GC4 — Compositional graph cut construction

In Q^n let a directed edge s->r be a signed controllable shear
S_rs(t)=I+t E_rs, r!=s; target x_s, original C=e_r^T.
Only these edges (and negative amplitudes) are primitive.
For the pair difference e_s, any word of length m can distinguish
the pair only if the graph has a directed path of length <=m
from s to r: expand the ordered matrix product, each nonidentity
term yielding a product of matrix units, nonzero from s to r
only along a directed walk. If no directed path, every word is blind.
For a shortest path of length d, apply its edges chronologically
with nonzero amplitudes; no proper subsequence reaches r, so
the pair reading is the product of amplitudes and nonzero.
Thus exact minimum primitive distinguishing depth is d.
Adaptive policies with access only to C cannot select different
actions for an equal-reading pair before any such witness appears.
This is not a statement about target-isolation cost among nuisance
coordinates; path transport alone can mix nuisance.

For an isolated target, recursively build a direct shear from a
simple path: for distinct r,b,s,

    S_rb(q) S_bs(p) S_rb(-q) S_bs(-p)=I+pq E_rs.

The equality follows by nilpotence and E_rb E_bs=E_rs,
E_bs E_rb=0. Divide a simple path in two parts, synthesize both
links recursively and compose the commutator, using the reversed
signed-word inverses. This realizes S_rs(product of amplitudes)
on the same full carrier; retaining initial and final readings
decodes x_s exactly, with the GC2 paired-read error bound.
Balanced splitting has pulse count L(1)=1,
L(d)=2(L(floor(d/2))+L(ceil(d/2))). The associated binary tree
has d leaves of depth <=ceil(log2 d); expansion weights each leaf
by 2^depth, so L(d)<=d 2^ceil(log2 d)<=2d². For powers of two
L(d)=d². This is an achievable bound, NOT a minimum isolation
length or amplitude optimum. With no path no primitive protocol
exposes e_s, as already proved. In a diagonal cut J with signs
epsilon_i, J E_rs J=epsilon_r epsilon_s E_rs; along an edge path
these signs telescope, so synthesis is consistent with native
cut grading. No physical network discovered by this graph model.

## GC5 — Algebraic synthesis does not imply physical executable access

On a 2D real seam chart J=diag(1,-1), R=[[0,1],[-1,0]],
J²=I, R²=-I, JR=-RJ. Given full-carrier G, choose P±=(I±J)/2.
Then N=P+ G P- is a directionally graded transport satisfying
N²=0, [J,N]=2N. Its rational/exponential shear I+tN is invertible
with inverse I-tN. Its born rank on the complementary sheet is
rank N when t!=0, provided the shear is actually accessible.
With G=R, N=(R+JR)/2=E01. The unital rational algebra of J,R is
all 2x2 matrices (I,J,R,JR form a basis); I+tN belongs to it.
But the WORD group generated only by J,R is the eight signed
orthogonal matrices {±I,±J,±R,±JR}. Closure follows from their
relations. For t!=0 the shear is not orthogonal, so NOT in the group.
Independent preparations allow weighted readout combinations, but
such a formula does not enact the shear on a single source.
Likewise an operator recipe equivariant under conjugation by J,
with all inputs fixed by that conjugation, has output fixed by J
and zero directional off-diagonal block. Therefore a cut alone
cannot choose a new cross-sheet operator without a symmetry-breaking
ingredient/target or admitted access. This is a concrete algebra
vs actuator and symmetry obstruction.

## GC6 — Source calibration can preserve blindness even after synthesis

Let unknown source gain g multiply B(b): B_g(b)=I+g b E12.
For any old/new word from A(a),B_g(b), (1) becomes
u'=u+alpha v+g Omega w; v'=v+g beta w.
For every nonzero q, source-worlds (g,w) and (qg,w/q) at same
u,v are identical in all observations of u along any word,
even if the intermediate readings are retained. Adaptive policies
couple identically because equal transcripts choose equal actions.
In particular g and -g, w and -w, cannot be distinguished; nonzero
closed Omega does not certify sign(w) across this source family.
The synthesized cut reads g w, not independently anchored w.
This is an exact gauge ambiguity, not a failure of the loop identity.

One independently prepared known w_ref!=0 with the same persistent
g and verified nonzero Omega_ref resolves g from two readings.
With scalar error bound eta_ref, the inferred ghat has error
delta<=2 eta_ref/(|Omega_ref w_ref|). On the target run put
zhat=(y_f-y_0)/Omega with |zhat-gw|<=e=2eta/|Omega|.
If |ghat|>delta, what=zhat/ghat is defined and

    |what-w| <= (e+delta |what|)/(|ghat|-delta).           (7)

Proof: g(what-w)=(g-ghat)what + zhat-gw; denominator
|g|>=|ghat|-delta. If the lower gain is zero, this bound refuses.
No claim that all possible set-valued decoders must refuse in the
latter case under additional prior bounds on w. This calibration
gate is load-bearing; an output-fitted gain without known source
target is not the needed independent information.

## GC7 — Derive return cuts by pairing-adjoint completion

A distinct route uses the declared positive-definite pairing H on
finite-dimensional real space, not a primitive Hilbert space. For
known old operators A, define A^dagger=H^-1 A^T H. Admit this
mathematically derived operator as a physical full-carrier action
ONLY if separately licensed by the protocol. It is not the inverse
in general. Let R span old complete word readouts, K=ker R as MR04,
W=K^(perp_H), so each old A preserves K. In W⊕K orthogonal blocks,

    A = [[E,0],[B,D]],   A^dagger=[[E^dagger,B^dagger],[0,D^dagger]].

Here B=P_K A|W is a write into the unrecognized sheet.
The new return map on K is R A^dagger|K=(R|W) B^dagger.
R|W is injective, so by finite-dimensional adjoint rank equality,

    rank(R A^dagger|K)=rank(B).                           (8)

This is the exact independent-read bank birth rank of the derived
return after admitting it, by RD07 RB2. It is zero iff the original
write block vanishes. In particular all invertible old A have
A^-1 K=K (injective restriction on finite K), so adding mere inverse
transport can never escape universal old blindness. If A is normal
relative to H and preserves K, comparison of top-left block traces of
A^dagger A and A A^dagger gives tr(B^dagger B)=0 (the traces of
E^dagger E and E E^dagger coincide), hence B=0; adding all adjoints
of normal old generators cannot create any new recognition.

The blind space of the enlarged old+adjoint alphabet is the largest
common reducing subspace contained in ker C (invariant under all A
and all A^dagger), by MR04. Equivalently its orthogonal complement
is the smallest common reducing space containing the pairing-dual
columns H^-1 C^T. Indeed invariance of either complement under both
is equivalent by adjointness; old+adjoint word span of those columns
is invariant and minimal. The RB3 filtration, counting occurrences
of any newly admitted adjoint and allowing old words between,
shrinks at most dim K strict steps: use the same intersection over
all new actions and old word algebra, with identical plateau proof.
Sharp example A=I+lower shift on dimension k+1, C=e0^T in Euclidean
pairing. Old words never move any e_i (i>0) into e0; any word with
j adjoints moves index downward by at most j. For each j, (A^T)^j
reads e_j with coefficient 1; the bank of powers up to j spans
e0,...,ej by triangularity. Thus blind dimension k-j and exactly k
adjoint occurrences are needed to expose e_k. Word-bank availability
is assumed; no copy/reset theorem for arbitrary single trajectories.

**Pairing and source gates.** A=[[1,0],[1,2]], C=(1,0):
old words and inverse remain blind to e1; Euclidean adjoint exposes
e1. But H=[[2,1],[1,1]] is positive definite and HA is symmetric,
so A^dagger=A for this other pairing and there is no birth.
This is a change of admitted pairing, not a coordinate artefact:
under invertible change of coordinates the pairing transforms
congruently, the adjoint transforms by similarity and rank remains
unchanged. More sharply, A_b=[[1,0],[b,2]], b=-1,0,1,
with Euclidean pairing has identical old entire word readouts
CA_b^j=C for all j, and identical spectrum; its derived adjoint
marker CA_b^T e1 equals b. Hence old packets alone cannot even
determine the correct derived return cut if the source is unknown.
Independent source specification/calibration is essential; using a
guessed metric or hidden block to claim target discovery is unsound.

## Evidence and research boundaries

- [Scalar and vector control, calibration certificate](verify.py),
  [frozen result](result.json) use exact integer/Fraction arithmetic.
- [Graph and EMK word/access controls](graph_controls.py),
  [result](graph_result.json) compare finite graph depth and matrix-word
  closure and test constructive isolating words.
- [Adjoint/pairing controls](adjoint_controls.py),
  [result](adjoint_result.json) compare two independent exact closure
  calculations and test inverse, pairing and source obstructions.

Written proofs establish their stated finite-dimensional claims;
finite tests do not establish general laws or external priority.
These constructions generate effective cuts from admitted controls,
relations or the pairing, not new information from a fixed packet.
They do not infer physical actuators, derive a new law of physics,
prove an unrestricted mathematics of creativity, or demonstrate a
mechanism in GPT/Claude. Calibration and implementability remain
independent gates. Prior RD packets, Spectral I/II and MR04 are
unchanged. No deployed hardware or new full Lambda carrier claimed.
