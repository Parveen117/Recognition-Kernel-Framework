"""Run outside checkout with the installed SDK: python -m sdk.paninian_sdk_example."""
from fractions import Fraction
from proof_lab.semantic_paninian_types import SemanticPresentation, RelationSpec, TypedClaim
from sdk.rkl_execution_router import Device
from sdk.rkl_paninian_cognitive import PaninianCognitive

def main():
    p=SemanticPresentation(
        entity_aliases={"iron":("iron",),"metal":("iron",),"heat":("heat",)},
        predicate_aliases={"responds to":("responds",)},
        entity_types={"iron":"material","heat":"stimulus"},
        ontology_parents={},
        relation_specs={"responds":RelationSpec(("material",),("stimulus",))},
        source_pins={})
    c=PaninianCognitive(p,[Device("host","native-c99",32,64,8,1)],"demo",
        semantic_label_contract="review",context_label_contract="review",frame_label_contract="review")
    claim=TypedClaim("Iron responds to heat","iron","responds to","heat")
    if not c.admit_claim("one",claim)[0]:
        raise RuntimeError("claim not admitted")
    result=c.inspect(("i","i"),claim)
    if result["grammar"]["normal_form"] != ("I",) or result["semantic"].canonical is None:
        raise RuntimeError("recognition mismatch")
    c.observe("context",claim,"local","two",0)
    result=c.execute(("i","i"),"local","three",{"host":lambda x:(-2*x[0],)},authorize=lambda e:True)
    if result["execution"]["status"]!="PASS":
        raise RuntimeError("execution mismatch")
    from research.panini_grammar.vertical_slice import DEFAULT_REQUEST
    for root,sense in (("gam","motion"),("bhU","being"),("labh","obtain")):
        for number in ("singular","dual","plural"):
            for boundary in ("samhita","avasana"):
                request=dict(DEFAULT_REQUEST,root_lexeme=root,root_sense=sense,
                             agent_number=number,verb_number=number,boundary=boundary)
                frame=c.generate_frame(request)
                if frame["status"]!="licensed" or not frame["events"]["verbal"]:
                    raise RuntimeError("historical frame mismatch")
    if c.generate_frame(dict(DEFAULT_REQUEST,verb_number="dual"))["status"]!="rejected":
        raise RuntimeError("agreement control failed")
    if c.generate_frame(dict(DEFAULT_REQUEST,root_lexeme="unknown"))["status"]!="unsupported":
        raise RuntimeError("domain control failed")
    c.observe("frame",dict(DEFAULT_REQUEST),"local","frame-one",1)
    frame,prob=c.predict("frame",dict(DEFAULT_REQUEST),"frame-two")
    if frame["status"]!="licensed" or prob!=(Fraction(1,3),Fraction(2,3)):
        raise RuntimeError("frame learning mismatch")
    role=c.recognize_role({"karmaṇi":3})
    if role["status"]!="REQUEST_EVIDENCE" or role["requested_contexts"]!=["kartari"]:
        raise RuntimeError("adaptive query mismatch")
    if c.recognize_role({"karmaṇi":3,"kartari":1})!={"status":"SUPPORTED","role":"agent","requested_contexts":[]}:
        raise RuntimeError("role resolution mismatch")
    if c.recognize_role({"kartari":1,"karmaṇi":2})["status"]!="CONTRADICTION":
        raise RuntimeError("contradiction control failed")
    from proof_lab.pada_to_line_external_sandhi import LINES
    for line in LINES:
        result=c.mantra_trace(line)
        receipt=result["receipt"]
        if not c.verify_mantra_trace(line,receipt,receipt["head"]):
            raise RuntimeError("mantra replay mismatch")
        if c.verify_mantra_trace(line,receipt,"0"*64):
            raise RuntimeError("wrong head accepted")
    cert=c.mimamsa_reference_cases()
    if not all(cert["checks"].values()) or cert["closures"]["T4"]["K_M"]!=1:
        raise RuntimeError("Mimamsa reference replay failed")
    if c.resolve_angatva([])["status"]!="REQUEST_EVIDENCE":
        raise RuntimeError("empty evidence must abstain")
    if c.resolve_angatva([("liṅga","A"),("liṅga","B")])["status"]!="OPTION":
        raise RuntimeError("equal evidence must retain options")
    if c.resolve_angatva([("liṅga","A"),("śruti","B")])["angin"]!="B":
        raise RuntimeError("evidence precedence failed")
    bank={"subject":(True,None),"example":(True,True),"other":(False,False)}
    if c.infer_finite(bank,"subject")["status"]!="SUPPORTED":
        raise RuntimeError("finite inference failed")
    if c.infer_finite(dict(bank,other=(True,False)),"subject")["status"]!="CONTRADICTION":
        raise RuntimeError("counterexample ignored")
    if c.infer_finite(dict(bank,other=(True,None)),"subject")["status"]!="REQUEST_EVIDENCE":
        raise RuntimeError("missing evidence ignored")
    views=("a","b")
    for obs,status in [
        ([("a",True),("b",False)],"PERSPECTIVE_DEPENDENT"),
        ([("a",True),("a",False),("b",False)],"CONTRADICTION"),
        ([("a",True)],"REQUEST_EVIDENCE"),
        ([("a",True),("b",True)],"SUPPORTED")]:
        result=c.recognize_perspectives(obs,views)
        if result["status"]!=status or result!=c.recognize_perspectives(list(reversed(obs)),views):
            raise RuntimeError("standpoint recognition mismatch")
    args=(dict(DEFAULT_REQUEST),bank,"subject",[("a",True),("b",True)],views,[("śruti","B")])
    result=c.cognitive_cycle(*args)
    if result["status"]!="SUPPORTED" or len(result["stages"])!=4:
        raise RuntimeError("cycle composition failed")
    bad=c.cognitive_cycle(args[0],dict(bank,other=(True,False)),*args[2:])
    if bad["status"]!="CONTRADICTION" or "decision" in bad["stages"]:
        raise RuntimeError("cycle failed to stop on counterexample")
    bad=c.cognitive_cycle(*args[:3],[("a",True),("b",False)],*args[4:])
    if bad["status"]!="HOLD" or "decision" in bad["stages"]:
        raise RuntimeError("cycle failed to retain perspective difference")
    from sdk.paninian_knowledge_receipt import PreparedKnowledge
    index={"schema":"pg-written-index/1","latest":1,"stages":[
        {"stage":1,"path":"fixture.md","sha256":"a"*64,"title":"fixture","state":None}]}
    knowledge=PreparedKnowledge(index)
    memory=c.cognitive_memory(*args,knowledge=knowledge,stages=[1])
    if not knowledge.verify(memory["observation"],memory["receipt"]):
        raise RuntimeError("cycle receipt mismatch")
    c.learn_reviewed_cycle(memory,knowledge=knowledge,origin="local",record="review-cycle",
                           label=1,authorize=lambda m:True)
    _,prob=c.predict("frame",args[0],"after-review")
    if prob!=(Fraction(1,4),Fraction(3,4)):
        raise RuntimeError("review feedback mismatch")
    import copy
    bad=copy.deepcopy(memory)
    bad["observation"]["subject"]="altered"
    try:
        c.learn_reviewed_cycle(bad,knowledge=knowledge,origin="local",record="bad",
                               label=1,authorize=lambda m:True)
    except ValueError:
        pass
    else:
        raise RuntimeError("tampered cycle accepted")
    cert=c.export_cognitive_memory(index,memory,"local","cycle",evaluate=lambda events:events,
                                   authorize=lambda _:True)
    if len(cert)!=1 or cert[0]["receipt_sha256"]!=memory["receipt"]["sha256"]:
        raise RuntimeError("cycle IEL dispatch mismatch")
    print("PASS: Paninian cognitive SDK, 18 historical frames and frame learning")

if __name__=="__main__":
    main()
