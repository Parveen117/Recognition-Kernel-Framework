# RD-02: spectral recognition closure on a finite modular-addition chart

**Status:** written finite-dimensional mathematical identity and exact rational/cyclotomic controls. This is an application of standard group averaging, Fourier diagonalization, Parseval and Euclidean energy estimates to a Recognition Dynamics diagnostic. No claim of new Fourier theory, a complete native lambda/compass lift, identification of a neural circuit, or a universal law of intelligence.

## 1. Carrier, projection, and closure energy

Fix an integer \(p\ge2\) (primality is unnecessary). Let \(G=\mathbb Z_p\times\mathbb Z_p\) act on a real output tensor \(X(a,b,c)\) with all indices in \(\mathbb Z_p\). Its rows may be probabilities or real scores (e.g. row-centered logits). Define

\[
(T_{r,s}X)(a,b,c)=X(a+r,b+s,c+r+s).
\]

This is an output action, not an assumed action on hidden activations or weights. All coordinates are modulo \(p\). We retain the ordered input pair and the two typed operand shifts; the task-supplied relation fixes the output shift. Use the row energy inner product

\[
\langle X,Y\rangle_r=\frac{1}{p^2}\sum_{a,b,c}X(a,b,c)Y(a,b,c).
\]

Define the de-rotated tensor and mean offset profile

\[
Q(a,b,k)=X(a,b,a+b+k),\qquad
\bar q(k)=\frac1{p^2}\sum_{a,b}Q(a,b,k).
\]

The de-rotation is a coordinate permutation, hence isometric. The group-average map is

\[
\Pi X=\frac1{p^2}\sum_{r,s}T_{r,s}X,\qquad
(\Pi X)(a,b,c)=\bar q(c-a-b).
\]

The second equality follows by substituting the bijection \((a',b')=(a+r,b+s)\). Since the translations are orthogonal and their inverses enumerate the same group, \(\Pi\) is self-adjoint. Finite-group composition gives \(\Pi^2=\Pi\) and \(T_g\Pi=\Pi\). Its image is the invariant space (every invariant tensor is fixed by \(\Pi\)). Thus \(\Pi X\) uniquely minimizes squared distance to \(X\) among all invariant tensors.

Let \(R^2=\|X-\Pi X\|_r^2\) and define the full-group squared closure defect by averaging over the admissible shifts. Expanding the squared norm yields the exact identity

\[
\boxed{\frac1{p^2}\sum_{r,s}\|T_{r,s}X-X\|_r^2
=2\|X-\Pi X\|_r^2.}
\]

Indeed each translated norm equals \(\|X\|_r\), and the average cross term is \(\langle\Pi X,X\rangle_r=\|\Pi X\|_r^2\). In the de-rotated chart, \(R^2\) is exactly the mean squared row dispersion about \(\bar q\). This measures recognition *closure*, not correctness.

## 2. Fourier resonance and two elementary generators

Use the conventional unitary three-dimensional complex DFT

\[
\widehat X(u,v,w)=p^{-3/2}\sum_{a,b,c}X(a,b,c)
e^{-2\pi i(ua+vb+wc)/p}.
\]

Changing variables in a translated tensor shows that its Fourier coefficient is multiplied by

\[
e^{2\pi i((u+w)r+(v+w)s)/p}.
\]

Averaging over the two shifts kills every coefficient except on the resonance line

\[
\boxed{u+w=0,\quad v+w=0\pmod p.}
\]

The invariant tensor need not encode the *correct* target: it can have any offset profile. Parseval with our row-energy convention (the unitary DFT uses unnormalized full-grid energy) gives

\[
R^2=p^{-2}\sum_{(u+w,v+w)\ne(0,0)}|\widehat X(u,v,w)|^2.
\]

For the elementary-generator energy

\[
E=\|T_{1,0}X-X\|_r^2+\|T_{0,1}X-X\|_r^2,
\]

the corresponding eigenvalue at a mode is

\[
4\sin^2\!\left(\frac{\pi(u+w)}p\right)+
4\sin^2\!\left(\frac{\pi(v+w)}p\right).
\]

On a nonresonant mode, at least one summand is at least \(4\sin^2(\pi/p)\), while their sum is at most 8. Therefore

\[
4\sin^2(\pi/p)R^2\le E\le 8R^2.
\]

The lower gap is attained by a real combination of conjugate modes with \(u+w=\pm1\) and \(v+w=0\). For even \(p\), the upper factor 8 is attained by the two Nyquist-mode mismatches; for odd \(p\) it is only a uniform upper bound. In particular, zero defect of both elementary generators is equivalent to exact full-group closure, as they generate \(G\).

Our certificate checks the projection and equations in rational arithmetic. To test the Fourier selector without numerical roots it evaluates the group character sums as integer polynomials reduced modulo the cyclotomic polynomial \(\Phi_p\). For elementary-generator inequalities it uses exact rational gaps for \(p=2,3,4,6\), the weaker rational consequence \(4\sin^2(\pi/p)\ge16/p^2\) otherwise, and rational extremizers at the former values. The general sine-gap identity is established by the written Fourier proof; it is not claimed to be separately evaluated as an exact irrational number for every \(p\).

## 3. Anchored margin: conditional bridge to unique recognition

Suppose the target is \(c=a+b\). The projected profile has margin

\[
\gamma=\bar q(0)-\max_{k\ne0}\bar q(k).
\]

Assume \(\gamma>0\). If a raw row ties or prefers a competing label \(k\ne0\), then \(Q(a,b,k)\ge Q(a,b,0)\). Writing \(d=Q(a,b,\cdot)-\bar q\),

\[
\gamma\le d_k-d_0\le\sqrt2\,\|d\|_2.
\]

The first inequality uses the definition of the margin; the second is Cauchy–Schwarz. Each failed unique recognition therefore contributes at least \(\gamma^2/2\) to the row-summed squared dispersion. If \(f\) is the fraction of rows failing unique recognition (wrong or tied),

\[
\boxed{f\le\min\left(1,\frac{2R^2}{\gamma^2}\right)
\le\min\left(1,\frac{2E}{4\sin^2(\pi/p)\gamma^2}\right).}
\]

The two-coordinate crossing inequality can be attained exactly on a tie by transferring \(\gamma/2\) from the correct coordinate to the competitor. This is sharp at the row level, not an assertion that the population bound is attained for all projections. Positive orientation of the offset profile is essential; if \(\gamma\le0\), the above correctness bound is not reported. A tied argmax is explicitly unsuccessful even if a particular tie-breaking convention returns the correct class.

A constant wrong offset \(d\ne0\), namely \(X(a,b,c)=\mathbf1[c=a+b+d]\), lies entirely on the resonance line and has zero group and generator defect. Yet its unique-recognition failure fraction is one. Likewise the uniform probability tensor has zero defect but no uniquely recognized output. These counterexamples prohibit a law equating closure with correctness or intelligence. They also separate RD-02 from an unanchored certainty claim: closure must be joined with the correctly oriented margin (or separately justified anchor).

When the full grid is used, \(\bar q\) explicitly uses the known task relation and every output row. The analytic bound then certifies that finite population, not an unobserved input, external reality, or correctness learned without the task relation. RD-01's anchored graph bound is a different metric and allows verified local error budgets; do not silently identify the two.

## 4. Empirical interpretation and intervention boundaries

Frequency energy and closure are output-level diagnostics. Even a perfect line spectrum cannot determine the internal causal mechanism or identify a coordinate-dependent hidden representation. The learned model need not implement a Fourier algorithm merely because its full output tensor has the correct symmetry.

Applying \(\Pi\) at inference removes off-line Fourier components and enforces the task's declared symmetry. Conversely \(I-\Pi\) isolates the nonresonant residue. This is a deterministic output intervention on the finite grid: it imports the known group structure and potentially uses held-out input rows in the group average. It must be labeled as transductive/descriptive rather than inductive training or blinded held-out prediction. To evaluate future recognition diagnostics without holdout access, restrict measurements to a frozen diagnostic split and compare to ordinary loss/accuracy and standard Fourier baselines using the same information. A model trained without task-imposed projection is separately required for empirical learning conclusions.

No full native lambda-space or EMK identification is claimed. The finite ordered relation action and its readout are an explicitly admitted application chart; the quotient removes visible defect relative to that chosen relation, not every possible hidden distinction.

## 5. Exact replay

From this directory under Python 3.12:

```sh
python3.12 -B rd02_exact.py --verify rd02_exact_result.json
```

The certificate binds both the executable and this derivation with SHA-256, plus canonical payload, case tensors and projected tensors. It checks permutation composition, independently computed projection via direct group average and de-rotation, invariant/idempotent projection, orthogonality/Pythagorean identity, group-energy identity, generator bounds and exact rational witnesses of sharpness, positive-margin bounds, and negative/degenerate cases. Seeded probability and centered-logit cases are synthetic; finite checks accompany, rather than substitute for, the proof.
