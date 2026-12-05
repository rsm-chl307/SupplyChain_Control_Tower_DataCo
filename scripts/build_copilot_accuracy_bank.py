"""Build the Copilot accuracy question bank (ground truth first; Owner request 2026-12-05, item 10).

Runs the approved engine on the pinned extended demo, computes every expected answer from its outputs and
writes the bank. No AI or network call. Usage:

    .venv312/bin/python -B scripts/build_copilot_accuracy_bank.py [output.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ai_copilot.accuracy_bank import attach_universe, build_bank, engine_outputs  # noqa: E402

DEFAULT_OUT = Path("docs/ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_ACCURACY_BANK_V1.json")

if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    outputs = engine_outputs()
    bank = attach_universe(build_bank(outputs), outputs)
    target.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(bank['questions'])} questions -> {target}")
