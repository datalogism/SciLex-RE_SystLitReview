"""Run every analysis on the frozen inputs of ./data and write ./outputs.

    python run_all.py            # checks data/MANIFEST.json first
"""

from __future__ import annotations

import hashlib
import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["01_v6_agreement.py", "02_model_vs_expert.py", "03_expert_review_of_proposals.py",
         "04_coverage.py", "05_v6_to_v7.py", "06_audit_sample.py", "07_v1_vs_release.py", "11_window_bias.py", "12_sensitivity.py",
         "15_claude_agent_vs_expert.py", "16_llm_by_origin.py",
         "17_confidence_and_evidence.py"]


def check_manifest() -> None:
    manifest = json.loads((HERE / "data" / "MANIFEST.json").read_text(encoding="utf-8"))
    bad = [name for name, digest in manifest["files"].items()
           if hashlib.sha256((HERE / "data" / name).read_bytes()).hexdigest() != digest]
    if bad:
        sys.exit(f"inputs differ from data/MANIFEST.json: {bad}")
    print(f"inputs OK ({len(manifest['files'])} files, frozen {manifest['frozen_at']})")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(HERE))
    check_manifest()
    for step in STEPS:
        print(f"\n== {step}")
        sys.argv = [step]
        runpy.run_path(str(HERE / step), run_name="__main__")
