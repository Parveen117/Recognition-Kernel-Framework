"""RD-02 preregistered-in-code held-seed test after separately identified pilot.
Uses Python 3.12 and NumPy, no external model/data. See PROTOCOL.md.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from rd02_model import *
HERE=Path(__file__).resolve().parent
STEPS=12000
INTERVAL=200
HORIZON=600
SEEDS=tuple(range(101,109))
DECAYS=(.1,.5)
ACT="relu"
RIDGE=1.
PILOT_DECAYS=(.1,.5,1.)
PILOT_SEED=100
PILOT_ACTS=("relu","square")
THRESHOLD=.90
SCHEMA="rd02-v1"

def digest(a):
    return hashlib.sha256(json.dumps(a,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def source_hashes():
    return {path:hashlib.sha256((HERE/path).read_bytes()).hexdigest() for path in ("rd02.py","rd02_model.py","PROTOCOL.md")}

def packet(a):
    return {"payload":a,"sha256":digest(a)}

def verify_packet(archived,fresh):
    if archived["sha256"]!=digest(archived["payload"]):raise SystemExit("FAIL payload hash")
    def same(a,b):
        if isinstance(a,bool) or isinstance(b,bool):return type(a)==type(b) and a==b
        if isinstance(a,float) or isinstance(b,float):return isinstance(a,(int,float)) and isinstance(b,(int,float)) and math.isclose(a,b,abs_tol=2e-7,rel_tol=2e-7)
        if isinstance(a,list):return isinstance(b,list) and len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
        if isinstance(a,dict):return isinstance(b,dict) and a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
        return a==b
    a=archived["payload"].copy();b=fresh["payload"].copy()
    for k in ("numpy","python"):a.pop(k,None);b.pop(k,None)
    if not same(a,b):raise SystemExit("FAIL replay mismatch")
    print("PASS full protocol, source hashes, metrics and result replay")

def calibration():
    out=[]
    for act in PILOT_ACTS:
        for decay in PILOT_DECAYS:
            rows=run_calibration(PILOT_SEED,decay,act,STEPS,INTERVAL)
            out.append({"act":act,"decay":decay,"seed":PILOT_SEED,"rows":rows})
            print("pilot",act,decay,"final train/diagnostic",rows[-1][1:3],file=sys.stderr,flush=True)
    return packet({"schema":"rd02-calibration-v1","model_sha256":source_hashes()["rd02_model.py"],
                   "numpy":np.__version__,"python":".".join(map(str,sys.version_info[:3])),
                   "runs":out,"selection":{"positive":{"act":"relu","decay":.5},"control":{"act":"relu","decay":.1},
                   "basis":"Exploratory diagnostic-only seed: .5 shows delayed transition, .1 does not. No test labels evaluated. Selection rule was not externally preregistered."}})

def gradient_control():
    xy,y,tr,di,te,e=dataset(100)
    x=xy[tr[:8]]; t=y[tr[:8]]
    rng=np.random.default_rng(711)
    reports={}
    for act in PILOT_ACTS:
        w=init(100);_,g=gradient(w,x,t,act)
        errs=[]
        for k in w:
            for _ in range(10):
                ix=tuple(int(rng.integers(n)) for n in w[k].shape)
                old=w[k][ix];eps=1e-5
                w[k][ix]=old+eps; plus=metrics(forward(w,x,act),t)[1]
                w[k][ix]=old-eps; minus=metrics(forward(w,x,act),t)[1]
                w[k][ix]=old
                errs.append(abs((plus-minus)/(2*eps)-g[k][ix]))
        assert max(errs)<1e-6
        reports[act]={"coordinates":len(errs),"max_abs_error":max(errs)}
    return reports

def tv(a,b):
    return .5*np.abs(a-b).sum(axis=-1)

def deorient(prob,targets):
    return np.take_along_axis(prob,(targets[:,None]+np.arange(prob.shape[-1])[None,:])%prob.shape[-1],axis=-1)

def diagnostic(prob,xy,y,di,e):
    i,j,r=e.T
    shifted=prob[i[:,None],(np.arange(P)[None,:]-r[:,None])%P]
    shifted_tv=tv(prob[j],shifted)
    q=deorient(prob[di],y[di]);center=q.mean(0)
    return {
        "closure_tv":float(shifted_tv.mean()),
        "separation_tv":float(tv(prob[j],prob[i]).mean()),
        "diag_dispersion":float(np.square(q-center).sum(1).mean()),
        "diag_margin":float(center[0]-center[1:].max()),
        "diag_anchor_mass":float(center[0]),
    }

def fourier_baseline(x):
    f=np.fft.rfft(x,axis=0,norm="ortho")
    power=np.square(np.abs(f)).sum(1)[1:]*2
    den=power.sum()
    if den<=1e-24:return 0.,0.
    z=power/den
    return float(np.sort(z)[-3:].sum()),float(-(z*np.log(np.maximum(z,1e-300))).sum())

def full_cube_diagnostic(prob,xy,lookup):
    p=P
    F=prob[lookup]
    targets=(np.arange(p)[:,None]+np.arange(p)[None,:])%p
    q=deorient(F.reshape(-1,p),targets.reshape(-1))
    qbar=q.mean(0)
    r2=float(np.square(q-qbar).sum()/p**2)
    # This is an independently computed descriptive Fourier identity on the
    # full observed grid (including test inputs), never a forecast feature.
    ft=np.fft.fftn(F,norm="ortho")
    i,j,k=np.indices((p,p,p))
    res=((i+k)%p==0)&((j+k)%p==0)
    off=float(np.square(np.abs(ft[~res])).sum()/p**2)
    assert math.isclose(r2,off,abs_tol=1e-11,rel_tol=1e-9)
    Eg=float((np.square(np.roll(F,(1,1),axis=(0,2))-F).sum()+np.square(np.roll(F,(1,1),axis=(1,2))-F).sum())/p**2)
    lam=4*math.sin(math.pi/p)**2
    assert lam*r2<=Eg+1e-10 and Eg<=8*r2+1e-10
    gamma=float(qbar[0]-qbar[1:].max())
    failed=float((q[:,0]<=q[:,1:].max(1)).mean())
    bound=min(1.,2*r2/gamma**2) if gamma>0 else 1.
    assert failed<=bound+1e-10
    return {"full_off_resonance":off,"full_gen_defect":Eg,"full_margin":gamma,
            "full_tied_or_wrong":failed,"full_bound":bound,
            "fourier_identity_error":abs(r2-off)}

def counter_controls():
    p=P;a,b,c=np.indices((p,p,p));lookup=np.arange(p*p).reshape(p,p)
    qy=(a+b)%p
    reports={}
    for name,F in (
        ("true",((c-qy)%p==0).astype(float)),
        ("wrong_offset",((c-qy)%p==1).astype(float)),
        ("uniform",np.full((p,p,p),1/p)),
        ("constant",np.broadcast_to((np.arange(p)==0).astype(float),(p,p,p))),
    ):
        r=full_cube_diagnostic(F.reshape(-1,p),None,lookup)
        reports[name]=r
    assert reports["true"]["full_off_resonance"]<1e-12 and reports["true"]["full_margin"]==1
    assert reports["wrong_offset"]["full_off_resonance"]<1e-12 and reports["wrong_offset"]["full_tied_or_wrong"]==1
    assert reports["uniform"]["full_off_resonance"]<1e-12 and reports["uniform"]["full_margin"]<=1e-14
    return reports

def intervention(w,xy,y,tr,di,te,act):
    # Intervention on effective token input X rather than arbitrary factors.
    # Remove conjugate Fourier harmonics from X while freezing the effective
    # output matrix. Compare top-pair removal with every possible single-pair
    # removal, including the closest-energy other frequency.
    X=w["E"]@w["A"];O=w["B"]@w["E"].T
    f=np.fft.rfft(X,axis=0,norm="ortho")
    pairenergy=2*np.square(np.abs(f)).sum(1)
    top=int(np.argmax(pairenergy[1:])+1)
    def accuracy(x):
        z=x[xy[:,0]]+x[xy[:,1]]
        h=np.maximum(z,0) if act=="relu" else z*z
        logits=h@O;pred=logits.argmax(1)
        return {"diag_accuracy":float((pred[di]==y[di]).mean()),"test_accuracy":float((pred[te]==y[te]).mean())}
    rows=[]
    for k in range(1,len(f)):
        g=f.copy();g[k]=0
        recovered=np.fft.irfft(g,n=P,axis=0,norm="ortho")
        rows.append({"frequency":k,"energy":float(pairenergy[k]),**accuracy(recovered)})
    # A different rank-two Fourier-pair removal closest in removed energy.
    # Report mismatch, not assume exact energy/rank comparability.
    matched=min((r for r in rows if r["frequency"]!=top),key=lambda r:(abs(r["energy"]-pairenergy[top]),r["frequency"]))
    return {"raw":accuracy(X),"top_frequency":top,"all_removals":rows,
            "top":rows[top-1],"closest_energy_other_frequency":matched}

def train_run(seed,decay):
    xy,y,tr,di,te,e=dataset(seed)
    w=init(seed);m={k:np.zeros_like(x) for k,x in w.items()};v={k:np.zeros_like(x) for k,x in w.items()}
    lookup=np.empty((P,P),dtype=int)
    for i,(a,b) in enumerate(xy):lookup[a,b]=lookup[b,a]=i
    rows=[]
    def check(t):
        prob=forward(w,xy,ACT)
        row={"step":t}
        for s,ix in (("train",tr),("diag",di),("test",te)):
            acc,ce,ent=metrics(prob[ix],y[ix])
            row.update({s+"_accuracy":acc,s+"_ce":ce,s+"_entropy":ent})
        row["diag_confidence"]=float(prob[di].max(1).mean())
        row["weight_norm"]=float(np.sqrt(sum(np.square(q).sum() for q in w.values())))
        row["effective_fourier_top3"],row["effective_fourier_entropy"]=fourier_baseline(w["E"]@w["A"])
        row["embedding_fourier_top3"],row["embedding_fourier_entropy"]=fourier_baseline(w["E"])
        row.update(diagnostic(prob,xy,y,di,e));row.update(full_cube_diagnostic(prob,xy,lookup))
        rows.append({k:round(v,12) if isinstance(v,float) else v for k,v in row.items()})
    check(0)
    interventions={}
    for t in range(1,STEPS+1):
        train_step(w,m,v,xy[tr],y[tr],t,decay,ACT)
        if t%INTERVAL==0:check(t)
        if t in (400,2400,STEPS):
            interventions[str(t)]=intervention(w,xy,y,tr,di,te,ACT)
    return {"seed":seed,"decay":decay,
            "counts":{"train":len(tr),"diag":len(di),"test":len(te),"edges":len(e)},
            "split_sha256":digest({"train":tr.tolist(),"diag":di.tolist(),"test":te.tolist(),"edges":e.tolist()}),
            "rows":rows,"interventions":interventions}

def feature(row,decay,enhanced):
    names=("train_ce","train_accuracy","diag_ce","diag_accuracy","diag_entropy","diag_confidence","weight_norm",
           "effective_fourier_top3","effective_fourier_entropy","embedding_fourier_top3","embedding_fourier_entropy")
    x=[math.log1p(row["step"]),decay]+[row[k] for k in names]
    # Anchor mass is included in both families (known diagnostic labels).
    x.append(row["diag_anchor_mass"])
    if enhanced:x.extend(row[k] for k in ("closure_tv","separation_tv","diag_dispersion","diag_margin"))
    assert len(x)==(18 if enhanced else 14)
    return x

def fit_predict(train_x,train_y,query):
    mean=train_x.mean(0);sd=train_x.std(0);sd[sd<1e-12]=1.
    x=(train_x-mean)/sd;z=(query-mean)/sd;c=train_y.mean()
    beta=np.linalg.solve(x.T@x+RIDGE*np.eye(x.shape[1]),x.T@(train_y-c))
    return np.clip(c+z@beta,0,1)

def compare(runs,early):
    groups=[]; base=[]; enhanced=[]; target=[]; diag=[]
    for run in runs:
        chk={r["step"]:r for r in run["rows"]}
        for t,row in chk.items():
            if t==0 or t+HORIZON not in chk:continue
            if early and not(row["train_accuracy"]>=.95 and row["diag_accuracy"]<=.8):continue
            groups.append(run["seed"]);base.append(feature(row,run["decay"],False));enhanced.append(feature(row,run["decay"],True))
            target.append(chk[t+HORIZON]["test_accuracy"]);diag.append(row["diag_accuracy"])
    groups=np.array(groups);b=np.array(base);a=np.array(enhanced);y=np.array(target);di=np.array(diag)
    results=[]
    for seed in SEEDS:
        te=groups==seed;tr=~te
        if not te.any() or not tr.any():continue
        pb=fit_predict(b[tr],y[tr],b[te]);pa=fit_predict(a[tr],y[tr],a[te])
        results.append({"seed":seed,"n":int(te.sum()),"persistence_mae":float(np.abs(di[te]-y[te]).mean()),
                        "baseline_mae":float(np.abs(pb-y[te]).mean()),"augmented_mae":float(np.abs(pa-y[te]).mean())})
    names=("persistence_mae","baseline_mae","augmented_mae")
    pooled={k:float(np.average([r[k] for r in results],weights=[r["n"] for r in results])) for k in names}
    wins=sum(r["augmented_mae"]<r["baseline_mae"] for r in results)
    return {"n":len(y),"by_seed":results,"pooled":pooled,"wins":wins,"groups":len(results),
            "gate":bool(len(results)==len(SEEDS) and wins>=6 and pooled["augmented_mae"]<pooled["baseline_mae"])}

def classify(run):
    # Fixed delayed-generalization definition. A checkpoint with memorization
    # and test <=50% must precede first >=90% test by >=400 updates.
    rows=run["rows"];mem=next((r["step"] for r in rows if r["train_accuracy"]>=.95 and r["test_accuracy"]<=.5),None)
    high=next((r["step"] for r in rows if r["test_accuracy"]>=THRESHOLD),None)
    return {"seed":run["seed"],"decay":run["decay"],"first_memorization":mem,"first_test_90":high,
            "final_test":rows[-1]["test_accuracy"],"delayed_generalization":bool(mem is not None and high is not None and high-mem>=400 and rows[-1]["test_accuracy"]>=THRESHOLD)}

def experiment():
    runtime()
    controls=counter_controls();grad=gradient_control()
    runs=[]
    for seed in SEEDS:
        for wd in DECAYS:
            r=train_run(seed,wd);runs.append(r)
            print("evaluation",classify(r),file=sys.stderr,flush=True)
    compare_early=compare(runs,True);compare_all=compare(runs,False)
    return packet({"schema":SCHEMA,"source_sha256":source_hashes(),"numpy":np.__version__,"python":".".join(map(str,sys.version_info[:3])),
                   "config":{"p":P,"d":D,"hidden":H,"seeds":SEEDS,"decays":DECAYS,"steps":STEPS,"interval":INTERVAL,"horizon":HORIZON,"lr":LR,"activation":ACT,"ridge":RIDGE,"shifts":SHIFTS},
                   "controls":controls,"gradient":grad,"runs":runs,"classification":[classify(r) for r in runs],
                   "early_comparison":compare_early,"all_comparison":compare_all,
                   "support_gate":bool(compare_early["gate"] and compare_all["gate"] and sum(classify(r)["delayed_generalization"] for r in runs if r["decay"]==.5)>=4)})

def main():
    runtime()
    parser=argparse.ArgumentParser()
    parser.add_argument("--calibrate",action="store_true")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--verify",type=Path)
    args=parser.parse_args()
    p=calibration() if args.calibrate else experiment()
    if args.verify:verify_packet(json.loads(args.verify.read_text()),json.loads(json.dumps(p)))
    if args.output:
        with args.output.open("x") as f:json.dump(p,f,separators=(",",":"),allow_nan=False);f.write("\n")
    if not args.calibrate:
        print(json.dumps({k:p["payload"][k] for k in ("classification","early_comparison","all_comparison","support_gate")},indent=2))

if __name__=="__main__":main()
