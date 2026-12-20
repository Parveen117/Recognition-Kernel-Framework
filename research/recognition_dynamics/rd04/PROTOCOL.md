# RD-04 locked protocol — learned seam transfer

20 December 2026. Lock before running seed evaluation. This is synthetic
one-step supervision of small differentiable neural operators; not a
language model or independent verification of a reality claim.

Hypothesis: the RD03 fifth-order sign suppression survives in trained
analytic transfer functions only if parity and low-order structure are
retained. In an unconstrained learned transfer, a spectrally invisible odd
leak can reveal the hidden sign earlier. Exact origin spectra do not
establish a delayed recognition law.

## Design

Source: F(u,v)=(rho*u+a*v^2,rho^-1*v+b*u^2), rho=1.2, a=0.8, b=0.65.
Declare a fixed readout u, retained state (u,v), real analytic one-step
cross-channel MLP maps:

    F_hat(u,v)=(rho*u+f(v),rho^-1*v+g(u)).
    H(x)=sum_{i=1}^{16} w_i tanh(k_i*x+b_i).

All variants fit both transfers from the same 512 independent uniformly
sampled states in [-0.8,0.8]^2 per seed, with one-step full-state MSE.
For every variant g=even(H)-H(0). f labels:
  FREE: H(x)-H(0) (f'(0) unrestricted).
  TANGENT: H(x)-H(0)-x H'(0).
  EVEN: (H(x)+H(-x))/2-H(0).

Even g implies g'(0)=0, so all variants' origin Jacobians are triangular
with diagonal rho,1/rho, irrespective of f'(0). TANGENT and EVEN have
identical full origin Jacobian, and FREE has identical characteristic
polynomial. By NSB1 finite origin jet characteristic polynomials agree.
These are architecture-declared invariants, not discoveries about an
unconstrained arbitrary MLP. Projection changes computation, not the
trainable parameter count: all use 96 scalar parameters across two MLPs.
Regularization and identical initialization/seed, fixed 3200 minibatch
Adam updates, batch 128, lr .015. Same training samples and minibatch
indices; no tuning after seed evaluation. Separate evaluation data,
held-out seeds 301..308. Float64 NumPy, one BLAS thread.

For each seed and variant, report full next-state RMSE and three-step
rollout RMSE on 512 independent test states in the same initial range,
training loss, derivative/coefficients at origin, trajectory recovery
diagnostics. No filtering or discarding failed runs. Also evaluate exact
source F and a *linear-only* baseline. Formal exponent diagnostic on
predeclared paired axis initial conditions (0,±v), v in
[.00625,.0125,.025,.05,.1,.2,.4]; use the four smallest for exponent fits
(log-log least squares). If any required gap is exactly zero/undetectable
under float64 1e-15 absolute floor, mark slope unavailable; do not add
epsilon to fit. Distinguish first-step gap, third-step gap and max seam
gap over 0..3. In the model with even f, first and second gap exactly
zero algebraically; fit third-step slope. All variants high precision
coefficients derived analytically from tanh derivatives at zero via
Taylor recurrence; slope fit is descriptive, not a certificate.

Origin char-polynomial features constant, and initial local characteristic
polynomials for all axis sign-pairs equal because g'(0)=0. Measure at
each depth local trace/determinant (linear eig-summary) and singular
trace/determinant-squared (two-dimensional squared-singular summary).
These diagnostics have distinct units, compare equality descriptively
only (absolute tolerance 1e-10); do not treat different numerical
scales as accuracy improvement. For EVEN, same-axis magnitude pairs
also have equal singular spectra exactly. Full-state v difference
2v at depth zero is a positive control. Single-cut delay is not
unavailability of sign to all observers.

For each variant and seed, bounded seam noise epsilon=1e-8 and 1e-5,
count known-candidate separation pairs passing the exact >2epsilon
criterion for cumulative depth k=0..3; pure linear-only source cannot
recognize axis sign by its seam. This is separability for a known pair
in the exact model, with numerical computation of distances; not noisy
state reconstruction in arbitrary unknown data. Record corresponding
full-state oracle at depth 0.

Intervention: same learned EVEN f,g weights; replace g by zero (hidden
feedback cut), and replace f by FREE projection of its stored weights
(symmetry removal, not equal output fit). Record sign gaps, one-step
RMSE change, and origin tangent spectrum equality; second intervention
is diagnostic leakage, not fair trained comparator. No target labels
used for selection of intervened weights.

Primary criteria declared before run:
* 8/8 EVEN runs with finite third-step slope within [4.7,5.3] and first/
  second pair separation <=1e-14; EVEN g-deletion all cumulative gaps <=
  1e-14; otherwise fail.
* FREE or TANGENT: at least 6/8 runs respectively with finite first-step
  exponent in [.7,1.3] or [2.7,3.3] and at least one v with first-step gap
  >2e-8. Otherwise fail for that model family.
* all variants fit held-out one-step RMSE <=0.025; if not, do not present
  the comparison as matched-quality. Report held-out rollout errors and
  differences as limitations even if this gate passes.

These tests concern a deliberately chosen function family; no universal
AI law, no GPT/Claude inspection and no real-world accuracy evaluation.
Separate independent trained residual-network control is documented in
its own subdirectory and protocol.
