# RD-05 — Recognition stability radius and adaptive cut depth

20 December 2026. Continuation of [RD-04](../rd04/README.md)
at `049b6c337c15e01aa9b8b45f758ece33959a218f`. Earlier RD packets,
Spectral I/II, NSB1, MR04, T31 and T42 remain frozen.
[Full derivations, hypotheses and lineage](THEOREM.md) ·
[Exact verifier](verify.py) · [Replay record](result.json).

## 1. New continuation

Start with the admitted source, target, complementary channel, ordered
word and Smriti. None is replaced by a classical spectrum. Pairings and
perturbation classes are declared. The finite chart is a local adapter;
no universal native Lambda carrier is constructed.

1. **Sharp target-relative recognition radius.** For H=[B,C], target u,
   nuisance n, gamma=min gain of (I-P_range(C)) B. Exact recognition iff
   gamma>0, optimal minimax target error eta/gamma for a calibrated
   packet on the unbounded carrier. Exact radius gamma for
   target-compatible E=K L; unrestricted radius is the minimum gain
   of H, *zero* if H has a nonzero hidden kernel. Norms are declared;
   the unrestricted boundary infimum need not be attained.
2. **Isospectral permanent recognition destruction.** At fixed seam
   reading u and target v, upper-triangular three-role evolution
   A_d=[[rho,a,d],[0,mu,0],[0,0,mu]], a!=0, rho,mu>0, has invariant
   characteristic polynomial (and fixed similarity class). At d=0,
   two observations recover v. At any d!=0, (0,-d/a,1) is invisible
   at EVERY depth while target differs. On bounded |w|<=W, sharp
   calibrated two-read minimax error is
   |d|W/|a|+eta sqrt(1+rho²)/|a| with declared Euclidean noise.
3. **Finite-resolution perturbation and noise threshold.** Exact
   calibrated two-block robust packet gap:
   M_tau=tau min_(||w||=1,||m||<=2R_N/tau)
   [||H(w,m)||-d_T-d_N||m||]_+.
   Recognition of target differences >=tau guaranteed iff M_tau>2eta
   under the stated product state domain, same actual source and
   two independent bounded observation errors. Unknown calibration
   instead compares different admissible persistent source-worlds.
   Individually invertible operators need not be jointly recognizable.
4. **Architecture-independent nonlinear radius.** For a fixed metric
   target and compatible perturbations whose target-increment seminorm
   is bounded in the metric powered by s (0<s<=1), the exact infimum
   radius to cross-target collision is the corresponding lower gain
   gamma_s. This uses the snowflake metric triangle inequality.
   It is not valid to substitute s>1 without other hypotheses.
5. **Scale-dependent last-cut cancellation in the native RD03 witness.**
   Nominal third seam difference 4v^5; allow one declared retained-source
   calibration perturbation e*v0 of the third observer only, |e|<=delta.
   Robust packet gap = [4v^5-2delta*v]_+. The exact critical magnitude
   v_c=(delta/2)^(1/4) separates possible zero gap from nonzero guaranteed
   noiseless separation. Earlier readings remain equal because dynamics
   is unchanged. This is not RD04's distinct perturbation of dynamics.
6. **Finite adaptive recognition.** Persistent candidate worlds, scalar
   closed bounded error, target constant on posterior candidate set as
   terminal condition. Exact decision-tree recursion yields minimum
   worst-case cut depth and retains source identity (no reselecting
   source at each cut).

## 2. Exhaustive finite adaptive control

Enumerate all 2^12=4,096 ordered binary action tables with four worlds
having distinct targets and three available scalar cuts. Static world
states, independent error bound eta=1/4. Fixed bank vs adaptive choice
of the next action, with minimum worst-case cut budget.

| Minimum recognition depth | Fixed bank | Adaptive |
|---|---:|---:|
| 2 | 912 | 1,488 |
| 3 | 768 | 192 |
| Impossible | 2,416 | 2,416 |

576 tables have strict adaptive advantage: 576/1680 (34.29%) among
the recoverable tables. This is a complete finite count of the declared
ordered tables, not independent statistical samples, not a random neural
model, and not an estimate of advantage in actual AI. Independent
structural oracle: four distinct binary signatures are necessary and
sufficient; if they are distinct, a 2/2 first split allows depth 2,
otherwise minimum adaptive depth 3. Verified every table. At eta=1/2
all 4096 tables fail for any adaptive depth since reply 1/2 overlaps
both binary readings; verifier checks the finite budget while the
written argument supplies the infinite-depth obstruction.

Concrete witness Q0=(0,0,1,1), Q1=(1,0,0,0), Q2=(0,0,1,0):
fixed depth 3 vs adaptive depth 2. A separate persistent source sign
calibration example uses worlds (x,s) in {±1}², actions x*s and s,
and target x. Keeping the source sign s persistent makes two cuts
sufficient, while the product alone is not target faithful.

## 3. Reproducibility

Python 3.12, standard library only, exact Fraction algebra:

    python3.12 -IB research/recognition_dynamics/rd05/verify.py --check

Write and read-only check passed. Categories overlap where noted:
54 linear quotient/noise controls, 72 compatible radius controls,
36 arbitrary-small nuisance leakage controls; 24 isospectral source
families and 600 future-word collision checks; 144 two-read minimax
controls, 324 sector pointwise and 324 finite-resolution margin
controls; 3 unknown-calibration collisions, 9 finite metric increment
controls, 60 retained-source calibration scale controls; 4096
adaptive tables and their 4096 boundary-noise cases, 1 persistent
source calibration control. All exact. No replay of frozen earlier
research packets. Fixture digest
`dcff00ddfc4a3315222f22775f01321cb9fb78764e2c2836ebab869ca0b6f249`.

Root application replay separately PASS (synthetic 15 challenges,
30 examples, 30 reversals, 30 missing inputs, 90 transitions;
digest `76b9913291e2743a9daf37241830673d8f43be2b6d90e03dbc9eea35ca1207e5`).
No field validation. Written proofs and exact finite checks are not
a proof-assistant formalization or external peer review. Full repository
navigation/CI suite unavailable without full checkout; changed local
navigation links checked. No new pretrained-model, GPT/Claude internals,
proof of RH, general intelligence theorem or physical law claim.

## 4. AI gate

Recognition depth is meaningful only relative to a declared target,
admitted source uncertainty, cut bank and precision. The next trained
model study must separately address a fixed learned observer, a
calibrated learned observer, a source-agnostic observer, and adaptive
marker choices under a matched measurement budget. The present
adaptive count is an exact synthetic result, not evidence of a
language-model mechanism. Cases where new nuisance directions,
observer uncertainty, or precision defeat recognition are expected
negative controls, not silently omitted.
