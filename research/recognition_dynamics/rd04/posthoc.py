"""Post-outcome descriptive support-domain audit; does not change locked gates."""
import hashlib
import json
from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("rd04learn",ROOT/"learn.py")
learn=importlib.util.module_from_spec(spec)
spec.loader.exec_module(learn)
fn,rollout,rmse,np=learn.fn,learn.rollout,learn.rmse,learn.np

ROOT=Path(__file__).resolve().parent
path=ROOT/"learn_result.json"
source=json.loads(path.read_text())
rows=[]
exact=fn(None,None,None,reference="exact")
for run in source["runs"]:
    seed=run["seed"]
    mode=run["variant"]
    x=np.random.default_rng(seed+10000).uniform(-.8,.8,(512,2))
    ref=rollout(exact,x,3)
    pred=rollout(fn(np.asarray(run["weights"]["f"]),np.asarray(run["weights"]["g"]),mode),x,3)
    # Inputs at depths 0..2, not output at depth 3.
    inside=np.max(np.abs(np.stack(ref[:3])),axis=(0,2))<=.8
    rows.append({"seed":seed,"variant":mode,"reference_in_range":int(inside.sum()),
                 "reference_out_of_range":int((~inside).sum()),
                 "rollout3_rmse_in_range":rmse(pred[3][inside],ref[3][inside]),
                 "rollout3_rmse_out_of_range":rmse(pred[3][~inside],ref[3][~inside])})
result={"scope":"posthoc descriptive stratification by reference path; not a new holdout gate",
        "learn_result_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "rows":rows,"macro_means":{mode:{k:float(np.mean([r[k] for r in rows if r["variant"]==mode]))
            for k in ("reference_in_range","reference_out_of_range","rollout3_rmse_in_range","rollout3_rmse_out_of_range")}
            for mode in ("FREE","TANGENT","EVEN")}}
print(json.dumps(result,sort_keys=True,indent=2))
