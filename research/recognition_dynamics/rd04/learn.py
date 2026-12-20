"""Locked RD04 synthetic learned transfer test. Python 3.12, NumPy float64."""
from __future__ import annotations
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np

if sys.version_info[:2] != (3,12):
    raise RuntimeError("Python 3.12 required")
ROOT=Path(__file__).resolve().parent
RHO,A,B=1.2,.8,.65
SCALES=np.array([.00625,.0125,.025,.05,.1,.2,.4])
NOISES=(1e-8,1e-5)
MODES=("FREE","TANGENT","EVEN")


def bases(x,p,mode,grad=False):
    k,b,w=p
    x=np.asarray(x)[:,None]
    t0=np.tanh(b); d0=1-t0*t0
    tp=np.tanh(x*k+b); dp=1-tp*tp
    if mode=="EVEN":
        tm=np.tanh(-x*k+b); dm=1-tm*tm
        z=.5*(tp+tm)-t0
        dk=.5*x*(dp-dm); db=.5*(dp+dm)-d0
        dx=.5*k*(dp-dm)
    elif mode=="TANGENT":
        z=tp-t0-x*k*d0
        dk=x*(dp-d0); db=dp-d0+2*x*k*t0*d0
        dx=k*(dp-d0)
    elif mode=="FREE":
        z=tp-t0
        dk=x*dp; db=dp-d0
        dx=k*dp
    else: raise ValueError(mode)
    val=z@w
    return (val,z,dk,db) if grad else (val,dx@w)


def fit(x,y,p,batches,mode):
    p=p.copy(); v=np.zeros_like(p); s=np.zeros_like(p)
    for it,idx in enumerate(batches,1):
        z,features,dk,db=bases(x[idx],p,mode,True)
        err=2*(z-y[idx])/len(idx)
        grad=np.stack(((err[:,None]*dk*p[2]).sum(0),
                       (err[:,None]*db*p[2]).sum(0),err@features))
        v=.9*v+.1*grad; s=.999*s+.001*grad*grad
        p-=.015*(v/(1-.9**it))/(np.sqrt(s/(1-.999**it))+1e-8)
    return p


def coeffs(p,mode,n=5):
    k,b,w=p; c=[np.tanh(b)]
    for j in range(n):
        sq=sum(c[l]*c[j-l] for l in range(j+1))
        c.append(k*((1 if j==0 else 0)-sq)/(j+1))
    c[0]=np.zeros_like(k)
    if mode=="TANGENT": c[1]=np.zeros_like(k)
    if mode=="EVEN":
        for j in range(1,n+1,2): c[j]=np.zeros_like(k)
    return [float(x@w) for x in c]


def fn(pf,pg,mode,kill=False,reference=None):
    def evaluate(points):
        points=np.asarray(points)
        u,v=points.T
        if reference is not None:
            f,fp=(A*v*v,2*A*v) if reference=="exact" else (0*v,0*v)
            g,gp=(B*u*u,2*B*u) if reference=="exact" else (0*u,0*u)
        else:
            f,fp=bases(v,pf,mode)
            g,gp=bases(u,pg,"EVEN")
        if kill:g,gp=0*u,0*u
        return np.stack((RHO*u+f,u*0+v/RHO+g),1),fp,gp
    return evaluate


def rollout(ev,x,n):
    states=[x]
    for i in range(n):
        states.append(ev(states[-1])[0])
    return states


def rmse(a,b):
    return float(np.sqrt(np.mean((a-b)**2)))


def slope(gaps):
    g=np.asarray(gaps)[:4]
    if np.any(g<=1e-15):return None
    return float(np.polyfit(np.log(SCALES[:4]),np.log(g),1)[0])


def diagnose(ev):
    pair=np.stack((np.zeros(len(SCALES)*2), np.r_[SCALES,-SCALES]),1)
    st=rollout(ev,pair,3)
    gaps=[]; eig=[]; sing=[]
    for x in st:
        _,fp,gp=ev(x)
        gap=abs(x[:len(SCALES),0]-x[len(SCALES):,0])
        # local trace fixed; determinant summarizes the remaining characteristic coefficient.
        # Singular values squared: trace(J^T J) and det(J)^2.
        det=1-fp*gp
        e=np.stack((np.full_like(det,RHO+1/RHO),det),1)
        v=np.stack((RHO**2+1/RHO**2+fp*fp+gp*gp,det*det),1)
        gaps.append(gap)
        eig.append(np.max(abs(e[:len(SCALES)]-e[len(SCALES):]),1))
        sing.append(np.max(abs(v[:len(SCALES)]-v[len(SCALES):]),1))
    gaps=np.array(gaps)
    return {"gaps_by_depth":gaps.tolist(),"first_slope":slope(gaps[1]),
            "third_slope":slope(gaps[3]),"cumulative_slope":slope(gaps.max(0)),
            "local_characteristic_pair_gaps":np.array(eig).tolist(),
            "local_squared_singular_pair_gaps":np.array(sing).tolist(),
            "separable_counts":{str(e):[int(np.sum(gaps[:k+1].max(0)>2*e))
                                       for k in range(4)] for e in NOISES},
            "full_state_depth0_counts":{str(e):int(np.sum(2*SCALES>2*e)) for e in NOISES}}


def init(rng):
    return np.stack((rng.normal(0,.9,16),rng.normal(0,.7,16),rng.normal(0,.12,16)))


def main_run():
    rows=[]
    exact=fn(None,None,None,reference="exact")
    linear=fn(None,None,None,reference="linear")
    for seed in range(301,309):
        rng=np.random.default_rng(seed)
        training=rng.uniform(-.8,.8,(512,2))
        test=np.random.default_rng(seed+10000).uniform(-.8,.8,(512,2))
        p0,g0=init(rng),init(rng)
        batches=rng.integers(0,512,(3200,128))
        pg=fit(training[:,0],B*training[:,0]**2,g0,batches,"EVEN")
        xt=rollout(exact,test,3)[3]
        for mode in MODES:
            pf=fit(training[:,1],A*training[:,1]**2,p0,batches,mode)
            ev=fn(pf,pg,mode)
            d=diagnose(ev)
            fcoef,gcoef=coeffs(pf,mode),coeffs(pg,"EVEN")
            # exact by structure; numeric audit of analytic formula
            _,fp,gp=ev(np.zeros((1,2)))
            assert float(gp[0])==0.0
            assert np.allclose(np.linalg.eigvals([[RHO,fp[0]],[gp[0],1/RHO]]),
                               [RHO,1/RHO],atol=1e-14,rtol=0)
            row={"seed":seed,"variant":mode,"f_coefficients":fcoef,"g_coefficients":gcoef,
                 "origin_jacobian":[[RHO,float(fp[0])],[float(gp[0]),1/RHO]],
                 "training_rmse":rmse(ev(training)[0],exact(training)[0]),
                 "test_step_rmse":rmse(ev(test)[0],exact(test)[0]),
                 "test_rollout3_rmse":rmse(rollout(ev,test,3)[3],xt),
                 "diagnostics":d,"weights":{"f":pf.tolist(),"g":pg.tolist()}}
            if mode=="EVEN":
                interventions={}
                for name,iv in (("kill_g",fn(pf,pg,mode,kill=True)),
                                ("remove_f_symmetry",fn(pf,pg,"FREE"))):
                    interventions[name]={"diagnostics":diagnose(iv),
                        "test_step_rmse":rmse(iv(test)[0],exact(test)[0])}
                row["interventions"]=interventions
                row["predicted_axis_leading_coefficient"]=4*fcoef[2]**3*gcoef[2]/RHO**2
                val=d["gaps_by_depth"][3][0]
                pred=abs(row["predicted_axis_leading_coefficient"])*SCALES[0]**5
                row["smallest_scale_gap_to_asymptote"]=float(val/pred) if pred else None
            rows.append(row)
        print(f"completed seed {seed}",file=sys.stderr,flush=True)
    def fits(s,lo,hi):
        return s is not None and lo<=s<=hi
    summary={}
    for mode in MODES:
        rr=[x for x in rows if x["variant"]==mode]
        diag=[x["diagnostics"] for x in rr]
        def vals(k):return [d[k] for d in diag]
        summary[mode]={
            "mean_test_step_rmse":float(np.mean([x["test_step_rmse"] for x in rr])),
            "mean_test_rollout3_rmse":float(np.mean([x["test_rollout3_rmse"] for x in rr])),
            "mean_training_rmse":float(np.mean([x["training_rmse"] for x in rr])),
            "test_step_gate_count":sum(x["test_step_rmse"]<=.025 for x in rr),
            "first_slopes":vals("first_slope"),"third_slopes":vals("third_slope"),
            "cumulative_slopes":vals("cumulative_slope"),
            "mean_separable_counts":{str(e):np.mean([d["separable_counts"][str(e)] for d in diag],axis=0).tolist() for e in NOISES},
            "axis0_characteristic_distinction_count":sum(np.max(d["local_characteristic_pair_gaps"][0])>1e-10 for d in diag),
            "axis0_singular_distinction_count":sum(np.max(d["local_squared_singular_pair_gaps"][0])>1e-10 for d in diag),
        }
        if mode=="EVEN":
            summary[mode]["primary_count"]=sum(fits(d["third_slope"],4.7,5.3) and
                    np.max(d["gaps_by_depth"][:3])<=1e-14 for d in diag)
            summary[mode]["kill_g_count"]=sum(np.max(x["interventions"]["kill_g"]["diagnostics"]["gaps_by_depth"])<=1e-14 for x in rr)
            summary[mode]["asymptote_ratios"]=[x["smallest_scale_gap_to_asymptote"] for x in rr]
            summary[mode]["intervention_symmetry_removed_first_slopes"]=[x["interventions"]["remove_f_symmetry"]["diagnostics"]["first_slope"] for x in rr]
            summary[mode]["mean_kill_g_step_rmse"]=float(np.mean([x["interventions"]["kill_g"]["test_step_rmse"] for x in rr]))
            summary[mode]["mean_remove_symmetry_step_rmse"]=float(np.mean([x["interventions"]["remove_f_symmetry"]["test_step_rmse"] for x in rr]))
        else:
            lo,hi=(.7,1.3) if mode=="FREE" else (2.7,3.3)
            summary[mode]["primary_count"]=sum(fits(d["first_slope"],lo,hi) and
                           np.max(d["gaps_by_depth"][1])>2e-8 for d in diag)
    gates={"EVEN":summary["EVEN"]["primary_count"]==8 and summary["EVEN"]["kill_g_count"]==8,
           "FREE":summary["FREE"]["primary_count"]>=6,
           "TANGENT":summary["TANGENT"]["primary_count"]>=6,
           "matched_quality":all(summary[m]["test_step_gate_count"]==8 for m in MODES)}
    return {"scope":"synthetic learned operators; no language model","runtime":sys.version.split()[0],
            "numpy_version":np.__version__,"seeds":list(range(301,309)),
            "scales":SCALES.tolist(),"summary":summary,"gates":gates,
            "source_sha256":{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest()
                             for n in ("PROTOCOL.md","THEOREM.md","learn.py")},
            "exact_reference":diagnose(exact),"linear_baseline":diagnose(linear),"runs":rows}


def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true")
    g.add_argument("--check",action="store_true")
    args=p.parse_args()
    res=main_run()
    path=ROOT/"learn_result.json"
    data=json.dumps(res,indent=2,sort_keys=True,allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else x)+"\n"
    if args.write: path.write_text(data)
    else:
        if path.read_text()!=data: raise RuntimeError("numeric replay differs")
    print(json.dumps({"gates":res["gates"],"summary":res["summary"]},indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else x))

if __name__=="__main__":main()
