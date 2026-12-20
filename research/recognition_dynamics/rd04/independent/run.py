"""Independent residual learned parity control (Python 3.12 only)."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
if sys.version_info[:2] != (3, 12):
    raise RuntimeError("Run under Python 3.12 only")
import numpy as np

HERE = Path(__file__).resolve().parent
SEEDS = (141, 142, 143, 144, 145)
D, L, C = 8, 5, 1.5

def paired(rng: np.random.Generator, n: int):
    plus = rng.uniform(-1, 1, size=(n, D))
    s = rng.choice((-1.0, 1.0), size=n)
    plus[:, 0] = s * rng.uniform(.35, 1, size=n)
    plus[:, 1] = s * rng.uniform(.35, 1, size=n)
    minus = plus.copy()
    minus[:, 1] *= -1
    return np.concatenate((plus, minus)), np.r_[np.ones(n), -np.ones(n)]

def forward(x, weights, biases, jac=False, start=0):
    h = x
    hs, acts, js = [x], [], []
    if jac:
        js.append(np.broadcast_to(np.eye(D), (len(x), D, D)).copy())
    for w, b in zip(weights[start:], biases[start:]):
        a = np.tanh(h @ w + b)
        acts.append(a)
        h = h + C*a
        hs.append(h)
        if jac:
            local = np.eye(D) + C * (1-a*a)[:, :, None] * w.T
            js.append(local @ js[-1])
    return hs, acts, js

def train(seed):
    trng = np.random.default_rng(seed + 10000)
    irng = np.random.default_rng(seed + 20000)
    srng = np.random.default_rng(seed + 30000)
    tx, ty = paired(trng, 2048)
    weights = [irng.normal(0, .22, size=(D,D)) for _ in range(L)]
    biases = [np.zeros(D) for _ in range(L)]
    params = weights + biases
    m1 = [np.zeros_like(p) for p in params]
    m2 = [np.zeros_like(p) for p in params]
    before = forward(tx, weights, biases)[0][-1][:, 0]
    for t in range(1, 1601):
        ids = srng.choice(len(tx), 128, replace=False)
        x, y = tx[ids], ty[ids]
        hs, acts, _ = forward(x, weights, biases)
        dh = np.zeros_like(hs[-1])
        dh[:,0] = -y / (1 + np.exp(y * hs[-1][:,0])) / len(y)
        dw, db = [None]*L, [None]*L
        for l in range(L-1,-1,-1):
            dz = C * (1-acts[l]*acts[l]) * dh
            dw[l] = hs[l].T @ dz
            db[l] = dz.sum(axis=0)
            dh = dh + dz @ weights[l].T
        for p, g, m, v in zip(params, dw+db, m1, m2):
            m[:] = .9*m + .1*g
            v[:] = .999*v + .001*g*g
            p -= .008 * (m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
    after = forward(tx, weights, biases)[0][-1][:,0]
    return weights,biases, {"before": metrics(before,ty),"after":metrics(after,ty),
                             "loss": float(np.logaddexp(0,-ty*after).mean())}

def metrics(s,y):
    n = len(y)//2
    gap = s[:n]-s[n:]
    return dict(accuracy=float(np.mean((s>=0)==(y>0))),
                pair_rank=float(np.mean((gap>0)+.5*(gap==0))),
                pair_strict=int((gap>0).sum()), pair_tied=int((gap==0).sum()),
                mean_abs_gap=float(np.mean(np.abs(gap))), mean_gap=float(gap.mean()))

def ridge(x,y,z):
    mean=x.mean(axis=0)
    sd=x.std(axis=0)
    sd=np.where(sd<1e-10,1,sd)
    a=(x-mean)/sd
    b=(z-mean)/sd
    w=np.linalg.solve(a.T@a/len(a) + .01*np.eye(a.shape[1]), a.T@(y-y.mean())/len(a))
    return b@w+y.mean()

def features(h,j):
    eig = np.sort_complex(np.linalg.eigvals(j))
    return dict(observer=h[:,0:1], full=h, eigenvalue=np.c_[eig.real,eig.imag],
                singular=np.linalg.svd(j,compute_uv=False), oriented=j.reshape(len(h),-1))

def experiment(seed):
    weights,biases,training = train(seed)
    px,py=paired(np.random.default_rng(seed+40000),1024)
    ex,ey=paired(np.random.default_rng(seed+50000),1024)
    ph,_,pj=forward(px,weights,biases,jac=True)
    eh,_,ej=forward(ex,weights,biases,jac=True)
    depths=[]
    for l in range(L+1):
        pf,ef = features(ph[l],pj[l]), features(eh[l],ej[l])
        probes={k:metrics(ridge(pf[k],py,ef[k]),ey) for k in pf}
        depths.append(dict(depth=l,fixed=metrics(eh[l][:,0],ey),**probes))
    n=len(ey)//2
    assert np.all(ex[:n,0]==ex[n:,0]) and np.all(ex[:n,1]==-ex[n:,1])
    assert np.all((ex[:,0]*ex[:,1]>0)==(ey>0))
    interventions=[]
    base_s=eh[-1][:,0]
    for l in range(1,L):
        hp,hn=eh[l][:n],eh[l][n:]
        delta = hp[:,0]-hn[:,0]
        swap=hn.copy()
        swap[:,0]+=delta
        control=hn.copy()
        control[:,(l+1)%D]+=delta
        assert np.allclose(np.linalg.norm(swap-hn,axis=1),
                           np.linalg.norm(control-hn,axis=1),rtol=1e-14,atol=1e-14)
        s=forward(swap,weights,biases,start=l)[0][-1][:,0]
        c=forward(control,weights,biases,start=l)[0][-1][:,0]
        lesion=eh[l].copy()
        mid=(hp[:,0]+hn[:,0])/2
        lesion[:,0]=np.r_[mid,mid]
        ls=forward(lesion,weights,biases,start=l)[0][-1][:,0]
        interventions.append(dict(depth=l,control_coordinate=(l+1)%D,
                     displacement_rms=float(np.sqrt(np.mean(delta**2))),
                     matched_patch_increase=float(np.mean(s-base_s[n:])),
                     control_patch_increase=float(np.mean(c-base_s[n:])),
                     matched_patch_positive=float(np.mean(s>=0.)),
                     control_patch_positive=float(np.mean(c>=0.)),
                     baseline_negative_positive=float(np.mean(base_s[n:]>=0)),
                     lesion=metrics(ls,ey)))
    # Check chain rule Jacobians against central finite differences on the first
    # eight untouched evaluation samples, every depth. Not a proof.
    eps=1e-6
    ferr=0.
    for k in range(D):
        v=np.eye(D)[k]*eps
        hplus=forward(ex[:8]+v,weights,biases)[0]
        hminus=forward(ex[:8]-v,weights,biases)[0]
        for l in range(L+1):
            ferr=max(ferr,float(np.max(np.abs((hplus[l]-hminus[l])/(2*eps)-ej[l][:8,:,k]))))
    if ferr>1e-6:
        raise AssertionError(f"jacobian finite difference mismatch {ferr}")
    return dict(seed=seed,training=training,depths=depths,interventions=interventions,
                jacobian_max_abs_fd_error=ferr)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def mean_summary(runs):
    result={}
    for k in ("fixed","observer","full","eigenvalue","singular","oriented"):
        result[k]=[{m:float(np.mean([r["depths"][l][k][m] for r in runs]))
                    for m in ("accuracy","pair_rank","mean_abs_gap","mean_gap")}
                   for l in range(L+1)]
    result["interventions"]=[{m:float(np.mean([r["interventions"][l][m] for r in runs]))
                             for m in ("matched_patch_increase","control_patch_increase",
                                       "matched_patch_positive","control_patch_positive")}
                            | {"lesion_pair_rank":float(np.mean([r["interventions"][l]["lesion"]["pair_rank"] for r in runs]))}
                            for l in range(L-1)]
    return result

def compare(a,b):
    if isinstance(a,dict) and isinstance(b,dict):
        return a.keys()==b.keys() and all(compare(a[k],b[k]) for k in a)
    if isinstance(a,list) and isinstance(b,list):
        return len(a)==len(b) and all(compare(x,y) for x,y in zip(a,b))
    if isinstance(a,float) and isinstance(b,float):
        return bool(np.isclose(a,b,atol=1e-9,rtol=1e-9))
    return a==b

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    runs=[experiment(seed) for seed in SEEDS]
    result=dict(status="finite numerical experiment; not a mathematical certificate",
                python=platform.python_version(),numpy=np.__version__,
                sources={f:sha(HERE/f) for f in ("PROTOCOL.md","run.py")},
                runs=runs, summary=mean_summary(runs))
    path=HERE/"result.json"
    if args.check:
        if not compare(result,json.loads(path.read_text())):
            raise AssertionError("result does not replay")
        print("PASS same-environment numerical replay within tolerance")
    else:
        path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result["summary"],indent=2))

if __name__=="__main__":
    main()
