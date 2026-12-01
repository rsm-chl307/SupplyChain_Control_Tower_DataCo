"""One-off Stage 3.1 Count-only execution; never calls Generation."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import CredentialUnavailable, credential_provider
from src.ai_copilot.decision_controls import prepare_envelope
from src.ai_copilot.decision_prep import MAX_INPUT_TOKENS, build_context
from src.ai_copilot.real_token_count import (
    RealCountRejected, count_real_input_tokens, verify_real_count_evidence,
)
from src.synthetic_context import SyntheticHarness


def main() -> int:
    root = Path(__file__).resolve().parent
    output_paths = {
        "PLANNER": root / "REAL_AI_STAGE3_1_PLANNER_COUNT_EVIDENCE.json",
        "BUYER": root / "REAL_AI_STAGE3_1_BUYER_COUNT_EVIDENCE.json",
    }
    if any(path.exists() or path.is_symlink() for path in output_paths.values()):
        print("BLOCKED: evidence output already exists")
        return 2
    with SyntheticHarness() as harness:
        outcome = prepare_brief(harness, harness.issue("Baseline"))
        if outcome.status != "VALIDATED" or outcome.review is None:
            print("BLOCKED: synthetic Planning Brief unavailable")
            return 2
        review = outcome.review
        trials = {}
        for role, question in (
            ("PLANNER", "Which products have the highest service risk?"),
            ("BUYER", "Which products need procurement attention based on inventory risk?"),
        ):
            context = build_context(review, role=role, now=datetime.now(timezone.utc))
            trials[role] = prepare_envelope(context, question, review=review)
        credential = credential_provider("local_validation")
        for role in ("PLANNER", "BUYER"):
            envelope = trials[role]
            try:
                evidence = count_real_input_tokens(envelope, credential)
                matched = verify_real_count_evidence(envelope, evidence)
            except CredentialUnavailable as exc:
                print(f"{role}: FAIL credential={exc}")
                return 1
            except RealCountRejected as exc:
                print(f"{role}: FAIL code={exc.code} http_status={exc.http_status} request_id={exc.request_id}")
                return 1
            except Exception as exc:
                print(f"{role}: FAIL local_type={type(exc).__name__}")
                return 1
            try:
                with output_paths[role].open("x", encoding="utf-8") as stream:
                    json.dump(asdict(evidence), stream, sort_keys=True, indent=2)
                    stream.write("\n")
            except OSError:
                print(f"{role}: FAIL evidence_save")
                return 1
            print(json.dumps({
                "role": role, "status": "SUCCESS", "source": evidence.source,
                "model_id": evidence.model_id, "input_tokens": matched,
                "within_8000_cap": matched <= MAX_INPUT_TOKENS,
                "full_request_sha256": evidence.full_request_sha256,
                "count_projection_sha256": evidence.count_projection_sha256,
                "fingerprints_match": True, "api_request_id": evidence.api_request_id,
                "http_status": evidence.http_status,
                "evidence_path": str(output_paths[role]),
            }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
