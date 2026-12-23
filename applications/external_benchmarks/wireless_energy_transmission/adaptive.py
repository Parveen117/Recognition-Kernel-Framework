"""Separate observation-stopping refinement; keeps original certificate frozen."""
import argparse
import hashlib
import itertools
import json
from fractions import Fraction as F
from wireless_power import ROOT, EPS, AUX, DELIVERY, require, ratio, lattice, powers, cut_repair, conventional_two, gate

def stop_real(x,y,a_hat,e):
    r2=min(x*y,(1-x)*(1-y))
    m=max(abs(a_hat)-e,F(0))
    require(m*m<=r2,'real pilot inconsistent with passive carrier')
    if r2==0: return 0
    if m>0 and 2*m*m>=r2: return 0 if a_hat>0 else 2
    return None

def matched_interval_stopping(x,y,d,first,epsilon):
    r2=min(x*y,(1-x)*(1-y))
    lo,hi=first-d-epsilon,first-d+epsilon
    if r2==0: return 0
    if lo>0 and lo*lo>=r2-lo*lo: return 0
    if hi<0 and hi*hi>=r2-hi*hi: return 2
    return None

def run(noisy):
    eps=EPS if noisy else F(0)
    noise_values=(-eps,F(0),eps) if noisy else (F(0),)
    n=stopped=regret_count=better=0
    worst=F(0); sums={k:F(0) for k in ('adaptive','matched','two','four','fixed')}; costs={k:F(0) for k in sums}
    stop_oracle=0
    for h in lattice():
        x,y,a,b=h; d=(x+y)/2; p=powers(h)
        for noise in itertools.product(noise_values,repeat=4):
            obs=tuple(v+e for v,e in zip(p,noise,strict=True)); n+=1
            stop=stop_real(x,y,obs[0]-d,eps)
            match=matched_interval_stopping(x,y,d,obs[0],eps)
            assert stop==match
            if stop is None:
                j=cut_repair(d,obs[0],obs[3],eps); k=2
                j_match=conventional_two(d,obs[0],obs[3],eps)
            else:
                j=stop; j_match=match; k=1; stopped+=1
                assert p[j]==max(p); stop_oracle+=1
            assert j==j_match and p[j]>=p[0]
            r=max(p)-p[j]; worst=max(worst,r); regret_count+=r>0; better+=p[j]>p[0]
            js={'adaptive':(j,k),'matched':(j_match,k),'two':(cut_repair(d,obs[0],obs[3],eps),2),'four':(gate(obs,eps),4),'fixed':(0,0)}
            for m,(action,pilots) in js.items():
                sums[m]+=p[action]; costs[m]+=pilots
    assert worst<=4*eps
    return {'cases':n,'first_pilot_stops':stopped,'stops_at_codebook_optimum':stop_oracle,'adaptive_maximum_regret':ratio(worst),'adaptive_nonoptimal_cases':regret_count,'adaptive_strictly_better_than_fixed':better,'adaptive_worse_than_fixed':0,'methods':{m:{'mean_pilots':ratio(costs[m]/n),'mean_received_fraction':ratio(sums[m]/n),'budgeted_useful_fraction':ratio(DELIVERY*sums[m]/(DELIVERY*n+costs[m]*(1+AUX)))} for m in sums}}

def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args()
    import sys
    require(sys.version_info[:2]==(3,12),'Python 3.12 required')
    c={'schema':'WPT-02A-compulsory-observation-v1','evidence':'exact rational reused fixture extension','protocol_sha256':hashlib.sha256((ROOT/'ADAPTIVE_PROTOCOL.md').read_bytes()).hexdigest(),'base_certificate_sha256':hashlib.sha256((ROOT/'certificate.json').read_bytes()).hexdigest(),'implementation_sha256':hashlib.sha256((ROOT/'adaptive.py').read_bytes()).hexdigest(),'noiseless':run(False),'bounded_noise':run(True)}
    encoded=json.dumps(c,indent=2,sort_keys=True)+'\n'
    if args.check:
        require((ROOT/'adaptive_certificate.json').read_text()==encoded,'adaptive replay mismatch');print('PASS: byte-exact adaptive certificate replay')
    else: print(encoded,end='')
if __name__=='__main__': main()
