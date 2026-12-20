"""Automatic dependency-to-relation adapter; selective, not universal semantic proof."""
import argparse,csv,hashlib,json,zipfile,io
from pathlib import Path
from collections import Counter
import re
from scoped_relational_reasoning import atom,both,prove,question_gate

MODEL='en_core_web_sm'
MODEL_VERSION='3.8.0'
SICK_PIN='1539c2d059809b5bd40694e26d8121cc85b6b496f91c7b40f2fc83bbd7dcd957'
XNLI_PIN='4ba1d5e1afdb7161f0f23c66dc787802ccfa8a25a3ddd3b165a35e50df346ab1'
LOCATIVE={'in','on','at','under','near','behind','beside','inside','outside','over'}
MANNER={'quickly','slowly','quietly','loudly','carefully','happily','sadly'}
ALLOWED_DET={'a','an','the'}
class Unsupported(ValueError): pass

def tok(t):return t.lemma_.casefold()
def single(ts,description):
    ts=list(ts)
    if len(ts)!=1:raise Unsupported(description)
    return ts[0]

def np(t):
    if t.pos_ not in {'NOUN','PROPN'}:raise Unsupported('non-nominal argument')
    # Retain determiner, lexical modifiers and number; do not resolve pronouns.
    children=list(t.children)
    det=[tok(x) for x in children if x.dep_=='det']
    if any(x not in ALLOWED_DET for x in det) or len(det)>1:raise Unsupported('quantifier')
    if any(x.dep_ not in {'det','amod','compound'} or list(x.children) or
           (x.dep_=='amod' and x.pos_!='ADJ') or
           (x.dep_=='compound' and x.pos_ not in {'NOUN','PROPN'}) for x in children):
        raise Unsupported('complex nominal')
    signature=(tok(t),tuple(t.morph.get('Number')),
               tuple(('indefinite' if x in {'a','an'} else x) for x in det),
               tuple((x.dep_,tok(x)) for x in sorted(children,key=lambda x:x.i) if x.dep_!='det'))
    return signature

def prep(p):
    if p.pos_!='ADP' or tok(p) not in LOCATIVE:raise Unsupported('non-locative adjunct')
    obj=single(p.children,'complex preposition')
    if obj.dep_!='pobj':raise Unsupported('complex preposition')
    return (tok(p),np(obj))

def compile_doc(doc):
    if len(list(doc.sents))!=1 or any(t.text in {'?','!',';',':','"','“','”'} for t in doc):
        raise Unsupported('scope/multi-clause')
    r=single((x for x in doc if x.dep_=='ROOT'),'root')
    if r.pos_ not in {'VERB','AUX'}:raise Unsupported('predicate')
    ch=list(r.children)
    allowed={'nsubj','nsubjpass','dobj','obj','attr','acomp','aux','auxpass','neg','agent','prep','advmod','prt','punct'}
    if any(t.dep_ not in allowed for t in ch):raise Unsupported('embedded or unknown dependent')
    neg=[x for x in ch if x.dep_=='neg']
    if len(neg)>1 or any(tok(x) not in {'not',"n't"} or list(x.children) for x in neg):
        raise Unsupported('complex negation')
    aux=[x for x in ch if x.dep_ in {'aux','auxpass'}]
    if any(x.pos_!='AUX' or tok(x) not in {'be','have','do'} or list(x.children) for x in aux):
        raise Unsupported('modal or complex auxiliary')
    tense=sorted((x.i,'past' if x.tag_=='VBD' else 'present') for x in [r,*aux] if x.tag_ in {'VBD','VBZ','VBP'})
    if len(tense)!=1:raise Unsupported('unresolved tense')
    prog=r.tag_=='VBG' or any(x.tag_=='VBG' and tok(x)=='be' for x in aux)
    perfect=any(tok(x)=='have' for x in aux)
    args=[x for x in ch if x.dep_ in {'dobj','obj','attr','acomp'}]
    passive=any(x.dep_=='nsubjpass' for x in ch)
    if passive:
        if args:raise Unsupported('passive with extra argument')
        pat=np(single((x for x in ch if x.dep_=='nsubjpass'),'patient'))
        ag=single((x for x in ch if x.dep_=='agent'),'explicit passive agent')
        a=single(ag.children,'passive-agent object')
        if tok(ag)!='by' or a.dep_!='pobj':raise Unsupported('agent')
        actor=np(a);obj=('patient',pat)
    else:
        if any(t.dep_ in {'agent','auxpass'} for t in ch):raise Unsupported('unresolved voice')
        actor=np(single((x for x in ch if x.dep_=='nsubj'),'subject'))
        if len(args)>1:raise Unsupported('multiple object roles')
        if args and args[0].dep_=='acomp':
            x=args[0]
            if tok(r)!='be' or x.pos_!='ADJ' or list(x.children):raise Unsupported('complex attribute')
            obj=('attribute',tok(x))
        elif args:
            x=args[0]
            obj=('attribute_nominal' if x.dep_=='attr' else 'patient',np(x))
        else: obj=('none',)
    particles=tuple(tok(x) for x in ch if x.dep_=='prt')
    if any(list(x.children) for x in ch if x.dep_=='prt'):raise Unsupported('particle')
    locs=tuple(sorted(prep(x) for x in ch if x.dep_=='prep'))
    mans=tuple(sorted(tok(x) for x in ch if x.dep_=='advmod'))
    if any(x not in MANNER for x in mans) or any(list(x.children) for x in ch if x.dep_=='advmod'):
        raise Unsupported('non-assertoric adverb')
    # Ground atoms use JSON strings to preserve nominal role structure/hashability.
    subject=json.dumps(actor,ensure_ascii=False,separators=(',',':'))
    obj=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
    core=('event',subject,tok(r),obj,tense[0][1],str(prog),str(perfect),*particles)
    adjuncts=tuple(('loc',json.dumps(x,ensure_ascii=False,separators=(',',':'))) for x in locs)+tuple(('manner',x) for x in mans)
    # Adjuncts are explicitly bound to core, and retained in exact signatures.
    # To avoid unsafe projection from a possibly selected complement, no adjunct
    # deletion is permitted by default. Paired discourse reference is assumed.
    base=atom(*core,*[json.dumps(a,separators=(',',':')) for a in adjuncts])
    expr=('not',base) if neg else base
    return expr

def compile_safe(doc):
    try:return compile_doc(doc),None
    except Unsupported as e:return None,str(e)

def decide(p,h):
    if p is None or h is None:return None
    gate=question_gate(h,[('premise','paired_record',p)],{'paired_record'})
    return {'support_only':'entailment','refute_only':'contradiction'}.get(gate['state'])

def load_sick(path):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SICK_PIN:raise ValueError('SICK digest mismatch')
    return [(r['pair_ID'],r['sentence_A'],r['sentence_B'],r['entailment_label'].casefold()) for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter='\t') if r['SemEval_set']=='TEST']

def load_xnli(path):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=XNLI_PIN:raise ValueError('XNLI digest mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z,z.open('XNLI-1.0/xnli.test.tsv') as f:
        return [(r['pairID'],r['sentence1'],r['sentence2'],r['gold_label']) for r in csv.DictReader(io.TextIOWrapper(f,encoding='utf-8'),delimiter='\t') if r['language']=='en']

def baseline(p,h):
    ts=lambda s:set(re.findall(r"\w+|n't",s.casefold()))
    a,b=ts(p),ts(h)
    if a==b:return 'entailment'
    if a-b=={'not'} and not b-a or b-a=={'not'} and not a-b:return 'contradiction'
    return None

def evaluate(rows,nlp):
    unique=sorted({s for _,p,h,_ in rows for s in (p,h)})
    parsed={s:compile_safe(d) for s,d in zip(unique,nlp.pipe(unique,batch_size=128))}
    c=Counter(); skips=Counter(); gold=Counter(); examples=[]; points=[]
    for i,p,h,y in rows:
        gold[y]+=1;c['total']+=1
        pp,pe=parsed[p];hh,he=parsed[h]
        if pp is not None:c['premise_parsed']+=1
        if hh is not None:c['hypothesis_parsed']+=1
        if pp is not None and hh is not None:c['both_parsed']+=1
        if pe:skips['premise: '+pe]+=1
        if he:skips['hypothesis: '+he]+=1
        pred=decide(pp,hh);bl=baseline(p,h)
        if bl is not None:
            c['lexical_covered']+=1;c['lexical_correct']+=bl==y
        if pred is None:c['abstained']+=1
        else:
            c['covered']+=1;c['correct']+=pred==y;c['lexical_correct_on_gate_selected']+=bl==y
            c['lexical_coverage_on_gate_selected']+=bl is not None
            c['pred_'+pred]+=1
            c['false_'+pred]+=pred!=y
            if pred!=y and len(examples)<8:examples.append({'id':i,'gold':y,'prediction':pred,'premise_signature':pp,'hypothesis_signature':hh})
        points.append((i,y,pred,bl,pp,hh))
    return {'counts':dict(c),'gold_counts':dict(gold),'skips':dict(skips),'error_examples':examples,'trace_sha256':hashlib.sha256(json.dumps(points,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'unique_sentences':len(unique)}

def main():
    import spacy
    p=argparse.ArgumentParser();p.add_argument('sick');p.add_argument('--xnli')
    a=p.parse_args();n=spacy.load(MODEL,disable=['ner'])
    if spacy.__version__!='3.8.11' or n.meta['version']!=MODEL_VERSION:raise ValueError('parser version mismatch')
    out={'spacy':spacy.__version__,'model':MODEL,'model_version':MODEL_VERSION,'sick_sha256':SICK_PIN,'rule_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'sick_test':evaluate(load_sick(a.sick),n)}
    if a.xnli:out.update(xnli_sha256=XNLI_PIN,xnli_english_test=evaluate(load_xnli(a.xnli),n))
    print(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True))
if __name__=='__main__':main()
