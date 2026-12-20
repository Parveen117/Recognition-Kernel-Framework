"""RD-01: bounded, behavioral recognition diagnostics in a small attention model.

Python 3.12, NumPy only. No external data, model weights or network access.
Synthetic modular addition; the model is not GPT/Claude and emits one categorical
readout. Fixed protocol; no checkpoint selection or tuning on test outcomes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
# Set before importing numpy for predictable single-thread CPU runs.
for var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np

P = 23
D = 24
STEPS = 2400
INTERVAL = 40
HORIZON = 200
SEEDS = tuple(range(8))
SHIFTS = (1, 2, 5)
LR = 0.01
# Two fixed regimes, paired by split/init seed. Hold out the whole seed group.
DECAYS = (0.1, 1.0)
RIDGE = 1.0
SCHEMA = "rd01-v1"


def require_runtime():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError("RD-01 requires Python 3.12")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dump(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def softmax(z: np.ndarray, axis=-1) -> np.ndarray:
    e = np.exp(z - z.max(axis=axis, keepdims=True))
    return e / e.sum(axis=axis, keepdims=True)


def canonical(a, b):
    return min(a, b), max(a, b)


def split(seed: int, p=P):
    # All unordered pairs, avoiding swapped-operand leakage. Splits are independent
    # per seed, and shared by the two optimizer regimes for fairness.
    xy = np.array([(a, b) for a in range(p) for b in range(a, p)], dtype=int)
    idx = np.random.default_rng(10000 + seed).permutation(len(xy))
    n_tr = int(len(xy) * .45)
    n_di = int(len(xy) * .25)
    train, diag, test = (np.sort(x) for x in np.split(idx, [n_tr, n_tr+n_di]))
    index = {tuple(ab): i for i, ab in enumerate(xy.tolist())}
    diag_set = set(diag.tolist())
    edges = set()
    # Relation labels and endpoint membership only; no target labels or output
    # values used in the selection of the fixed diagnostic edge catalogue.
    for i in diag:
        a, b = xy[i]
        for r in SHIFTS:
            for ab in (canonical((a+r) % p, b), canonical(a, (b+r) % p)):
                j = index[ab]
                if j in diag_set:
                    edges.add((int(i), int(j), int(r)))
    edge = np.asarray(sorted(edges), dtype=int).reshape(-1, 3)
    if not len(edge):
        raise RuntimeError("empty diagnostic edge set")
    return xy, train, diag, test, edge


def init(seed: int, p=P, d=D):
    rng = np.random.default_rng(20000 + seed)
    def weights(*shape):
        return rng.normal(0, 0.35 / math.sqrt(shape[0]), shape)
    return {
        "E": rng.normal(0, 0.35, (p, d)),
        "q": rng.normal(0, .35, d),
        "K": weights(d,d), "V": weights(d,d),
        "W1": weights(d,2*d), "b1": np.zeros(2*d),
        "W2": weights(2*d,d), "b2": np.zeros(d),
        "U": weights(d,p), "b": np.zeros(p),
    }


def forward(w, xy, return_cache=False):
    # One learned query (readout token), attention over both operands and
    # residual feedforward processing. Shared embeddings, no positional bias.
    # It is permutation-invariant by construction, not learned commutativity.
    x = w["E"][xy]             # [batch,2,d]
    k, v = x @ w["K"], x @ w["V"]
    a = softmax(k @ w["q"] / math.sqrt(len(w["q"])), axis=1)
    z = np.einsum("bi,bid->bd", a, v) + w["q"]
    h = z @ w["W1"] + w["b1"]
    r = np.maximum(h, 0)
    u = z + r @ w["W2"] + w["b2"]
    probs = softmax(u @ w["U"] + w["b"])
    if return_cache:
        return probs, (x,k,v,a,z,h,r,u)
    return probs


def loss_grad(w, xy, y):
    p, (x,k,v,a,z,h,r,u) = forward(w,xy,True)
    loss = -float(np.log(np.maximum(p[np.arange(len(y)), y],1e-300)).mean())
    dl = p.copy()
    dl[np.arange(len(y)),y] -= 1
    dl /= len(y)
    grad = {}
    grad["U"], grad["b"] = u.T @ dl, dl.sum(axis=0)
    du = dl @ w["U"].T
    grad["W2"], grad["b2"] = r.T @ du, du.sum(axis=0)
    dh = (du @ w["W2"].T) * (h > 0)
    grad["W1"], grad["b1"] = z.T @ dh, dh.sum(axis=0)
    dz = du + dh @ w["W1"].T
    da = np.einsum("bd,bid->bi", dz, v)
    dv = a[:,:,None] * dz[:,None,:]
    ds = a * (da - (a*da).sum(axis=1,keepdims=True))
    inv = 1 / math.sqrt(len(w["q"]))
    dk = ds[:,:,None] * w["q"][None,None,:] * inv
    grad["q"] = dz.sum(axis=0) + np.einsum("bi,bid->d", ds, k)*inv
    grad["K"] = x.reshape(-1,x.shape[-1]).T @ dk.reshape(-1,x.shape[-1])
    grad["V"] = x.reshape(-1,x.shape[-1]).T @ dv.reshape(-1,x.shape[-1])
    dx = dk @ w["K"].T + dv @ w["V"].T
    grad["E"] = np.zeros_like(w["E"])
    np.add.at(grad["E"], xy.ravel(), dx.reshape(-1,x.shape[-1]))
    return loss, grad


def tv(x,y):
    return .5*np.abs(x-y).sum(axis=-1)


def diagnostics(probs, edges):
    i,j,r = edges.T
    # Each shift acts as a permutation on the output simplex. Shift direction
    # follows p(y+r)=p_old(y), not the reverse.
    expected = probs[i[:,None], (np.arange(probs.shape[1])[None,:]-r[:,None])%probs.shape[1]]
    c = tv(probs[j], expected)
    sep = tv(probs[j], probs[i])
    return float(c.mean()), float(sep.mean()), float(c.max())


def readout_metrics(probs,y,ix):
    q = probs[ix]
    return {"ce":float(-np.log(np.maximum(q[np.arange(len(ix)),y[ix]],1e-300)).mean()),
            "accuracy":float((q.argmax(axis=1)==y[ix]).mean()),
            "entropy":float(-(q*np.log(np.maximum(q,1e-300))).sum(axis=1).mean())}


def checkpoint(w, xy, y, train, diag, test, edges, step):
    q = forward(w, xy)
    c,s,cmax = diagnostics(q,edges)
    row = {"step":step,"closure_tv":c,"separation_tv":s,"max_edge_tv":cmax}
    for label,ix in (("train",train),("diag",diag),("test",test)):
        row.update({label+"_"+k:v for k,v in readout_metrics(q,y,ix).items()})
    # An independent anchor is not inferred from closure. For this known
    # synthetic target it is available on the diagnostic vertices.
    return {k:(round(v,10) if isinstance(v,float) else v) for k,v in row.items()}


def gradient_control():
    xy, train, _, _, _ = split(0)
    xy = xy[train[:8]]; y=xy.sum(axis=1)%P
    w=init(0); _,g=loss_grad(w,xy,y)
    rng=np.random.default_rng(783)
    errors=[]
    for k in w:
        for _ in range(3):
            ix=tuple(int(rng.integers(n)) for n in w[k].shape)
            old=w[k][ix]; h=1e-5
            w[k][ix]=old+h; plus=readout_metrics(forward(w,xy),y,np.arange(len(y)))["ce"]
            w[k][ix]=old-h; minus=readout_metrics(forward(w,xy),y,np.arange(len(y)))["ce"]
            w[k][ix]=old
            errors.append(abs((plus-minus)/(2*h)-g[k][ix]))
    assert max(errors)<1e-6
    return {"coordinates":len(errors),"max_absolute_error":round(max(errors),12)}


def exact_controls():
    xy, train, diag, test, e = split(0)
    y=xy.sum(axis=1)%P; eye=np.eye(P); n=len(y)
    fixtures={"uniform":np.ones((n,P))/P,
              "true_addition":eye[y],
              "wrong_global_offset":eye[(y+1)%P],
              "constant_delta":np.broadcast_to(eye[0],(n,P)),
              "train_memorizer":np.ones((n,P))/P}
    fixtures["train_memorizer"][train]=eye[y[train]]
    out={}
    for name,prob in fixtures.items():
        c,s,_=diagnostics(prob,e)
        # Uniform argmax is an arbitrary tie-break and not certified knowledge.
        out[name]={"closure":round(c,12),"separation":round(s,12),
                   "test_accuracy":readout_metrics(prob,y,test)["accuracy"]}
    assert (out["uniform"]["closure"],out["uniform"]["separation"])==(0,0)
    assert (out["true_addition"]["closure"],out["true_addition"]["separation"],out["true_addition"]["test_accuracy"])==(0,1,1)
    assert (out["wrong_global_offset"]["closure"],out["wrong_global_offset"]["separation"],out["wrong_global_offset"]["test_accuracy"])==(0,1,0)
    assert (out["constant_delta"]["closure"],out["constant_delta"]["separation"])==(1,0)
    assert (out["train_memorizer"]["closure"],out["train_memorizer"]["separation"])==(0,0)
    return out


def train_run(seed, decay, steps=STEPS):
    xy,tr,di,te,edges=split(seed); y=xy.sum(axis=1)%P
    assert set(tr).isdisjoint(di) and set(tr).isdisjoint(te) and set(di).isdisjoint(te)
    assert set(edges[:,:2].ravel()).issubset(set(di))
    assert all((y[j]-y[i])%P==r for i,j,r in edges)
    w=init(seed); m={k:np.zeros_like(v) for k,v in w.items()}; v={k:np.zeros_like(x) for k,x in w.items()}
    rows=[checkpoint(w,xy,y,tr,di,te,edges,0)]
    for t in range(1,steps+1):
        _,g=loss_grad(w,xy[tr],y[tr])
        for k in w:
            m[k]=.9*m[k]+.1*g[k]; v[k]=.999*v[k]+.001*g[k]*g[k]
            # Decoupled weight decay, no decay on bias; same both regimes otherwise.
            wd=0.0 if k.startswith("b") else decay
            w[k]*=1-LR*wd
            w[k]-=LR*(m[k]/(1-.9**t))/(np.sqrt(v[k]/(1-.999**t))+1e-8)
        if t%INTERVAL==0 or t==steps:
            rows.append(checkpoint(w,xy,y,tr,di,te,edges,t))
    return {"seed":seed,"decay":decay,"counts":{"train":len(tr),"diag":len(di),"test":len(te),"edges":len(edges)},
            "split_sha256":sha(dump({"train":tr.tolist(),"diagnostic":di.tolist(),"test":te.tolist(),"edges":edges.tolist()}).encode()),
            "rows":rows}


def features(row,decay,enhanced):
    # Current diagnostic labels are allowed equally in both fitted baselines.
    x=[math.log1p(row["step"]),decay,row["train_ce"],row["train_accuracy"],
       row["diag_ce"],row["diag_accuracy"],row["diag_entropy"]]
    if enhanced: x += [row["closure_tv"],row["separation_tv"]]
    return x


def examples(runs,enhanced):
    out=[]
    for run in runs:
        indexed={row["step"]:row for row in run["rows"]}
        for t,row in indexed.items():
            if t < INTERVAL or t+HORIZON not in indexed: continue
            out.append((run["seed"],features(row,run["decay"],enhanced),indexed[t+HORIZON]["test_accuracy"],row["diag_accuracy"]))
    return out


def ridge_predict(train_x,train_y,test_x):
    mean=train_x.mean(axis=0); std=train_x.std(axis=0)
    std[std<1e-12]=1
    x=(train_x-mean)/std; z=(test_x-mean)/std
    yc=train_y.mean()
    beta=np.linalg.solve(x.T@x+RIDGE*np.eye(x.shape[1]),x.T@(train_y-yc))
    return np.clip(yc+z@beta,0,1)


def predict_comparison(runs):
    # Hold both regimes of a seed out together, and standardize/fitting only on
    # other seeds. This is retrospective group-CV, not a prospective forecast.
    base,aug=examples(runs,False),examples(runs,True)
    groups=np.array([x[0] for x in base]); y=np.array([x[2] for x in base]); persistence=np.array([x[3] for x in base])
    b=np.array([x[1] for x in base]); a=np.array([x[1] for x in aug])
    by_seed=[]
    for seed in sorted(set(groups.tolist())):
        te=groups==seed; tr=~te
        if not tr.any(): continue
        p0=ridge_predict(b[tr],y[tr],b[te]); p1=ridge_predict(a[tr],y[tr],a[te])
        by_seed.append({"seed":seed,"n":int(te.sum()),
                        "persistence_mae":float(np.abs(persistence[te]-y[te]).mean()),
                        "baseline_mae":float(np.abs(p0-y[te]).mean()),
                        "augmented_mae":float(np.abs(p1-y[te]).mean())})
    if not by_seed: return {}
    summary={name:float(np.average([q[name] for q in by_seed],weights=[q["n"] for q in by_seed])) for name in ("persistence_mae","baseline_mae","augmented_mae")}
    wins=sum(q["augmented_mae"]<q["baseline_mae"] for q in by_seed)
    return {"horizon_steps":HORIZON,"by_seed":by_seed,"pooled_mae":summary,
            "augmented_wins":wins,"groups":len(by_seed),
            "predeclared_support":bool(len(by_seed)==len(SEEDS) and wins>=6 and summary["augmented_mae"]<summary["baseline_mae"])}


def result(seeds=SEEDS,steps=STEPS,decays=DECAYS):
    controls=exact_controls(); gradient=gradient_control()
    runs=[]
    for seed in seeds:
        for decay in decays:
            run=train_run(seed,decay,steps); runs.append(run)
            row=run["rows"][-1]
            print(f"seed={seed} decay={decay} train={row['train_accuracy']:.3f} test={row['test_accuracy']:.3f} C={row['closure_tv']:.3f} S={row['separation_tv']:.3f}",file=sys.stderr,flush=True)
    payload={"schema":SCHEMA,"source_sha256":sha(Path(__file__).read_bytes()),
             "numpy":np.__version__,"python":".".join(map(str,sys.version_info[:3])),
             "protocol":{"p":P,"width":D,"steps":steps,"interval":INTERVAL,"seeds":list(seeds),"decays":list(decays),"shifts":list(SHIFTS),"lr":LR,"ridge":RIDGE},
             "controls":controls,"gradient_control":gradient,"runs":runs,"comparison":predict_comparison(runs)}
    return {"payload":payload,"sha256":sha(dump(payload).encode())}


def main():
    require_runtime()
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    parser.add_argument("--verify",type=Path)
    parser.add_argument("--smoke",action="store_true",help="Small development run, not the fixed research protocol.")
    args=parser.parse_args()
    if args.verify:
        if args.smoke or args.output: parser.error("--verify cannot be combined with output/smoke")
        archived=json.loads(args.verify.read_text())
        if archived.get("sha256")!=sha(dump(archived["payload"]).encode()):
            raise SystemExit("FAIL: content digest mismatch")
        fresh=result()
        # Replay all training and control values; tolerate insignificant floating
        # point differences across BLAS implementations by numeric comparison.
        def same(a,b):
            if isinstance(a,bool) or isinstance(b,bool): return type(a)==type(b) and a==b
            if isinstance(a,float) or isinstance(b,float): return isinstance(a,(float,int)) and isinstance(b,(float,int)) and math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-7)
            if isinstance(a,dict): return isinstance(b,dict) and a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
            if isinstance(a,list): return isinstance(b,list) and len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
            return a==b
        old=archived["payload"].copy(); new=fresh["payload"].copy()
        for key in ("numpy","python"): old.pop(key,None);new.pop(key,None)
        if not same(old,new): raise SystemExit("FAIL: replay differs")
        print("PASS: source, protocol, trajectories, controls, and comparison replay")
        return
    packet=result((0,),400,(1.0,)) if args.smoke else result()
    if args.output:
        with args.output.open("x") as f: f.write(json.dumps(packet,indent=2,allow_nan=False)+"\n")
    print(json.dumps(packet["payload"]["comparison"],indent=2))


if __name__=="__main__":
    main()
