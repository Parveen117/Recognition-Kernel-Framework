"""Raw-text, selective English/Hindi NLI pilot on XNLI 1.0.

Only native strings enter inference. This is a conservative surface adapter,
not a full semantic parser or implementation of Sanskrit grammar.
"""
import argparse, csv, hashlib, io, json, re, unicodedata, zipfile
from collections import Counter
from pathlib import Path

URL = "https://dl.fbaipublicfiles.com/XNLI/XNLI-1.0.zip"
SHA256 = "4ba1d5e1afdb7161f0f23c66dc787802ccfa8a25a3ddd3b165a35e50df346ab1"
LANGS=("en","hi")
NEG={"en":{"not","never","no","n't"},"hi":{"नहीं","न","मत","ना"}}
# Closed, deliberately conservative scope filter. Unknown strings are not facts.
BLOCK_EN=set("all every some any many more most few less none each either neither both only almost hardly rarely never no always usually sometimes possibly probably maybe perhaps may might could would should can must if unless when while before after although though because since and or but except than whether however apparently allegedly reportedly said says claimed claims thought thinks believes believed imagine imagined wish wished want wanted".split())
BLOCK_HI=set("सभी हर प्रत्येक कोई कुछ कई बहुत अधिक सबसे कम सिर्फ़ सिर्फ केवल लगभग कभी सदा अक्सर कभी-कभी शायद सम्भव संभव अगर यदि जब तक जबकि पहले बाद क्योंकि लेकिन परन्तु मगर या अथवा और तथा अथवा बल्कि हालांकि यद्यपि कहा कहते मानता सोचता सोचती लगता चाहता चाहती चाहिए सकता सकती सकते होगा होगी होंगे".split())
COP_EN={"am":"am","is":"is","are":"are","was":"was","were":"were"}
COP_HI={"है","हैं","था","थी","थे","थीं","हूँ","हों"}
CONTRACTIONS={"isn't":"is not","aren't":"are not","wasn't":"was not","weren't":"were not","i'm":"i am","he's":"he is","she's":"she is","it's":"it is","we're":"we are","they're":"they are","you're":"you are"}
PRONOUN_EN={"i","you","he","she","it","we","they","this","that"}
# Hindi inflection and referent matching remain exact: no stemmer, no dictionary.
def norm(text,lang):
    s=unicodedata.normalize("NFC",text).casefold().strip().replace("’","'")
    if lang=="en":
        s=re.sub(r"(?<!\w)(?:"+"|".join(re.escape(x) for x in CONTRACTIONS)+r")(?!\w)",lambda m:CONTRACTIONS[m.group()],s)
    return re.sub(r"\s+"," ",s).strip().strip(".।!").strip()

def tokenise(text,lang):
    # Do not lose Indic vowel signs (Python \w excludes combining marks).
    s=norm(text,lang)
    s="".join(ch if unicodedata.category(ch)[0] in ("L","M","N") or ch=="'" else " " for ch in s)
    return s.split()

def raw_clause(text,lang):
    """Finite copular proposition with explicit polarity and exact referent/predicate.
    Refuses coordination, ambiguous embedding and internal punctuation.
    """
    s=norm(text,lang)
    if not s or any(ch in s for ch in '.।,;:?!()[]{}"“”') or "'" in s:
        return None
    w=s.split()
    if len(w)<3 or len(w)>12 or any(not all(unicodedata.category(c)[0] in ("L","M","N") for c in x) for x in w):
        return None
    if lang=="en":
        if BLOCK_EN.intersection(w): return None
        ids=[i for i,x in enumerate(w) if x in COP_EN]
        if len(ids)!=1: return None
        i=ids[0]
        if not 1<=i<=4: return None
        subj=w[:i]; pred=w[i+1:]
        if not (len(subj)==1 and subj[0] in PRONOUN_EN or len(subj)>=2 and subj[0] in {"the","my","his","her","our","their","your"}): return None
        negative=pred[:1]==["not"]
        if negative: pred=pred[1:]
        if not pred or NEG[lang].intersection(subj+pred): return None
        # Avoid complement clauses and complex nominal/prepositional claims.
        if len(pred)>4 or any(x in {"to","that","who","which","where","what","as"} for x in pred): return None
        return (tuple(subj),w[i],tuple(pred)),not negative
    if lang=="hi":
        if BLOCK_HI.intersection(w) or w[-1] not in COP_HI or sum(x in COP_HI for x in w)!=1: return None
        core=w[:-1]; negative="नहीं" in core
        if negative and (core.count("नहीं")!=1 or core.index("नहीं")==0): return None
        core=[x for x in core if x!="नहीं"]
        if NEG[lang].intersection(core) or len(core)<2: return None
        # Keep original order and exact final copula; Hindi negation placement is
        # restricted to the predicate portion, not embedded material.
        return (tuple(core),w[-1]),not negative
    return None

def decide(p,h,lang):
    pn,hn=norm(p,lang),norm(h,lang)
    # Exact declarative identity is independent of polarity parsing. Not a claim
    # of real-world truth, just the same asserted string.
    if pn==hn and pn and not any(x in p+h for x in '?？"“”'):
        return "entailment","exact_identity"
    a,b=raw_clause(p,lang),raw_clause(h,lang)
    if a is None or b is None or a[0]!=b[0]: return None,"unsupported"
    return ("entailment" if a[1]==b[1] else "contradiction"),"scoped_copula"

def lexical(p,h,lang):
    a,b=set(tokenise(p,lang)),set(tokenise(h,lang))
    if not b:return "neutral"
    if len(a&b)/len(b)>=.8 and bool(a&NEG[lang])!=bool(b&NEG[lang]): return "contradiction"
    if b<=a:return "entailment"
    return "neutral"

def evaluate(archive):
    path=Path(archive); sha=hashlib.sha256(path.read_bytes()).hexdigest()
    if sha!=SHA256: raise ValueError(f"unexpected XNLI archive SHA256 {sha}")
    c={lang:Counter() for lang in LANGS}; errors={lang:[] for lang in LANGS}; traces=[]
    with zipfile.ZipFile(path) as z, z.open("XNLI-1.0/xnli.test.tsv") as f:
        for row in csv.DictReader(io.TextIOWrapper(f,encoding="utf-8"),delimiter="\t"):
            lang=row["language"]
            if lang not in c:continue
            p,h=row["sentence1"],row["sentence2"]
            pred,rule=decide(p,h,lang); base=lexical(p,h,lang)
            # Gold fields used solely after each decision has been computed.
            gold=row["gold_label"]; d=c[lang]
            d["total"]+=1;d["lexical_correct_total"]+=base==gold;d["gold_"+gold]+=1
            if pred is None:d["abstained"]+=1
            else:
                d["covered"]+=1;d["correct"]+=pred==gold;d["lexical_correct_covered"]+=base==gold
                d["decision_"+pred]+=1;d["rule_"+rule]+=1
                d["false_admission"]+=pred=="entailment" and gold!="entailment"
                d["false_refutation"]+=pred=="contradiction" and gold!="contradiction"
                if pred!=gold and len(errors[lang])<15:errors[lang].append({"pairID":row["pairID"],"rule":rule,"predicted":pred,"gold":gold,"premise":p,"hypothesis":h})
            traces.append((lang,row["pairID"],pred,rule,base,gold))
    return {"dataset":URL,"archive_sha256":sha,"input_columns":["language","sentence1","sentence2"],"counts":{k:dict(v) for k,v in c.items()},"errors":errors,"trace_sha256":hashlib.sha256(json.dumps(traces,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");a=p.parse_args()
    print(json.dumps(evaluate(a.archive),indent=2,sort_keys=True,ensure_ascii=False))
