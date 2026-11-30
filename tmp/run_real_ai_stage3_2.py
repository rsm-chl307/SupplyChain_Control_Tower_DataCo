"""One local Count followed by at most one real basic-text Generation."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import CredentialUnavailable, credential_provider
from src.ai_copilot.decision_controls import prepare_basic_text_envelope
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, MAX_INPUT_TOKENS, build_context
from src.ai_copilot.real_basic_generation import (
    RealGenerationRejected, generate_basic_text, verify_real_generation_evidence,
)
from src.ai_copilot.real_token_count import (
    RealCountRejected, count_real_input_tokens, verify_real_count_evidence,
)
from src.synthetic_context import SyntheticHarness


def safe_error(stage, error):
    print(json.dumps({
        "stage": stage, "status": "FAIL", "code": error.code,
        "http_status": error.http_status,
        "request_id": error.request_id or "unavailable",
        "error_type": error.error_type or "unavailable",
        "error_code": error.error_code or "unavailable",
        "error_param": error.error_param or "unavailable",
    }, sort_keys=True))


def main() -> int:
    root = Path(__file__).resolve().parent
    count_path = root / "REAL_AI_STAGE3_2_COUNT_EVIDENCE.json"
    generation_path = root / "REAL_AI_STAGE3_2_GENERATION_EVIDENCE.json"
    if any(path.exists() or path.is_symlink() for path in (count_path, generation_path)):
        print("BLOCKED: Stage 3.2 Evidence output already exists")
        return 2
    with SyntheticHarness() as harness:
        outcome = prepare_brief(harness, harness.issue("Baseline"))
        if outcome.status != "VALIDATED" or outcome.review is None:
            print("BLOCKED: Synthetic Planning Brief unavailable")
            return 2
        context = build_context(outcome.review, role="PLANNER", now=datetime.now(timezone.utc))
        envelope = prepare_basic_text_envelope(
            context, "Name one planning risk shown by this synthetic snapshot, in one sentence.",
            review=outcome.review,
        )
        if envelope.model_id != FIXED_MODEL_ID:
            print("BLOCKED: fixed Model ID changed")
            return 2
        credential = credential_provider("local_validation")
        try:
            count = count_real_input_tokens(envelope, credential)
            counted = verify_real_count_evidence(envelope, count)
        except CredentialUnavailable:
            print("COUNT: FAIL credential=unavailable")
            return 1
        except RealCountRejected as error:
            safe_error("COUNT", error)
            return 1
        if counted > MAX_INPUT_TOKENS:
            print("COUNT: FAIL input_cap_exceeded")
            return 1
        with count_path.open("x", encoding="utf-8") as stream:
            json.dump(asdict(count), stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps({"stage": "COUNT", "status": "SUCCESS",
                          "input_tokens": counted, "source": count.source,
                          "full_request_sha256": count.full_request_sha256,
                          "count_projection_sha256": count.count_projection_sha256,
                          "request_id": count.api_request_id}, sort_keys=True))
        try:
            evidence = generate_basic_text(envelope, count, credential)
            verify_real_generation_evidence(envelope, count, evidence)
        except CredentialUnavailable:
            print("GENERATION: FAIL credential=unavailable")
            return 1
        except RealGenerationRejected as error:
            safe_error("GENERATION", error)
            return 1
        with generation_path.open("x", encoding="utf-8") as stream:
            json.dump(asdict(evidence), stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps({
            "stage": "GENERATION", "status": "SUCCESS", "http_status": evidence.http_status,
            "response_status": evidence.response_status, "model_id": evidence.model_id,
            "request_id": evidence.api_request_id, "response_id": evidence.response_id,
            "input_tokens": evidence.input_tokens, "output_tokens": evidence.output_tokens,
            "total_tokens": evidence.total_tokens,
            "cached_input_tokens": evidence.cached_input_tokens,
            "cache_write_input_tokens": evidence.cache_write_input_tokens,
            "reasoning_output_tokens": evidence.reasoning_output_tokens,
            "output_text_length": evidence.output_text_length,
            "output_text_sha256": evidence.output_text_sha256,
            "full_request_sha256": evidence.full_request_sha256,
            "response_sha256": evidence.response_sha256,
            "evidence_path": str(generation_path),
        }, sort_keys=True))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
