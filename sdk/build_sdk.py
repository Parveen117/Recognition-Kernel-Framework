"""Build a local review wheel using only the SDK and pinned public engine bytes."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
PROJECT="""[build-system]
requires = ["setuptools>=77", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "recognition-kernel-sdk"
version = "1.0.0rc1"
description = "Scoped exact finite Recognition Kernel public review SDK"
readme = "README.md"
requires-python = ">=3.12"
authors = [{name = "Monty"}]
license-files = ["NOTICE.md", "PATENT_NOTICE.md", "GOVERNANCE.md"]
dependencies = []

[project.optional-dependencies]
rkl-curvature = ["numpy>=1.26"]

[tool.setuptools]
packages = ["research", "research.panini_grammar", "research.panini_grammar.recognition_upgrade", "proof_lab", "sdk", "recognition_sdk", "applications", "applications.recognition_unified", "applications.recognition_spectral"]

[tool.setuptools.package-data]
recognition_sdk = ["engine_sources.json", "mapping_catalogue.json", "mapping_demo_requests.json", "cross_representation_design.json"]
"""


def build(destination):
    sys.path.insert(0,str(ROOT))
    try:
        from recognition_sdk import verify_engine_sources
        verify_engine_sources()
    finally:
        sys.path.pop(0)
    manifest=json.loads((ROOT/"recognition_sdk/engine_sources.json").read_text())
    output=Path(destination).resolve()
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rkf-sdk-") as tmp:
        stage=Path(tmp)
        project_files=list(manifest["files"])+[
            "recognition_sdk/__init__.py","recognition_sdk/engine_sources.json",
            "recognition_sdk/rkl.py", "recognition_sdk/rkl_native.py", "sdk/rkl_wasm.py", "sdk/rkl_embedded.py", "sdk/rkl_passport.py", "sdk/rkl_execution_router.py", "sdk/rkl_adaptive_execution.py", "sdk/rkl_execution_evidence.py", "sdk/rkl_iel_bridge.py", "sdk/rkl_native_runner.py",
            "sdk/rkl_learning_demo.py", "sdk/rkl_shared_demo.py",
            "sdk/rkl_exchange.py", "sdk/rkl_semantic.py", "sdk/rkl_composition.py",
            "sdk/rkl_transfer.py", "sdk/rkl_audit.py", "sdk/rkl_network.py",
            "sdk/rkl_feedback.py", "sdk/rkl_physics_adapter.py",
            "sdk/rkl_paninian.py",
            "sdk/rkl_paninian_execution.py",
            "sdk/rkl_paninian_semantic.py",
            "sdk/rkl_paninian_context.py",
            "sdk/rkl_paninian_context_learning.py",
            "sdk/rkl_paninian_cognitive.py", "sdk/rkl_nyaya.py", "sdk/rkl_perspective.py", "sdk/rkl_paninian_frame_learning.py", "sdk/paninian_sdk_example.py", "sdk/paninian_knowledge.py", "sdk/paninian_knowledge_receipt.py", "sdk/paninian_knowledge_iel.py",
            "research/panini_grammar/vertical_slice.py",
            "research/panini_grammar/recognition_upgrade/verify.py",
            "research/panini_grammar/recognition_upgrade/purpose_query.py",
            "proof_lab/karaka_vibhakti_carrier.py",
            "proof_lab/mimamsa_obligation_closure.py",
            "proof_lab/angatva_pramana_ladder.py",
            "proof_lab/lat_atmanepada.py",
            "proof_lab/pada_to_line_external_sandhi.py",
            "proof_lab/sup_vibhakti_resolver_ladder.py",
            "proof_lab/ting_lat_parasmaipada.py",
            "proof_lab/paninian_instruction_format.py",
            "proof_lab/paninian_seam_calculus.py",
            "proof_lab/seam_compensated_confluence_verdict.py",
            "proof_lab/shaiva_sources_nativized.py",
            "proof_lab/shaiva_sources_varga_crystal.py",
            "proof_lab/generalized_euler_emk_dock.py",
            "proof_lab/loop_residue_first_visible_jet_binding.py",
            "proof_lab/native_seam_gap_odd_covariance.py",
            "proof_lab/native_seam_resolvent.py",
            "proof_lab/odd_channel_exchange_law.py",
            "proof_lab/first_visible_jet_seam_quotient.py",
            "proof_lab/semantic_paninian_normalizer.py",
            "proof_lab/semantic_paninian_types.py",
            "applications/recognition_unified/recognition_learning.py",
            "applications/recognition_unified/adaptive_recognition_learning.py",
            "applications/recognition_unified/native_curvature_learning.py",
            "recognition_sdk/physics_examples.py","recognition_sdk/_physics_geometry.py",
            "recognition_sdk/sovereign_safety.py",
            "recognition_sdk/representation_mapping.py",
            "recognition_sdk/cross_representation_prediction.py",
            "recognition_sdk/cross_representation_design.json",
            "recognition_sdk/mapping_catalogue.json","recognition_sdk/mapping_demo_requests.json",
            "NOTICE.md","PATENT_NOTICE.md","GOVERNANCE.md"]
        for relative in project_files:
            target=stage/relative
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/relative,target)
        shutil.copyfile(ROOT/"sdk/README.md",stage/"README.md")
        (stage/"pyproject.toml").write_text(PROJECT,encoding="utf-8")
        # Building is offline and uses preinstalled setuptools and wheel.
        # No registry upload or dependency fetching.
        subprocess.run([sys.executable,"-m","pip","wheel","--no-index","--no-deps",
                        "--no-build-isolation","--wheel-dir",str(output),"."],
                       cwd=stage,check=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist",type=Path,required=True)
    build(parser.parse_args().dist)
