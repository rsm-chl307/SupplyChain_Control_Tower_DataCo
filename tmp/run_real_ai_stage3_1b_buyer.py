"""One authorized Buyer input-token Count; no Planner or Generation request."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.credential_provider import CredentialUnavailable, credential_provider
from src.ai_copilot.decision_controls import (
    TokenCountEvidence, prepare_envelope, validated_count_wire,
)
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, PreparationRejected, build_context
from src.ai_copilot.real_token_count import (
    RealCountRejected, count_real_input_tokens, verify_real_count_evidence,
)
from src.synthetic_context import SyntheticHarness


def main() -> int:
    evidence_path = Path(__file__).resolve().parent / "REAL_AI_STAGE3_1B_BUYER_EVIDENCE.json"
    if evidence_path.exists() or evidence_path.is_symlink():
        print("BLOCKED: Buyer Evidence path already exists")
        return 2
    with SyntheticHarness() as harness:
        outcome = prepare_brief(harness, harness.issue("Baseline"))
        if outcome.status != "VALIDATED" or outcome.review is None:
            print("BLOCKED: Synthetic Planning Brief unavailable")
            return 2
        context = build_context(outcome.review, role="BUYER", now=datetime.now(timezone.utc))
        envelope = prepare_envelope(
            context, "Which products need procurement attention based on inventory risk?",
            review=outcome.review,
        )
        validated_count_wire(envelope)
        if envelope.model_id != FIXED_MODEL_ID:
            print("BLOCKED: fixed Model ID changed")
            return 2
        mock = TokenCountEvidence("OFFLINE_MOCK", FIXED_MODEL_ID,
                                  envelope.count_wire_sha256, 1, "mock-buyer")
        try:
            verify_real_count_evidence(envelope, mock)
        except PreparationRejected:
            pass
        else:
            print("BLOCKED: OFFLINE_MOCK Evidence accepted as REAL_API")
            return 2
        try:
            evidence = count_real_input_tokens(envelope, credential_provider("local_validation"))
            count = verify_real_count_evidence(envelope, evidence)
        except CredentialUnavailable:
            print("BUYER: FAIL credential=unavailable")
            return 1
        except RealCountRejected as error:
            print(json.dumps({
                "role": "BUYER", "status": "FAIL", "code": error.code,
                "http_status": error.http_status,
                "request_id": error.request_id or "unavailable",
                "error_type": error.error_type or "unavailable",
                "error_code": error.error_code or "unavailable",
                "error_param": error.error_param or "unavailable",
            }, sort_keys=True))
            return 1
        with evidence_path.open("x", encoding="utf-8") as stream:
            json.dump(asdict(evidence), stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps({
            "role": "BUYER", "status": "SUCCESS", "http_status": evidence.http_status,
            "model_id": evidence.model_id, "input_tokens": count,
            "source": evidence.source,
            "full_request_sha256": evidence.full_request_sha256,
            "count_projection_sha256": evidence.count_projection_sha256,
            "fingerprints_match": True,
            "request_id": evidence.api_request_id,
            "evidence_path": str(evidence_path),
        }, sort_keys=True))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
