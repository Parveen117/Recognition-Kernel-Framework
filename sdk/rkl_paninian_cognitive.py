"""Unified source-tree facade; semantic inputs remain explicitly typed."""
from sdk.rkl_paninian_execution import PaninianExecution
from sdk.rkl_paninian_context_learning import ContextLearning
from sdk.rkl_paninian_semantic import SemanticRecognition
from sdk.rkl_paninian_frame_learning import FrameLearning

class PaninianCognitive:
    def __init__(self, presentation, devices, environment, *, semantic_label_contract, context_label_contract, frame_label_contract=None):
        self.execution = PaninianExecution(devices, environment)
        self.context_learning = ContextLearning(presentation, context_label_contract)
        self.context = self.context_learning.context
        self.frame_learning = FrameLearning(frame_label_contract) if frame_label_contract is not None else None
        self.semantic_learning = SemanticRecognition(presentation, semantic_label_contract)

    def inspect(self, junction, claim):
        grammar = self.execution.grammar.recognize(junction)
        semantic, relations = self.context.inspect(claim)
        return {"grammar": grammar, "semantic": semantic, "relations": relations}

    def generate_frame(self, request):
        """Reuse the historical bounded grammar runtime with its full event path."""
        from research.panini_grammar.vertical_slice import generate
        return generate(request)

    def recognize_role(self, readings, *, available=("kartari","karmaṇi")):
        from research.panini_grammar.recognition_upgrade.purpose_query import recognize
        return recognize(readings, available=available)

    def mantra_trace(self, line):
        from research.panini_grammar.recognition_upgrade.verify import trace_line, ledger
        record=trace_line(line)
        return {"record":record,"receipt":ledger(record)}

    def verify_mantra_trace(self, line, receipt, expected_head):
        from research.panini_grammar.recognition_upgrade.verify import trace_line, replay
        return replay(trace_line(line),receipt,expected_head)

    def mimamsa_reference_cases(self):
        """Replay the existing declared finite obligation bank, not a general policy engine."""
        from proof_lab.mimamsa_obligation_closure import build_certificate
        return build_certificate()

    def resolve_angatva(self, evidences):
        """Resolve supplied evidence categories using the existing T70 ladder."""
        from proof_lab.angatva_pramana_ladder import DELAY, resolve
        if type(evidences) not in (list, tuple) or len(evidences)>256:
            raise ValueError("bounded evidence sequence required")
        for e in evidences:
            if (type(e) not in (list, tuple) or len(e)!=2
                    or type(e[0]) is not str or e[0] not in DELAY
                    or type(e[1]) is not str or not 1<=len(e[1])<=256):
                raise ValueError("invalid evidence category or candidate")
        result=resolve(evidences)
        return {**result,"status":("REQUEST_EVIDENCE" if not evidences else
                                  "OPTION" if result["vikalpa"] else "SUPPORTED")}

    def infer_finite(self, rows, subject):
        from sdk.rkl_nyaya import infer
        return infer(rows,subject)

    def recognize_perspectives(self, observations, required):
        from sdk.rkl_perspective import recognize
        return recognize(observations,required)

    def cognitive_cycle(self, request, rows, subject, observations, required, evidences):
        """Caller supplies aligned typed inputs; no automatic semantic mapping."""
        stages={}
        stages["grammar"]=self.generate_frame(request)
        if stages["grammar"]["status"]!="licensed":
            return {"status":"HOLD","stages":stages}
        stages["inference"]=self.infer_finite(rows,subject)
        if stages["inference"]["status"]!="SUPPORTED":
            return {"status":stages["inference"]["status"],"stages":stages}
        stages["perspectives"]=self.recognize_perspectives(observations,required)
        if stages["perspectives"]["status"]!="SUPPORTED" or stages["perspectives"]["uniform_value"] is not True:
            return {"status":"HOLD","stages":stages}
        stages["decision"]=self.resolve_angatva(evidences)
        return {"status":stages["decision"]["status"],"stages":stages}

    def cognitive_memory(self, request, rows, subject, observations, required, evidences,
                         *, knowledge, stages):
        """Return a source-bound memory receipt; caller retains observation and index."""
        result=self.cognitive_cycle(request,rows,subject,observations,required,evidences)
        observation={"schema":"cognitive-cycle-memory/1","request":request,
                     "rows":rows,"subject":subject,"observations":observations,
                     "required":required,"evidences":evidences,"result":result}
        import json
        observation=json.loads(json.dumps(observation,ensure_ascii=False,allow_nan=False))
        return {"observation":observation,"receipt":knowledge.bind(observation,stages)}

    def learn_reviewed_cycle(self, memory, *, knowledge, origin, record, label, authorize):
        """Learn only externally reviewed frame labels, not inferred truth."""
        obs=memory["observation"]
        if not knowledge.verify(obs,memory["receipt"]):
            raise ValueError("invalid memory receipt")
        if obs.get("schema")!="cognitive-cycle-memory/1":
            raise ValueError("invalid cycle schema")
        import json
        actual=self.cognitive_cycle(obs["request"],obs["rows"],obs["subject"],
                                    obs["observations"],obs["required"],obs["evidences"])
        if json.dumps(actual,sort_keys=True)!=json.dumps(obs["result"],sort_keys=True):
            raise ValueError("cycle replay mismatch")
        if type(label) is not int or label not in (0,1) or not authorize(memory):
            raise ValueError("review authorization and binary label required")
        return self.observe("frame",obs["request"],origin,record,label)

    def export_cognitive_memory(self, index, memory, origin, event, *, evaluate, authorize):
        from sdk.paninian_knowledge_iel import export_links
        return export_links(index,[(memory["observation"],memory["receipt"],origin,event)],
                            evaluate=evaluate,authorize=authorize)

    def verify_cognitive_memory(self, index, memory, origin, event, certificate, expected_head,
                                *, replay, evaluate, authorize):
        from sdk.paninian_knowledge_iel import verify_links
        return verify_links(index,[(memory["observation"],memory["receipt"],origin,event)],
                            certificate,expected_head,replay=replay,evaluate=evaluate,authorize=authorize)

    def cognitive_curvature(self, memory, *, knowledge, record):
        if not knowledge.verify(memory["observation"],memory["receipt"]):
            raise ValueError("invalid memory receipt")
        return self.predict("frame",memory["observation"]["request"],record,curvature=True)

    def admit_claim(self, record, claim):
        return self.context.admit(record, claim)

    def execute(self, junction, origin, record, runners, *, authorize):
        return self.execution.execute(junction, origin, record, runners,
                                      authorize=authorize)

    def export_execution_memory(self, *, evaluate):
        return self.execution.export(evaluate=evaluate)

    def restore_execution_memory(self, certificate, expected_head, *, replay, authorize):
        self.execution.restore(certificate, expected_head, replay=replay, authorize=authorize)

    def _learner(self, domain):
        if domain == "grammar":
            return self.execution.grammar
        if domain == "semantic":
            return self.semantic_learning
        if domain == "context":
            return self.context_learning
        if domain == "frame" and self.frame_learning is not None:
            return self.frame_learning
        raise ValueError("unknown or disabled learning domain")

    def observe(self, domain, observation, origin, record, label):
        return self._learner(domain).observe(observation, origin, record, label)

    def receive(self, domain, payload, *, authorize):
        return self._learner(domain).receive(payload, authorize=authorize)

    def predict(self, domain, observation, record, *, curvature=False):
        learner = self._learner(domain)
        if domain in ("context", "frame"):
            return learner.predict(observation, record, curvature=curvature)
        if curvature:
            return learner.curvature_predict(observation, record)
        return learner.predict(observation, record)
