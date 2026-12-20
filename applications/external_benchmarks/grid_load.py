"""Retrospective OPSD demand benchmark; not outage prediction or live validation."""
import argparse, csv, datetime as dt, hashlib, json, sys
from pathlib import Path
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
import sklearn

REGIONS = ("DE", "FR", "ES", "GB_GBN")
RATES = (0.001, 0.01, 0.05, 0.2)
LAG = 48
SOURCE = "https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv"
def sha(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def parse(p):
    with open(p, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        times, values = [], {r: [] for r in REGIONS}
        for row in rows:
            t = dt.datetime.fromisoformat(row["utc_timestamp"].replace("Z","+00:00"))
            if t.utcoffset() is None: raise ValueError("timezone missing")
            times.append(t)
            for r in REGIONS:
                pair=[]
                for k in ("actual","forecast"):
                    s=row[f"{r}_load_{k}_entsoe_transparency"]
                    x=float(s) if s else np.nan
                    if not np.isnan(x) and (not np.isfinite(x) or x<0): raise ValueError("bad load")
                    pair.append(x)
                values[r].append(pair)
    if any(b-a != dt.timedelta(hours=1) for a,b in zip(times,times[1:])):
        raise ValueError("non-contiguous UTC input")
    return times, {r:np.array(v) for r,v in values.items()}

def candidate(y,p,rate):
    # Known residuals admitted >= 48 hours after target, a conservative
    # simulated delay, not authenticated publication timestamps.
    b=0.; out=np.full(len(y),np.nan)
    for i in range(len(y)):
        j=i-LAG
        if j>=0 and np.isfinite(y[j]) and np.isfinite(p[j]):
            b=(1-rate)*b+rate*(y[j]-p[j])
        if np.isfinite(p[i]): out[i]=max(0.,p[i]+b)
    return out

def stats(y, pred, mask):
    # Exact integer error sums after declared milli-MW quantization.
    err=np.rint(pred[mask]*1000).astype("int64")-np.rint(y[mask]*1000).astype("int64")
    n=len(err)
    return {"n":n,"absolute_error_milli_mw":sum(abs(int(e)) for e in err),
            "squared_error_milli_mw2":sum(int(e)**2 for e in err),
            "mae_mw":float(np.mean(abs(err))/1000),"rmse_mw":float(np.sqrt(np.mean(err.astype(float)**2))/1000)}
def run(path):
    ts,values=parse(path)
    years=np.array([x.year for x in ts]); hour=np.array([x.hour for x in ts]); dow=np.array([x.weekday() for x in ts])
    results={}
    for region, a in values.items():
        y,p=a.T
        def lag(n): return np.r_[np.full(n,np.nan),y[:-n]]
        x=np.column_stack([p,lag(48),lag(168),lag(336),np.sin(2*np.pi*hour/24),np.cos(2*np.pi*hour/24),
                           np.sin(2*np.pi*dow/7),np.cos(2*np.pi*dow/7)])
        common=np.isfinite(y)&np.isfinite(x).all(axis=1)
        train=common&(years>=2016)&(years<=2017)
        val=common&(years==2018)
        if not train.any() or not val.any(): raise ValueError("empty training or validation")
        static=float(np.mean(y[train]-p[train]))
        ridge=make_pipeline(StandardScaler(),Ridge(alpha=1.0)).fit(x[train],y[train])
        pred_ridge=np.full(len(y),np.nan)
        ok=np.isfinite(x).all(axis=1)
        pred_ridge[ok]=np.maximum(0,ridge.predict(x[ok]))
        adapts={r:candidate(y,p,r) for r in RATES}
        val_scores={r:stats(y,v,val)["mae_mw"] for r,v in adapts.items()}
        rate=min(RATES,key=lambda r:val_scores[r])
        preds={"published_forecast":p,"lag48":lag(48),"lag168":lag(168),"static_bias":np.maximum(0,p+static),
               "ridge":pred_ridge,"retained_residual":adapts[rate]}
        result={"rate":rate,"train_n":int(train.sum()),"validation_n":int(val.sum()),"validation_mae":val_scores,"test":{}}
        for yr in (2019,2020):
            mask=common&(years==yr)
            if not mask.any(): raise ValueError("empty test")
            result["test"][yr]={"planned_hours":int((years==yr).sum()),"paired_hours":int(mask.sum()),
                                "missing_or_ineligible":int(((years==yr)&~common).sum()),
                                "models":{k:stats(y,v,mask) for k,v in preds.items()}}
        results[region]=result
    return {"source":SOURCE,"raw_sha256":sha(path),"script_sha256":sha(__file__),
            "python":sys.version.split()[0],"numpy":np.__version__,"sklearn":sklearn.__version__,
            "first_utc":ts[0].isoformat(),"last_utc":ts[-1].isoformat(),"input_rows":len(ts),
            "method":"retrospective simulated 48h outcome availability; not a verified live issue-time replay",
            "regions":results}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("csv",type=Path)
    args=p.parse_args()
    if sys.version_info[:2]!=(3,12): raise RuntimeError("Python 3.12 required")
    print(json.dumps(run(args.csv), indent=2, sort_keys=True))
