# RD-04 — Analytic cut transfer and spectrally invisible leakage

Continuation of RD-03 at RKF commit
`3c4b47989c36e950a13237385b010a2314836419`. The existing NSB1 spectral
theorem is reused, not re-proved. Eigenvalue/jet equality is not identity
of operators. The new results below are local to a specified analytic
operator family. Related analytic observability theory is established;
no general priority or universal law of intelligence claim.

## A. Native chart and retained word

Use the RD-03 conjugate reflection J(z)=iota conjugate(z), J²=I,
fixed and complementary basis e_±=1±iota, and the declared positive
pairing. A point is z=u e_++v e_-. The linear carrier flow exp(theta J)
has seam factors rho and rho^(-1), rho>0. Admit an ordered polynomial
or analytic cross-transfer as an additional typed action, with both
components evaluated on the PRE-step point:

    T(u,v)=(rho u+f(v),rho^(-1)v+g(u)).

f and g are real analytic on a neighborhood of zero and vanish there.
For sufficiently small initial points the first three updates remain
in that neighborhood by continuity and T(0)=0. Lift T to (source,
ordered operator word, full endpoint history, endpoint) by appending
the new state. Endpoint specialization commutes with T by construction
and therefore with finite words. Seam observation O(u,v)=u is a further
readout of the declared positive chart; it is NOT the full state, native
time, or a definition of clock-free differentiation. Derivative order,
word depth, and optimizer step are separate quantities. The analytic
layer is an admitted local operator adapter, not a complete universal
lambda/compass construction and not forced by the earlier framework.

## B. Exact analytic extension of RD-03 suppression

Assume f is even with f(v)=a v^q+O(v^(q+2)), a nonzero, even q>=2,
and g(u)=b u^m+O(u^(m+1)), b nonzero, integer m>=2. For two axis points
(0,v),(0,-v) with small positive v, their seam readings at word depths
0,1,2 coincide exactly. At step 1, common u_1=f(v), hidden states
±rho^(-1)v; step 2, common u_2=rho f(v)+f(rho^(-1)v), hidden states
±w+d, w=rho^(-2)v and d=g(f(v)).

Consequently Delta u_3=f(w+d)-f(w-d). As v tends to 0, d/w tends to 0
and d=b a^m v^(qm)(1+o(1)). Taylor expansion of analytic f' at zero gives
f'(x)=q a x^(q-1)(1+o(1)). The mean value theorem on the interval from
w-d to w+d yields Delta u_3=2d f'(w+xi) for a xi with |xi|<=|d|.
Thus

    Delta u_3 = 2 q b a^(m+1) rho^(-2(q-1))
                  v^[q(m+1)-1] (1+o(1)).

The coefficient is nonzero. For all sufficiently small v>0 the two
candidates can be separated at exactly depth three by noiseless seam
readout; for small v the magnitude is bounded below by half and above
by twice the leading absolute expression. This extends the polynomial
axis sign-pair law to analytic transfers; unlike RD-03's specific
polynomial global decoder, this is NOT a global inverse for all initial
points or an existence theorem for a Holder inverse. Necessity of depth
three here is for this known sign pair and this specified seam. The
full incoming state visibly carries its sign at depth zero.

## C. Structural instability under spectrally invisible perturbations

For any odd integer p>=1, let f_e(v)=f(v)+e v^p, e!=0. For p=1
the origin Jacobian changes its upper right entry; for p>=3 it is
unchanged. Since g'(0)=0, the origin Jacobian is always triangular with
diagonal rho,rho^(-1). The characteristic polynomial, and by NSB1 all
finite formal origin jet characteristic polynomials, coincide exactly
for every e,p. The perturbation is arbitrarily small on a fixed bounded
local chart (all derivatives at any fixed finite order also converge
as e tends to zero); nevertheless its first step distinguishes the
pair by 2 e v^p exactly. If p<N=q(m+1)-1, this first-cut signal overtakes
the clean unperturbed three-cut signal at sufficiently small v.
In leading-order comparison the crossover magnitude is

    v_cross = (2 |e|/|K|)^(1/(N-p)),
    K=2 q b a^(m+1) rho^(-2(q-1)).

This compares the perturbed first readout to the UNPERTURBED third
readout asymptotically; it does not claim the perturbed third reading
has the clean coefficient or no other cancellations. It is not a new
global exponent law for arbitrary neural nets. In particular, even an
identical full origin tangent (p>=3) does not protect the delayed
recognition order. The symmetry (evenness), rather than the eigenvalue
list, is load-bearing.

At any axis point (0,v), g'(0)=0, so the local Jacobians are upper
triangular with the same diagonal; the local characteristic polynomial
is independent of v. For even f, f' is odd, so the squared singular
spectra agree for the +/-v pair (trace J^TJ and det(J)^2 agree). The
free odd perturbation may change singular spectra. An equality claim
for arbitrary points off the axis or arbitrary observer choices
would be false.

## D. Recovery versus perturbation, beyond a renamed blindness theorem

In the known two-candidate model an infinity-norm seam-packet distance
d permits guaranteed distinction under componentwise error epsilon
iff d>2 epsilon. This follows from disjoint vs intersecting closed
error boxes. An early leak can actually make a sign easier to read,
while changing the intended dynamics; it need not improve task truth
or mean the model learned the intended operator. Exact agreement of
spectra cannot certify fidelity to the desired relation. Conversely
a small one-step state loss cannot certify parity to the precision
required at tiny signal scales. The declared analytic EVEN, TANGENT
and FREE learning experiment tests these distinctions in a bounded
synthetic task, with independent neural task control separately.

Proposed application to wider AI: test the observation kernel's
stability under a specified family of perturbations before inferring
an information-emergence law from a delayed readout. Such a mechanism
in a pretrained language model remains open.
