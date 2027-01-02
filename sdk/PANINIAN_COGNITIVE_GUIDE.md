# Pāṇinian cognitive SDK

One interface over the existing Recognition Kernel, not a separate engine.

## Reproduce locally

Python 3.12, setuptools >=77 and wheel are required for the offline build.
From the repository root:

```sh
python sdk/build_sdk.py --dist /tmp/paninian-dist
python -m venv /tmp/paninian-venv
/tmp/paninian-venv/bin/python -m pip install --no-index --no-deps /tmp/paninian-dist/*.whl
cd /tmp
/tmp/paninian-venv/bin/python -I -m sdk.paninian_sdk_example
/tmp/paninian-venv/bin/python -I -O -m sdk.paninian_sdk_example
```

See [the executable example](paninian_sdk_example.py) and [installed-wheel CI](../.github/workflows/paninian-sdk-wheel.yml).
For curvature prediction install the optional rkl-curvature dependency (NumPy).

## Interface

| Capability | Entry point |
|---|---|
| Grammar and typed semantic comparison | PaninianCognitive.inspect |
| Context memory | admit_claim |
| Historical grammar frames | generate_frame |
| Adaptive role recognition | recognize_role |
| Mantra trace and replay | mantra_trace / verify_mantra_trace |
| Frame learning | observe / receive / predict with domain frame |
| Grammar, semantic and context evidence | observe / receive / predict |
| Adaptive numeric execution | execute |
| IEL execution receipts | export_execution_memory / restore_execution_memory |

The four learning domains use distinct evidence contracts. Labels and authorization are supplied by callers. Typed claims are not unrestricted natural-language parsing. The execution adapter operates on a scoped numeric grammar feature. IEL receipt functions are supplied by the caller.

## Existing foundations

- [Grammar research corpus](../research/panini_grammar/)
- [Compiled instruction format](../proof_lab/paninian_instruction_format.py)
- [Seam calculus](../proof_lab/paninian_seam_calculus.py)
- [Typed semantic normalizer](../proof_lab/semantic_paninian_normalizer.py)
- [Native operator foundation](../operator_foundation/)
- [Historical Paninic CCR work](https://github.com/Monty-Dabas/Publications/tree/main/papers/native-paninic-ccr-return)

These are entry points, not a complete historical integration inventory. The installed wheel stages a scoped dependency closure; it does not package the entire research corpus. No separate HDK repository is assumed.

## Historical knowledge and provenance

From a fresh checkout with Python 3.12:

```sh
python -m sdk.paninian_knowledge research/panini_grammar --output /tmp/pg-index.json
python -m unittest sdk.test_paninian_knowledge sdk.test_paninian_knowledge_receipt
python -m sdk.benchmark_paninian_knowledge
```

The index covers the written stage register, not a complete executable grammar.
The benchmark compares exact receipts for 128 observations and includes snapshot setup.
For the installed wheel, supply the generated JSON index explicitly. Historical references are caller-selected.

```python
import json
from sdk.paninian_knowledge import lookup
from sdk.paninian_knowledge_receipt import PreparedKnowledge
with open("/tmp/pg-index.json", encoding="utf-8") as f:
    index = json.load(f)
print(lookup(index, 1001))
prepared = PreparedKnowledge(index)
observation = {"status": "licensed", "record": "example"}
receipt = prepared.bind(observation, [1001])
if not prepared.verify(observation, receipt):
    raise RuntimeError("provenance mismatch")
```

For native IEL replay, use the public IEL repository at merged commit
`9d3ed14f6d7bff70a31747911603964d6e8d5031`.
The SDK bridge accepts its evaluate/replay functions and caller authorization.
Commitments protect integrity against a retained head; they do not establish semantic relevance or identity authentication.

Release scope: 18 executable historical frames, four scoped learning domains,
written-stage lookup, provenance and native IEL commitment. Full natural-language
parsing, automatic historical reference selection and full grammar execution are outside this release.

## Historical credit

See [historical intellectual attributions](HISTORICAL_ATTRIBUTIONS.md) for primary work references and the distinction between historical inspiration and modern mathematical contributions.

## Unified cognitive cycle

The installed example exercises grammar, finite Nyaya-inspired inference, Jain-inspired standpoint recognition, Mimamsa evidence priority, historical receipts and reviewed frame learning in one run.

| API | Scope |
|---|---|
| infer_finite | Declared finite comparison bank |
| recognize_perspectives | Declared standpoint observations |
| resolve_angatva | Supplied evidence priority |
| cognitive_cycle | Ordered gates; caller aligns all inputs |
| cognitive_memory / learn_reviewed_cycle | Replayable observation and authorized external label |
| export_cognitive_memory / verify_cognitive_memory | Native IEL commitment and retained-head verification |
| cognitive_curvature | Optional frame curvature readout |

Keep the full observation, receipt, historical index and independently retained IEL head. A commitment is not storage of the observation or proof of its truth. The example uses synthetic aligned inputs; it does not infer alignment or historical relevance. Learning does not rewrite grammar or infer its own labels.

Download the wheel and historical index from the successful **Paninian installed SDK** workflow artifact at the desired commit. Run the isolated normal and optimized examples above. Native IEL integration is tested separately against the pinned public IEL checkout. The optional curvature path requires NumPy; it is not part of the dependency-free wheel smoke test.

The installed workflow also records elapsed wall-clock time for the full example, including interpreter startup; this is a smoke-test timing, not a comparative speedup claim.
