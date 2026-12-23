"""Exact WPT-03 certificate; Python 3.12, standard library only."""
import argparse
import csv
import hashlib
import itertools
import json
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data/song2021_tables2_3.csv"
OUT = ROOT / "range_certificate.json"
N, COST, THRESH = F(16), F(9, 8), F(1, 16)
FACTOR = N / (N + COST)
POLICIES = ("fixed", "real_only", "always_probe", "budget_cut", "matched_interval", "oracle")
THRESHOLDS = tuple(F(t, 1000) for t in (5, 10, 20, 25, 30, 50, 100))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def mean(v):
    return sum(v, F(0)) / len(v)


def record(v):
    if isinstance(v, F):
        return str(v)
    if isinstance(v, dict):
        return {k: record(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [record(x) for x in v]
    return v


def lattice(diag, off):
    for x, y, a, b in itertools.product(diag, diag, off, off):
        if a*a+b*b <= min(x*y, (1-x)*(1-y)):
            yield x, y, a, b


def run_policy(x, y, a, b, eps, error):
    check(0 <= x <= 1 and 0 <= y <= 1, "invalid diagonal")
    d, r = (x+y)/2, (x+y)/2+abs(a)
    B = min(x*y, (1-x)*(1-y))-a*a
    check(B >= b*b and abs(error) <= eps, "inadmissible carrier or error")
    p = [d+a, d-b, d-a, d+b]
    check(all(0 <= v <= 1 for v in p), "power not passive")
    bound = r/FACTOR-d
    probe = B > bound*bound
    # Independently express the matched conventional value-of-information test.
    extra_capture_needed = (COST/N)*r
    matched = B > (abs(a)+extra_capture_needed)**2
    observed = b+error
    post = r
    if d+max(abs(observed)-eps, F(0)) > r:
        post = d+b if observed > 0 else d-b
    check(post >= r, "post-probe capture below real-only")
    oracle_probe = FACTOR*max(p) > r
    result = {
        "fixed": (p[0], 0),
        "real_only": (r, 0),
        "always_probe": (post, 1),
        "budget_cut": (post, 1) if probe else (r, 0),
        "matched_interval": (post, 1) if matched else (r, 0),
        "oracle": (max(p), 1) if oracle_probe else (r, 0),
    }
    check(probe or not oracle_probe, "unsafe skip")
    check(result["budget_cut"] == result["matched_interval"], "matched mismatch")
    for capture, count in result.values():
        for rho in (1, 2, 4):
            T = F(1, rho*rho)
            delivered, path, complement = T*capture, 1-T, T*(1-capture)
            check(delivered+path+complement == 1, "energy closure")
            check(min(delivered, path, complement) >= 0, "negative loss")
        check(0 <= N*capture/(N+COST*count) <= 1, "budget closure")
    return result


def simulation(diag, off):
    carriers = list(lattice(diag, off))
    by_noise = {}
    for eps in (F(0), F(1, 64)):
        cases = []
        for x, y, a, b in carriers:
            for error in sorted({-eps, F(0), eps}):
                cases.append(run_policy(x, y, a, b, eps, error))
        scores = {}
        net = {p: [N*c[p][0]/(N+COST*c[p][1]) for c in cases] for p in POLICIES}
        for name in POLICIES:
            counts = sum(c[name][1] for c in cases)
            captures = [c[name][0] for c in cases]
            vals = net[name]
            check(all(v <= o for v, o in zip(vals, net["oracle"])), "oracle violation")
            scores[name] = {
                "pilot_count": counts,
                "mean_capture": mean(captures),
                "mean_net_fraction": mean(vals),
                "aggregate_budget_fraction": N*sum(captures)/(N*len(cases)+COST*counts),
                "mean_squared_reach_zero_if_infeasible": mean([v/THRESH if v >= THRESH else F(0) for v in vals]),
                "infeasible_reference_count": sum(v < THRESH for v in vals),
                "mean_oracle_regret": mean([o-v for o,v in zip(net["oracle"], vals)]),
                "comparisons": {
                    other: {"wins": sum(v > w for v,w in zip(vals, net[other])),
                            "ties": sum(v == w for v,w in zip(vals, net[other])),
                            "losses": sum(v < w for v,w in zip(vals, net[other]))}
                    for other in ("fixed", "real_only", "always_probe", "matched_interval")
                }
            }
        by_noise[str(eps)] = {
            "scenario_count": len(cases),
            "safe_skips": len(cases)-scores["budget_cut"]["pilot_count"],
            "unsafe_skips": 0,
            "energy_closure_checks": len(cases)*len(POLICIES)*3,
            "scores": scores,
        }
    return {"carrier_count": len(carriers), "by_epsilon": by_noise}


def controls():
    stop = run_policy(F(1,2), F(1,2), F(1,2), F(0), F(0), F(0))
    gain = run_policy(F(1,2), F(1,2), F(0), F(1,4), F(0), F(0))
    lose = run_policy(F(1,2), F(1,2), F(0), F(0), F(0), F(0))
    check(stop["budget_cut"] == (F(1),0), "stop control")
    check(gain["budget_cut"][1] == 1 and FACTOR*gain["budget_cut"][0] > gain["real_only"][0], "gain control")
    check(lose["budget_cut"][1] == 1 and FACTOR*lose["budget_cut"][0] < lose["real_only"][0], "paid no-gain control")
    try:
        run_policy(F(1,2), F(1,2), F(0), F(3,4), F(0), F(0))
    except ValueError:
        invalid = True
    else:
        invalid = False
    check(invalid, "nonpassive control")
    return {"stop_at_optimum": True, "profitable_probe": True, "sunk_cost_counterexample": True, "reject_nonpassive": True}


def measurement():
    with DATA.open(newline="", encoding="utf-8") as f:
        rows = [{k:F(v) for k,v in row.items()} for row in csv.DictReader(f)]
    check(len(rows)==14 and all(r["tx_W"]==10 for r in rows), "unexpected source grid")
    predictions, link = [], {}
    for band in sorted({r["band_ghz"] for r in rows}):
        subset = sorted([r for r in rows if r["band_ghz"]==band], key=lambda r:r["distance_m"])
        check([r["distance_m"] for r in subset] == [F(v) for v in ("1","1.5","2","2.5","3","3.5","3.92")], "distance grid")
        for mode in ("forming","focusing"):
            ykey, ckey = f"{mode}_measured_W", f"{mode}_calculated_W"
            train, test = subset[:3], subset[3:]
            ratios = [r[ykey]/r[ckey] for r in train]
            cut = mean([1-v for v in ratios])
            inverse_k = mean([r[ykey]*r["distance_m"]**2 for r in train])
            for r in test:
                actual, calc, dist = r[ykey], r[ckey], r["distance_m"]
                calibrated = calc*(1-cut)
                matched = calc*mean(ratios)
                check(calibrated==matched, "calibration mismatch")
                lower, upper = calc*min(ratios), calc*max(ratios)
                predictions.append({"band_ghz": band, "mode":mode, "distance_m":dist,
                    "measured_W":actual, "paper_calculated":calc, "inverse_square":inverse_k/dist**2,
                    "ordinary_ratio":matched,"cut_calibrated":calibrated,"lower":lower,"upper":upper})
        distances = []
        for r in subset:
            forming, focusing = r["forming_measured_W"], r["focusing_measured_W"]
            distances.append({"distance_m": r["distance_m"], "forming_W": forming, "focusing_W":focusing,
                "relative_gain":focusing/forming-1, "forming_uncaptured":1-forming/r["tx_W"],
                "focusing_uncaptured":1-focusing/r["tx_W"]})
        intervals=[]; previous=F(0)
        for t in sorted({r[f"{m}_measured_W"] for r in subset for m in ("forming","focusing")}):
            rec={"exclusive_lower_W":previous,"inclusive_upper_W":t}
            for mode in ("forming","focusing"):
                candidates=[r["distance_m"] for r in subset if r[f"{mode}_measured_W"]>=t]
                rec[mode+"_largest_tested_m"]=max(candidates) if candidates else None
            f, s=rec["forming_largest_tested_m"], rec["focusing_largest_tested_m"]
            rec["tested_distance_gain_m"]=s-f if s is not None and f is not None else None
            intervals.append(rec); previous=t
        intervals.append({"exclusive_lower_W":previous,"inclusive_upper_W":None,
            "forming_largest_tested_m":None,"focusing_largest_tested_m":None,"tested_distance_gain_m":None})
        gains=[i["tested_distance_gain_m"] for i in intervals if i["tested_distance_gain_m"] is not None]
        link[str(band)]={"measurements":distances,"reach_intervals":intervals,"max_tested_distance_gain_m":max(gains)}
    metrics={}
    for key in ("paper_calculated","inverse_square","ordinary_ratio","cut_calibrated"):
        errs=[abs(p[key]-p["measured_W"])*1000 for p in predictions]
        rulings=[(p[key]>=t, p["measured_W"]>=t) for p in predictions for t in THRESHOLDS]
        metrics[key]={"MAE_mW":mean(errs),"max_error_mW":max(errs),
            "threshold_decisions":{"correct":sum(a==b for a,b in rulings),
                "false_yes":sum(a and not b for a,b in rulings),"false_no":sum(b and not a for a,b in rulings)}}
    interval={"correct_yes":0,"correct_no":0,"false_yes":0,"false_no":0,"abstain":0}
    for p in predictions:
        for t in THRESHOLDS:
            actual=p["measured_W"]>=t
            if p["lower"]>=t:
                interval["correct_yes" if actual else "false_yes"]+=1
            elif p["upper"]<t:
                interval["false_no" if actual else "correct_no"]+=1
            else:
                interval["abstain"]+=1
    return {"source_sha256":hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "source_doi":"10.3390/en14133803","calibration_count":12,"distance_holdout_count":len(predictions),
        "predictions":predictions,"metrics":metrics,
        "interval":{"covered":sum(p["lower"]<=p["measured_W"]<=p["upper"] for p in predictions),
                    "count":len(predictions),"threshold_decisions":interval},
        "measured_link":link}


def main():
    check(sys.version_info[:2] == (3, 12), "Python 3.12 required")
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    prior=simulation(tuple(F(i,4) for i in (1,2,3)),tuple(F(i,16) for i in range(-3,4)))
    check(prior["carrier_count"]==433, "prior lattice mismatch")
    val=simulation(tuple(F(i,8) for i in (1,3,5,7)),tuple(F(i,20) for i in range(-6,7)))
    result={"schema":"WPT-03-exact-1","model":{"delivery_units":N,"probe_and_auxiliary_units":COST,
        "threshold_fraction":THRESH,"paid_capture_multiplier":FACTOR,"propagation":"illustrative normalized inverse square"},
        "controls":controls(),"prior_carriers":prior,"validation_carriers":val,"published_measurements":measurement()}
    content=json.dumps(record(result),indent=2,sort_keys=True)+"\n"
    if args.check:
        check(OUT.read_text(encoding="utf-8")==content,"certificate mismatch")
        print("WPT-03 exact replay PASS")
    else:
        OUT.write_text(content,encoding="utf-8")
        print("WPT-03 certificate written")


if __name__=="__main__":
    main()
