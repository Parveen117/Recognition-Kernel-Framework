# RD-03 — Hyperbolic cut transport, delayed spectral recovery and recognition conditioning

20 December 2026. Continuation of RD-01 and RD-02; not a renaming of Spectral
Blindness I/II or NSB1. Written scoped proofs and exact rational replay below.
No independent expert review, proof-assistant formalization, large-language-model
experiment, or claim of universal intelligence dynamics.

## 0. Source and admission

* [F00-E native cut–iota exponential](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorems/foundation/F00E_NATIVE_EULER_FROM_IOTA_COMPLEX.md).
* [NJC-1 T1/T4/T5](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/native-jacobian-cut-certification/THEOREM.md), and [finite seam generator](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/verified/vault-latex/operator_exponential/main.tex).
* [NSB1 T1/T2](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/nonlinear-spectral-blindness/NSB1_NONLINEAR_SPECTRAL_BLINDNESS.md) and its [Spectral I/II source audit](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/papers/nonlinear-spectral-blindness/SOURCE_AUDIT.md): endpoint/word spectra, target fibres, minimum marker count and coefficient recovery are already established in their respective scopes.
* [MR-04 future-complete linear recognition](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorum/morphic_recognition/04_future_complete_linear_recognition.md): linear future-response kernel, target-relative Smriti.
* [Cut-graded Lambda tower](https://github.com/Parveen117/Recognition-Kernel-Framework/blob/0c25b944ea3cc6073b7340d850aabd0f8b816c98/theorum/42_cut_graded_lambda_jacobian_tower_theorem.md): nested response observers. [RH closure audit](https://github.com/Parveen117/Publications/blob/dc1fa62c971a9d213d10c4f3d7c5233116a0f544/RH_CLOSURE_AUDIT.md): finite reading obstructions under separate source contracts.

The contribution is a selected paired nonlinear family with a hyperbolic
native exponential as its tangent transport: **minimal uniform cut depth,
exact hidden-state decoder, a sharp sign-pair separation exponent, and an
inverse regularity obstruction**. The elementary linear marker exercise is
an adapter, not a replacement or new general spectral recovery theorem.
Related established literature includes Hermann and Krener,
[Nonlinear controllability and observability (1977)](https://doi.org/10.1109/TAC.1977.1101601).
No priority claim for the general concepts of observability, jet lifting,
Cayley transforms, or exponential aliasing.

Take the admitted real two-component cut-complex chart with quarter-turn
R(z)=iota z and conjugation C(z)=bar(z), C R=-R C. Let J=R C. Then J²=I,
R²=-I, RJ=-JR. The fixed and complementary lines have bases e_+=1+iota,
e_-=1-iota; P_±=(I±J)/2. Write z=u e_+ + v e_-, giving the declared
pairing ||z||²=2(u²+v²) in the original plane. Do not identify a plane's
real-linear quarter-turn with a commuting central scalar on a complexified
operator module. The seam observer P_+ has scalar reading u; v is the
complementary reading.

The bounded operator carrier admits J, R, their finite compositions and
the polynomial cross-transfer below. A retained state of a typed fixed
operator word is (source z0, word, ordered states z0,...,zn, endpoint zn).
Appending an admitted action adds its label and its evaluated endpoint.
The endpoint specialization pi_0 forgets ordered Smriti and satisfies
pi_0(Lift_T s)=T(pi_0(s)); iteration proves compatibility for every finite
word. The positive pairing, complementary channel and operator parameters
remain typed before specialization. The seam observation O(z)=u is a
further readout, not pi_0 itself. Update index counts word length, not
physical time, training time or full Lambda differential depth. This is a
local admitted operator carrier, not a completed universal compass/lambda
carrier or a derivation of neural architecture.

## 1. Native conjugate exponential

J(z)=iota bar(z), so J²(z)=iota conjugate(iota bar(z))=z. Splitting the
absolutely convergent finite-dimensional factorial exponential into its
odd/even powers gives

    exp(theta J)z = z cosh(theta) + iota bar(z) sinh(theta)
                  = rho u e_+ + rho^(-1) v e_-,   rho=exp(theta)>0.

This is an **operator exponential acting on z**, not the ordinary scalar
exp(iota bar(z)). The latter is a different analytic function. A circular
flow exp(theta R) preserves the original norm; the hyperbolic J flow
preserves uv but not in general the original positive norm. A seam-only
observer of every iterate of diag(rho,1/rho) cannot recover v.

In the original real coordinates, X=aR+bJ=[[0,b-a],[a+b,0]]. Put
s=a+b, t=b-a, delta=st=b²-a². Then X²=delta I; exp(hX)=C_delta(h)I+
S_delta(h)X by even/odd coefficients (NJC-1 T4). Circular, hyperbolic and
nilpotent sectors correspond to delta<0, >0, =0. Elliptical trajectories
are non-isometric coordinate realizations within the circular sector, not
a fourth sign of delta.

## 2. Linear one-marker recovery, and its failure at the zero product

The characteristic polynomial is w²-delta. It forgets the signed channel
factors s,t. On delta!=0, the bottom-left marker s gives t=delta/s and hence
a=(s-t)/2, b=(s+t)/2. On delta=0,s=0, t is arbitrary; the other signed
marker repairs this blindness. When delta=0,s!=0, t=0 is determined.
If only |s| is retained, orientation is not recovered in general. This is
reconstruction of a generator in a given frame, not arbitrary similarity
class identification. At known delta, a nonzero S_delta(h) identifies the
marker from exp(hX); S_delta(h)=0 makes the full endpoint identical across
that same-delta fibre. Unknown circular frequencies also have periodic
trace aliases even at nonzero S_delta(h).

For exact finite transport replace potentially aliased exponential sampling
by the declared Cayley step Q_h=(I-hX)^(-1)(I+hX), h!=0,
1-h²delta!=0. A rational calculation gives

    Q_h=((1+h²delta)I+2hX)/(1-h²delta),
    delta=(tr Q_h-2)/(h²(tr Q_h+2)),
    s=(Q_h)21 (1-h²delta)/(2h).

The denominator tr Q_h+2 cannot vanish on the admitted domain. With the
same delta, both markers recover X even on the nilpotent boundary. The
Cayley step is not asserted to be exp(hX). For independently noisy delta',s'
with |s|>=k>0, |s'-s|<=k/2 and |delta'-delta|<=eta_delta, the complementary
error obeys

    |delta'/s' - delta/s| <= 2 eta_delta/k + 2 |delta| |s'-s|/k².

Proof: subtract ratios, use |s'|>=k/2. This quantifies loss of conditioning
at the selected marker zero. A true nonzero marker or additional typed
probe is required; small denominators are not silently thresholded.

## 3. Nonlinear extension of the native exponential

Fix real alpha,beta !=0, even integer q>=2, integer m>=2, rho>0, and the
following selected same-source simultaneous cross-coupling:

    F(u,v) = (rho u+alpha v^q, rho^(-1) v+beta u^m).

Both cross-terms use the PRE-step state. This is an admitted nonlinear
operator, not a claim that it is the flow of J or a uniquely selected law.
The tangent transport is exp(theta J), theta=log(rho). Cross-terms vanish
at the origin and have order >=2. A rational rho is an exact algebraic
multiplier, not a measured physical clock.

**Spectral inheritance (NSB1).** F fixes zero and DF(0)=diag(rho,1/rho).
In the finite local quotient R[u,v]/(u,v)^(n+1), the pullback of a homogeneous
monomial u^i v^j modulo higher degree has coefficient rho^(i-j). Thus the
jet pullback is triangular by degree with characteristic polynomial

    product_(i,j>=0, i+j<=n) (w-rho^(i-j)).

For rho=1 every eigenvalue is one. Neither alpha nor beta appears. This
is the origin-based finite jet characteristic polynomial, not the full
matrix, Jordan structure, singular values, arbitrary-point Jacobian, or
infinite-dimensional Koopman spectrum. The result reuses NSB1 T1.

## 4. RD03-T1 — exact minimal nonlinear recognition depth

Define O_N(u,v)=(u_0,...,u_N), where (u_k,v_k)=F^k(u,v) and u=u_0,
v=v_0. On the whole real plane, known fixed alpha,beta,rho,q,m as above,
O_3 is injective and O_2 is not. Therefore **three successive updates are
necessary and sufficient for globally exact state recognition** in this
particular observation class. No assertion of minimum across arbitrary
markers or alternative observations is made.

Proof. From u_0,u_1 obtain |v|=((u_1-rho u_0)/alpha)^(1/q). If zero, the
state is already determined. Otherwise there are exactly two candidates,
+v and -v with v>0. Define D_q(w,d)=(w+d)^q-(-w+d)^q. The binomial theorem
gives

    D_q(w,d)=2 sum_(j odd,1<=j<=q-1) binom(q,j) w^j d^(q-j).

For real w,d both nonzero every term has the sign of wd: q even and j odd.
Hence D_q!=0 and |D_q(w,d)|>=2q |w|^(q-1)|d|.

If u_0!=0, set d_0=beta u_0^m!=0. The candidates at step 1 have common
u_1 and hidden readings ±rho^(-1)v+d_0. The step-2 seam difference is
alpha D_q(rho^(-1)v,d_0)!=0. If u_0=0, then d_0=0 and u_1=alpha v^q!=0.
They share u_2, but at step 2 the hidden readings are
±rho^(-2)v+d_1, d_1=beta(alpha v^q)^m!=0. Their step-3 seam difference is
alpha D_q(rho^(-2)v,d_1)!=0. Compare the exact observed packet against
the two predicted packets to select the sign. On any u_0=0,v>0 the two
states have equal u_0,u_1,u_2, proving necessity. QED.

If alpha=0 the seam is completely insensitive to v forever; if beta=0
the sign of v remains invisible forever (q even). These are distinct
nonrecoverable counterfamilies. The linear exponential alone is also
blind to the complementary state. Nonzero nonlinear coupling repairs the
chosen fibre, not all possible observer-target pairs.

## 5. RD03-T2 — exact suppression exponent and conditioning

For the sign pair x_+=(0,v), x_-=(0,-v), v>0 and the same admitted source,
only the final component of O_3 differs. Let N=q(m+1)-1. The exact binomial
formula in T1 gives

    u_3(x_+)-u_3(x_-)
      = 2q alpha^(m+1) beta rho^(-2(q-1)) v^N + higher powers of v,
    |u_3(x_+)-u_3(x_-)|
      >= 2q |alpha|^(m+1)|beta| rho^(-2(q-1)) v^N.

All terms have the same sign; the leading power comes from j=q-1, and
the other odd j have strictly higher powers qm(q-j)+j. Therefore the
sign pair's leading order is exactly N, not merely a small numerical
coefficient. q=2,m=2 gives N=5 and for rho=1 the difference is exactly
4 alpha^3 beta v^5. Arbitrarily large odd suppression orders are possible
within the family; there is no uniform fixed fifth-order law for AI.

The lower bound extends uniformly over sign pairs with a common arbitrary
u_0. Set d_0=beta u_0^m, d_1=beta u_1^m, B=max(|u_0|,|u_1|). Since
u_1-rho u_0=alpha v^q, B>=|alpha|v^q/(1+rho). Put
c=min(rho^(-(q-1)),rho^(-2(q-1))). Then

    Delta u_2=alpha D_q(rho^(-1)v,d_0),
    Delta u_3-rho Delta u_2=alpha D_q(rho^(-2)v,rho^(-1)d_0+d_1),
    max(|d_0|,|rho^(-1)d_0+d_1|)>=|beta| B^m/(1+rho^(-1)).

Apply the D_q lower bound to both terms and the triangle inequality:

    ||O_3(u_0,v)-O_3(u_0,-v)||_infty >= C v^N,
    C=2q |alpha|^(m+1)|beta| c / ((1+rho)^(m+1)(1+rho^(-1))).

Here max(|Delta u_2|, |Delta u_3-rho Delta u_2|) <= (1+rho) max(|Delta u_2|,|Delta u_3|).
The exponent is sharp for uniform power separation over these sign pairs
near zero because the origin-axis pair has asymptotic order exactly N.
This is NOT a bound for arbitrary independently perturbed pairs.

With independent bounded measurement error epsilon per component, the
sign pair is guaranteed distinguishable when its separation exceeds
2 epsilon; if its separation is <=2 epsilon, the two closed observation
error boxes intersect and no decoder can universally resolve that pair.
For a known paired candidate magnitude, C v^N>2 epsilon is sufficient.
Noisy inversion of unknown magnitude requires separate analysis.

**No inverse Lipschitz near origin.** The state distance of the axis pair
is 2v in the chart infinity norm, whereas observation distance is O(v^N).
If a uniform inverse Holder bound with exponent h>0 held on a neighborhood
of zero, 2v<=K O(v^(Nh)) would imply h<=1/N. In particular no locally
uniform Lipschitz inverse exists. This establishes an upper bound on
possible Holder exponents, not existence at 1/N for arbitrary pairs.

This is a precise separation between exact recognition, recovery depth,
and robust recognition. Spectra remain unchanged while both depth and
conditioning depend on retained cross-channel information. It is not a
Lyapunov stability result.

## 6. RD03-T3 — parameter identification is a different target

If rho,q,m are known but alpha,beta are not, prescribe known probes
(u_0,v_0)=(1,1),(1,-1). Their common u_1=rho+alpha identifies alpha.
If alpha!=0, the u_2 difference divided by alpha is D_q(rho^(-1),beta),
a strictly increasing surjection of beta onto R: for w>0 its derivative
q[(d+w)^(q-1)-(d-w)^(q-1)] is strictly positive (odd power is strictly
increasing), and the leading d power is odd with positive coefficient.
Hence exactly one beta fits. For q=2, beta=rho Delta u_2/(4 alpha).
If alpha=0, all seam trajectories are independent of beta, so no number
of seam-only probes recovers beta. Parameter recovery uses *known* probe
states; T1 uses known parameters and unknown state. Neither is implied
by the spectrum. The proof does not claim a minimal experiment across
all possible probes.

## 7. Research dock and falsification

RD-02's spectral closure and forecast experiment is unchanged. T1/T2 give
a distinct question: can a declared early-layer marker and ordered later
readouts recover target-relevant distinctions missed by an eigenvalue
baseline, and how large is the conditioning cost? The witness family is
synthetic. Follow-up should use an accessible trained model, a fixed
intervention at a declared internal chart, held-out probe pairs, compared
activation/Jacobian/singular-value and linear-decoder baselines, and
matched-depth preserved-order versus shuffled-order controls. Freeze
protocols before held-out evaluation; report nonrecoverable classes and
noise margins. A positive synthetic or open-model outcome would not
establish the mechanism of proprietary GPT/Claude or a universal law.

Run with Python 3.12 only:

    python3.12 -IB research/recognition_dynamics/rd03/verify.py --check

The [result](result.json) binds this proof text and verifier bytes. Finite
rational fixtures, including negative and aliasing controls, test the
identities above; the written arguments, not a finite enumeration, supply
the all-real scope. The source-pinned predecessor packets are not replayed.
