"""WPT-02: exact passive observation adapter and measured readout audit."""
import argparse
import csv
import hashlib
import itertools
import json
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data/multisine_signals_v1.0.0.csv'
DATA_HASH = 'd90989fff95426e45dfb30d42a0f3020920b27235a72c8dfbb8883390135cb80'
SOURCE_COMMIT = '6f460263b0f29ccb707e3d4441c91f0cd1848472'
EPS = F(1, 64)
DELIVERY = 16
AUX = F(1, 8)
A = ('Gain100_Distance10','Gain100_Distance15','Gain100_Distance20','Gain75_Distance10','Gain75_Distance15','Gain75_Distance20')
B = ('Gain90_Distance25','Gain90_Distance30','Gain90_Distance35','Gain65_Distance25','Gain65_Distance30','Gain65_Distance35')
TONES = (2,4,8,16,32)
COMMANDS = ((1,0),(0,-1),(-1,0),(0,1))  # real response to [1, exp(i theta)]/sqrt(2)
METHODS = ('fixed','cut_two_pilot','classical_two_pilot','classical_four_sweep','codebook_oracle')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def valid(h):
    x,y,a,b = h
    c2 = a*a+b*b
    return 0 <= x <= 1 and 0 <= y <= 1 and c2 <= x*y and c2 <= (1-x)*(1-y)

def powers(h):
    require(valid(h),'H is not a positive contraction')
    x,y,a,b = h
    d = (x+y)/2
    return tuple(d+s*a+t*b for s,t in COMMANDS)

def first_max(v):
    return max(range(len(v)), key=lambda i:(v[i],-i))

def gate(estimate, epsilon):
    j = first_max(estimate)
    return j if estimate[j]-estimate[0] > 2*epsilon else 0

def cut_repair(d, pilot0, pilot3, epsilon):
    # E(H)=(H11,H22); repair restores the two missing linear coordinates.
    a,b = pilot0-d,pilot3-d
    return gate(tuple(d+s*a+t*b for s,t in COMMANDS), epsilon)

def conventional_two(d, pilot0, pilot3, epsilon):
    # Independent algebraic expression for cosine/sine reconstruction.
    return gate((pilot0,2*d-pilot3,2*d-pilot0,pilot3),epsilon)

def evaluate(h, noise, epsilon):
    p = powers(h)
    d = (h[0]+h[1])/2
    read = tuple(x+n for x,n in zip(p,noise,strict=True))
    require(all(abs(n)<=epsilon for n in noise),'noise exceeds declared bound')
    q = cut_repair(d,read[0],read[3],epsilon)
    c = conventional_two(d,read[0],read[3],epsilon)
    s = gate(read,epsilon)
    o = first_max(p)
    return p, dict(zip(METHODS,(0,q,c,s,o),strict=True))

def ratio(v):
    return {'exact':str(v),'decimal':round(float(v),10)}

def lattice():
    for x,y in itertools.product((F(1,4),F(1,2),F(3,4)),repeat=2):
        for a,b in itertools.product((F(k,16) for k in range(-3,4)),repeat=2):
            if valid((x,y,a,b)):
                yield x,y,a,b

def exact_benchmark(noisy):
    ns = (-EPS,F(0),EPS) if noisy else (F(0),)
    eps = EPS if noisy else F(0)
    stats = {m:{'sum':F(0),'max_regret':F(0),'worse_than_fixed':0,'strictly_better_than_fixed':0,'oracle_ties':0} for m in METHODS}
    n=0
    for h in lattice():
        for noise in itertools.product(ns,repeat=4):
            p,act=evaluate(h,noise,eps)
            assert act['cut_two_pilot']==act['classical_two_pilot']
            assert all(0<=v<=1 and v+(1-v)==1 for v in p)
            n+=1
            for m,j in act.items():
                v=p[j]; r=max(p)-v; st=stats[m]
                st['sum']+=v; st['max_regret']=max(st['max_regret'],r)
                st['worse_than_fixed']+=v<p[0]; st['strictly_better_than_fixed']+=v>p[0]; st['oracle_ties']+=r==0
    for m in ('cut_two_pilot','classical_two_pilot','classical_four_sweep'):
        assert stats[m]['worse_than_fixed']==0
        assert stats[m]['max_regret']<=4*eps
    output={}
    for m,s in stats.items():
        mean=s['sum']/n
        k={'fixed':0,'cut_two_pilot':2,'classical_two_pilot':2,'classical_four_sweep':4,'codebook_oracle':0}[m]
        output[m] = {'mean_received_fraction':ratio(mean),'maximum_regret':ratio(s['max_regret']),'worse_than_fixed':s['worse_than_fixed'],'strictly_better_than_fixed':s['strictly_better_than_fixed'],'oracle_ties':s['oracle_ties'],'pilot_count':None if m=='codebook_oracle' else k,'budgeted_useful_fraction':None if m=='codebook_oracle' else ratio(DELIVERY*mean/(DELIVERY+k*(1+AUX)))}
    return {'case_count':n,'channel_count':len(list(lattice())),'noise_bound':str(eps),'method_results':output}

def load_development_and_holdout(path=DATA):
    require(hashlib.sha256(path.read_bytes()).hexdigest()==DATA_HASH,'source hash mismatch')
    with path.open(newline='',encoding='utf-8') as f:
        r=csv.DictReader(f)
        require(r.fieldnames==['ID',*A,*B,'Indicator'],'schema mismatch')
        rows=list(r)
    require(len(rows)==750 and sorted(int(row['ID']) for row in rows)==list(range(1,751)),'row/ID mismatch')
    groups={k:[row for row in rows if int(row['Indicator'])==k] for k in range(5)}
    require(all(len(g)==150 for g in groups.values()),'label counts mismatch')
    def means(columns):
        d={}
        for col in columns:
            d[col]=[]
            for k in range(5):
                v=[F(row[col]) for row in groups[k]]
                require(all(x>=0 for x in v),'negative readout')
                d[col].append(sum(v,F(0))/len(v))
            require(max(d[col])>0,'zero condition reference')
        return d
    return means,rows

def measured_benchmark(path=DATA):
    means,rows=load_development_and_holdout(path)
    dev=means(A)
    # Select on development conditions only. No paired-row or time assumption.
    raw=[sum(dev[col][k] for col in A)/len(A) for k in range(5)]
    relative={col:[x/max(dev[col]) for x in dev[col]] for col in A}
    cut=[min(relative[col][k] for col in A) for k in range(5)]
    classical=[min(dev[col][k]/max(dev[col]) for col in A) for k in range(5)]
    choices={'fixed_two_tone':0,'classical_pooled_mean':first_max(raw),'recognition_maximin':first_max(cut),'matched_classical_maximin':first_max(classical)}
    assert choices['recognition_maximin']==choices['matched_classical_maximin']
    # First access to holdout class means after all choices have been fixed.
    hold=means(B)
    metrics={}
    for name,k in choices.items():
        readout=[hold[col][k] for col in B]
        rel=[hold[col][k]/max(hold[col]) for col in B]
        metrics[name]={'selected_tones':TONES[k],'mean_readout_mW':ratio(sum(readout)/len(B)),'worst_condition_fraction_of_oracle_mean':ratio(min(rel)),'condition_readouts_mW':{col:ratio(v) for col,v in zip(B,readout,strict=True)},'mean_fraction_of_condition_oracle':ratio(sum(rel)/len(B))}
    collisions={}
    for col in B:
        m={}
        for row in rows:
            m.setdefault(F(row[col]),set()).add(int(row['Indicator']))
        ambiguous={k for k,v in m.items() if len(v)>1}
        collisions[col]={'distinct_readouts':len(m),'distinct_readouts_shared_across_classes':len(ambiguous),'rows_with_cross_label_collision':sum(F(row[col]) in ambiguous for row in rows),'rows':len(rows)}
    return {'source':{'repository':'https://github.com/EliioF/Multisine-signal-dataset','commit':SOURCE_COMMIT,'path':'data/multisine_signals_v1.0.0.csv','sha256':DATA_HASH,'doi':'10.71728/senscience.gk8g-g8p8','license':'ODC-By-1.0','rows':len(rows),'measurement':'receiver-side RSSI/power readout (mW), not calibrated end-to-end efficiency'},'development_conditions':list(A),'holdout_conditions':list(B),'development_maximin_scores':dict(zip(map(str,TONES),map(ratio,cut),strict=True)),'holdout_oracle_tones':{col:TONES[first_max(hold[col])] for col in B},'methods':metrics,'holdout_scalar_readout_collisions':collisions}

def counterexamples():
    plus=(F(1,2),F(1,2),F(1,4),F(0)); minus=(F(1,2),F(1,2),F(-1,4),F(0))
    imag1=(F(1,2),F(1,2),F(0),F(1,4)); imag2=(F(1,2),F(1,2),F(0),F(-1,4))
    assert plus[:2]==minus[:2] and powers(plus)!=powers(minus)
    assert powers(imag1)[0]==powers(imag2)[0] and first_max(powers(imag1))!=first_max(powers(imag2))
    old=first_max(powers(minus)); new=powers(plus)
    assert new[old]<new[0] # Stale channel: no nondegradation guarantee.
    rejected=False
    try: powers((F(1,2),F(1,2),F(3,4),F(0)))
    except ValueError: rejected=True
    assert rejected
    return {'diagonal_blindness':{'same_diagonal':['1/2','1/2'],'opposite_cross_terms':['1/4','-1/4'],'optimal_commands':[first_max(powers(plus)),first_max(powers(minus))]},'one_real_pilot_blindness':{'same_first_pilot':str(powers(imag1)[0]),'optimal_commands':[first_max(powers(imag1)),first_max(powers(imag2))]},'stale_channel_counterexample':{'received_with_old_command':str(new[old]),'fixed_command_received':str(new[0]),'stationarity_required':True},'invalid_nonpassive_carrier_rejected':rejected}

def certificate():
    require(sys.version_info[:2]==(3,12),'Python 3.12 required')
    return {'schema':'WPT-02-exact-passive-observer-v1','python':'3.12','protocol_sha256':hashlib.sha256((ROOT/'PROTOCOL.md').read_bytes()).hexdigest(),'implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'evidence_type':{'phase':'exact synthetic rational positive contractions','measured':'reanalysis of external recorded readouts, condition holdout'},'budget':{'delivery_units':DELIVERY,'per_pilot_input':'1','per_pilot_illustrative_auxiliary':str(AUX),'calibration_cost':'excluded; preexisting shared diagonal calibration'},'negative_controls':counterexamples(),'noiseless':exact_benchmark(False),'bounded_noise':exact_benchmark(True),'measured':measured_benchmark()}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--check',action='store_true'); args=p.parse_args()
    actual=json.dumps(certificate(),indent=2,sort_keys=True)+'\n'
    if args.check:
        require((ROOT/'certificate.json').read_text()==actual,'certificate replay mismatch')
        print('PASS: byte-exact certificate replay')
    else: print(actual,end='')

if __name__=='__main__': main()
