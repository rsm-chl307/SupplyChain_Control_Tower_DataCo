"""One exact structured Count followed by at most one local Generation."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import CredentialUnavailable, credential_provider
from src.ai_copilot.decision_controls import prepare_envelope, validated_count_wire
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, MAX_INPUT_TOKENS, build_context
from src.ai_copilot.real_basic_generation import RealGenerationRejected
from src.ai_copilot.real_structured_generation import (
    generate_structured, verify_real_structured_evidence,
)
from src.ai_copilot.real_token_count import (
    RealCountRejected, count_real_input_tokens, verify_real_count_evidence,
)
from src.synthetic_context import SyntheticHarness


def safe_error(stage, error):
    record = {"stage": stage, "status": "FAIL", "code": error.code,
                      "http_status": error.http_status,
                      "request_id": error.request_id or "unavailable",
                      "error_type": error.error_type or "unavailable",
                      "error_code": error.error_code or "unavailable",
                      "error_param": error.error_param or "unavailable"}
    diagnostic = getattr(error, "validation_diagnostic", None)
    if type(diagnostic) is dict:
        record.update({key: diagnostic[key] for key in (
            "validation_stage", "field_path", "reason_code",
            "expected_constraint", "actual_value_type") if key in diagnostic})
    print(json.dumps(record, sort_keys=True))


def main() -> int:
    root = Path(__file__).resolve().parent
    count_path = root / "REAL_AI_STAGE3_3_COUNT_EVIDENCE.json"
    structured_path = root / "REAL_AI_STAGE3_3_STRUCTURED_EVIDENCE.json"
    if any(path.exists() or path.is_symlink() for path in (count_path, structured_path)):
        print("BLOCKED: Stage 3.3 Evidence path already exists")
        return 2
    with SyntheticHarness() as harness:
        outcome = prepare_brief(harness, harness.issue("Baseline"))
        if outcome.status != "VALIDATED" or outcome.review is None:
            print("BLOCKED: Synthetic Planning Brief unavailable")
            return 2
        context = build_context(outcome.review, role="PLANNER", now=datetime.now(timezone.utc))
        envelope = prepare_envelope(
            context,
            "Give one concise, evidence-based planning risk finding from this synthetic snapshot. "
            "Use evidence_refs for citations and avoid numbers in narrative text.",
            review=outcome.review,
        )
        validated_count_wire(envelope)
        if envelope.model_id != FIXED_MODEL_ID:
            print("BLOCKED: fixed model changed")
            return 2
        prior_count = json.loads((root / "REAL_AI_STAGE3_2_COUNT_EVIDENCE.json").read_text())
        if prior_count.get("full_request_sha256") == envelope.wire_sha256:
            print("BLOCKED: structured request unexpectedly matches Stage 3.2")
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
            evidence = generate_structured(envelope, count, context, outcome.review, credential)
            verify_real_structured_evidence(envelope, count, evidence)
        except CredentialUnavailable:
            print("GENERATION: FAIL credential=unavailable")
            return 1
        except RealGenerationRejected as error:
            safe_error("GENERATION", error)
            return 1
        with structured_path.open("x", encoding="utf-8") as stream:
            json.dump(asdict(evidence), stream, sort_keys=True, indent=2)
            stream.write("\n")
        generated = evidence.generation
        print(json.dumps({"stage": "GENERATION", "status": "SUCCESS",
                          "source": evidence.source, "schema_validation": evidence.schema_validation,
                          "http_status": generated.http_status,
                          "response_status": generated.response_status,
                          "model_id": generated.model_id,
                          "request_id": generated.api_request_id,
                          "response_id": generated.response_id,
                          "input_tokens": generated.input_tokens,
                          "output_tokens": generated.output_tokens,
                          "total_tokens": generated.total_tokens,
                          "structured_json_sha256": evidence.structured_json_sha256,
                          "full_request_sha256": generated.full_request_sha256,
                          "count_projection_sha256": generated.count_projection_sha256,
                          "evidence_path": str(structured_path)}, sort_keys=True))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
