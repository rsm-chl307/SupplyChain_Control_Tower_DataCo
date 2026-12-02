"""Isolated Container half of WP3 native Fake acceptance. Never calls a provider."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src.ai_copilot.windows_generation_dispatch import (
    collect_generation_response, finalize_generation_dispatch,
    prepare_generation_proposal,
)
from tests import test_windows_generation_ledger as ledger_tests
from tools.windows_api_runner.api_runner import canonical_json_bytes


ROOT = Path(__file__).resolve().parent / "wp3_generation_native_fake"


def wait_file(path: Path, seconds: int = 240) -> bytes:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.is_file() and not path.is_symlink():
            return path.read_bytes()
        time.sleep(0.5)
    raise TimeoutError(f"Expected test handoff did not arrive: {path.name}")


def write_once(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{32}", args.job):
        raise ValueError("Test job ID must be a new UUID hex")
    job = ROOT / args.job
    job.mkdir(parents=True, exist_ok=False)
    fixture = ledger_tests.HostClaimTests("test_valid_host_proof_claims_once_and_restarts")
    try:
        fixture.setUp()
        namespace = fixture.namespace()
        issuer = Ed25519PrivateKey.generate()
        prepared = prepare_generation_proposal(
            namespace=namespace, campaign=fixture.campaign, archive=fixture.archive,
            case=fixture.case, review=fixture.review, request=fixture.request,
            token_evidence=fixture.count, signer=issuer)
        proposal = prepared.proposal_path.read_bytes()
        write_once(job / "proposal.json", proposal)
        write_once(job / "issuer_public.bin", issuer.public_key().public_bytes_raw())
        write_once(job / "prepared.json", canonical_json_bytes({
            "request_id": prepared.request_id, "case_id": fixture.case["id"],
            "run_id": fixture.review._draft._bundle._context.run_id,
            "brief_digest": fixture.review.content_digest,
            "proposal_sha256": hashlib.sha256(proposal).hexdigest(),
        }))
        host_public = wait_file(job / "host_public.bin")
        if len(host_public) != 32:
            raise ValueError("Host Fake public key length invalid")
        fixture.host_public_path.write_bytes(host_public)
        authorization = wait_file(job / "authorization.json")
        final = finalize_generation_dispatch(
            prepared=prepared, host_authorization=authorization,
            namespace=namespace, campaign=fixture.campaign, archive=fixture.archive,
            case=fixture.case, review=fixture.review, request=fixture.request,
            token_evidence=fixture.count, signer=issuer)
        final_bytes = final.package_path.read_bytes()
        write_once(job / "final_request.json", final_bytes)
        host_response = wait_file(job / "response.json")
        response_path = namespace.container_exchange / "generation" / "responses" / f"{final.request_id}.json"
        response_path.parent.mkdir(parents=True, exist_ok=True)
        write_once(response_path, host_response)
        result = collect_generation_response(
            final=final, namespace=namespace, campaign=fixture.campaign,
            archive=fixture.archive, case=fixture.case, review=fixture.review,
            request=fixture.request, token_evidence=fixture.count,
            signer_public_key=issuer.public_key())
        events = fixture.archive.dispatch_events(final.request_id)
        reservation = fixture.campaign.reservation(fixture.case["id"])
        summary = {
            "result": "PASS" if result.status == "SUCCEEDED" and len(events) == 2 else "FAIL",
            "request_id": final.request_id, "case_id": fixture.case["id"],
            "run_id": fixture.review._draft._bundle._context.run_id,
            "proposal_sha256": hashlib.sha256(proposal).hexdigest(),
            "authorization_sha256": hashlib.sha256(authorization).hexdigest(),
            "final_request_sha256": hashlib.sha256(final_bytes).hexdigest(),
            "response_sha256": hashlib.sha256(host_response).hexdigest(),
            "p1_status": result.status,
            "archive_events": [event["event_type"] for event in events],
            "ledger_state": reservation["state"],
            "charge": None,
        }
        write_once(job / "summary.json", canonical_json_bytes(summary))
        print(json.dumps(summary, sort_keys=True))
        return 0 if summary["result"] == "PASS" and reservation["state"] == "UNKNOWN" else 1
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Fake Container acceptance stopped: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
