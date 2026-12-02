"""Windows-native Fake acceptance driver. No real credential or HTTP code path."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


CONTAINER = "codex-sandbox-lab-005"
REPOSITORY = "/workspace/SupplyChain_Control_Tower_DataCo"
CONTAINER_TEST_ROOT = REPOSITORY + "/tmp/wp3_generation_native_fake"
TEST_PASSWORD = "synthetic-wp3-owner-password-only"


def docker(*parts: str, allow_failure: bool = False) -> subprocess.CompletedProcess:
    result = subprocess.run(["docker.exe", *parts], capture_output=True, text=True,
                            timeout=30, check=False)
    if result.returncode and not allow_failure:
        raise RuntimeError("Docker test file-transfer command failed")
    return result


def wait_container(path: str, process: subprocess.Popen, seconds: int = 240) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if docker("exec", CONTAINER, "test", "-f", path, allow_failure=True).returncode == 0:
            return
        if process.poll() is not None:
            raise RuntimeError("Container Fake harness exited before expected handoff")
        time.sleep(0.5)
    raise TimeoutError("Container Fake handoff timed out")


def copy_from_container(path: str, destination: Path) -> None:
    docker("cp", f"{CONTAINER}:{path}", str(destination))


def copy_to_container(source: Path, path: str) -> None:
    docker("cp", str(source), f"{CONTAINER}:{path}")


def load_existing_fakes(path: Path):
    spec = importlib.util.spec_from_file_location("wp3_existing_fake_runner_tests", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Existing Fake Runner fixture unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def p1_output(brief_digest: str) -> dict:
    return {"response_version": "1.0", "brief_digest": brief_digest,
            "executive_assessment": {"summary": "Review capacity.",
                "principal_concern": "Service pressure.", "evidence_refs": []},
            "key_findings": [], "root_cause_interpretation": {key: [] for key in
                ("observed_facts", "system_identified_drivers", "ai_interpretations",
                 "unverified_hypotheses", "missing_evidence")},
            "recommendations": [], "decision_trade_offs": [], "further_investigation": [],
            "limitations_and_confidence": {"data_completeness": "Bounded evidence.",
                "evidence_quality": "Published evidence.",
                "directly_supported_conclusions": [], "inferences": [],
                "unsupported_questions": [], "confidence": "Limited",
                "confidence_rationale": "Evidence is bounded."}}


class FakeVerifierStore:
    def load(self):
        from tools.windows_api_runner.generation_owner import OwnerPasswordVerifier
        return OwnerPasswordVerifier.derive(TEST_PASSWORD, salt=b"0123456789abcdef")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runner-root", type=Path, required=True)
    parser.add_argument("--fake-fixture", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.runner_root.resolve(strict=True)))
    from tools.windows_api_runner.api_runner import HttpResult, RunnerError, canonical_json_bytes
    from tools.windows_api_runner.generation_host import HostGenerationExecutor
    from tools.windows_api_runner.generation_owner import HostOwnerPasswordGate
    from tools.windows_api_runner.generation_permit import (
        HostGenerationPermitState, load_host_trust_anchor,
    )

    fakes = load_existing_fakes(args.fake_fixture)
    job_id = uuid.uuid4().hex
    state_root = Path(os.environ["LOCALAPPDATA"]) / "SupplyChainCopilot" / "wp3_native_fake" / job_id
    stage = Path(tempfile.gettempdir()) / "SupplyChainCopilotWP3NativeFake" / job_id
    state_root.mkdir(parents=True, exist_ok=False)
    stage.mkdir(parents=True, exist_ok=False)
    host_exchange = stage / "exchange"
    host_exchange.mkdir()
    container_job = f"{CONTAINER_TEST_ROOT}/{job_id}"
    stdout = (state_root / "container.stdout.log").open("wb")
    stderr = (state_root / "container.stderr.log").open("wb")
    process = subprocess.Popen(
        ["docker.exe", "exec", "-w", REPOSITORY, CONTAINER, "python", "-B",
         "-m", "tools.windows_acceptance.WP3_WINDOWS_NATIVE_FAKE_CONTAINER", "--job", job_id],
        stdout=stdout, stderr=stderr)
    try:
        wait_container(f"{container_job}/prepared.json", process)
        for name in ("prepared.json", "proposal.json", "issuer_public.bin"):
            copy_from_container(f"{container_job}/{name}", stage / name)
        prepared = json.loads((stage / "prepared.json").read_bytes())
        proposal = (stage / "proposal.json").read_bytes()
        issuer_public = load_host_trust_anchor(stage / "issuer_public.bin")
        host_private = Ed25519PrivateKey.generate()  # in memory, never Credential Manager
        host_public_path = stage / "host_public.bin"
        host_public_path.write_bytes(host_private.public_key().public_bytes_raw())
        copy_to_container(host_public_path, f"{container_job}/host_public.bin")
        credentials = fakes.FakeCredentials("synthetic-in-memory-only")
        body = {"id": "resp_wp3_native_fake", "model": "gpt-6-luna",
                "status": "completed",
                "usage": {"input_tokens": 4000, "output_tokens": 50,
                          "total_tokens": 4050,
                          "input_tokens_details": {"cached_tokens": 0}},
                "output": [{"type": "message", "content": [
                    {"type": "output_text", "text": json.dumps(
                        p1_output(prepared["brief_digest"]))}]}]}
        transport = fakes.FakeTransport(result=HttpResult(
            200, "req_wp3_native_fake", canonical_json_bytes(body)))
        state = HostGenerationPermitState(state_root / "host-state.sqlite3")
        if state.recover_unfinished() != 0:
            raise RuntimeError("Fresh Fake Host state unexpectedly has unfinished claims")
        executor = HostGenerationExecutor(
            issuer_public_key=issuer_public, signing_key=host_private,
            owner_gate=HostOwnerPasswordGate(FakeVerifierStore()),
            state=state, credential_store=credentials, transport=transport,
            exchange=host_exchange)
        try:
            executor.authorize(proposal, prompt=lambda _: "wrong-synthetic-password",
                               display=lambda _: None)
        except RunnerError:
            pass
        else:
            raise RuntimeError("Wrong Fake Owner password was accepted")
        proof = executor.authorize(proposal, prompt=lambda _: TEST_PASSWORD,
                                   display=lambda _: None)
        authorization_path = host_exchange / "generation" / "authorizations" / f"{prepared['request_id']}.json"
        if proof != authorization_path.read_bytes() or transport.calls or credentials.calls:
            raise RuntimeError("Fake Owner proof unexpectedly reached transport")
        copy_to_container(authorization_path, f"{container_job}/authorization.json")
        wait_container(f"{container_job}/final_request.json", process)
        final_path = stage / "final_request.json"
        copy_from_container(f"{container_job}/final_request.json", final_path)
        package = final_path.read_bytes()
        tampered = json.loads(package)
        tampered["permit"]["body"]["payload_sha256"] = "0" * 64
        try:
            executor.dispatch(canonical_json_bytes(tampered))
        except RunnerError:
            pass
        else:
            raise RuntimeError("Tampered signed Permit was accepted")
        if transport.calls or credentials.calls:
            raise RuntimeError("Tampered Permit reached Fake transport or credentials")
        result = executor.dispatch(package)
        if result["request_id"] != prepared["request_id"] or result["http_status"] != 200:
            raise RuntimeError("Fake Host response correlation failed")
        if len(transport.calls) != 1 or credentials.calls != 1:
            raise RuntimeError("Fake Host transport call count is not one")
        response_path = host_exchange / "generation" / "responses" / f"{prepared['request_id']}.json"
        if b"synthetic-in-memory-only" in response_path.read_bytes():
            raise RuntimeError("Fake credential appeared in response package")
        copy_to_container(response_path, f"{container_job}/response.json")
        wait_container(f"{container_job}/summary.json", process)
        copy_from_container(f"{container_job}/summary.json", stage / "summary.json")
        summary = json.loads((stage / "summary.json").read_bytes())
        if summary["result"] != "PASS" or summary["request_id"] != prepared["request_id"]:
            raise RuntimeError("Container P1/Archive/Ledger Fake acceptance failed")
        try:
            executor.dispatch(package)
        except RunnerError:
            pass
        else:
            raise RuntimeError("Duplicate Host dispatch was accepted")
        restarted = HostGenerationPermitState(state_root / "host-state.sqlite3")
        if restarted.recover_unfinished() != 0 or restarted.state(result["permit_sha256"]) != "SUCCEEDED":
            raise RuntimeError("Host restart altered completed permit state")
        if len(transport.calls) != 1:
            raise RuntimeError("Duplicate/restart caused Fake redispatch")
        # Separate isolated Host state: synthetic timeout must stay UNKNOWN.
        uncertain_state = HostGenerationPermitState(state_root / "unknown-state.sqlite3")
        uncertain_transport = fakes.FakeTransport(error=TimeoutError("synthetic timeout"))
        uncertain_executor = HostGenerationExecutor(
            issuer_public_key=issuer_public, signing_key=host_private,
            owner_gate=HostOwnerPasswordGate(FakeVerifierStore()),
            state=uncertain_state, credential_store=fakes.FakeCredentials("fake-only"),
            transport=uncertain_transport, exchange=stage / "unknown-exchange")
        try:
            uncertain_executor.dispatch(package)
        except RunnerError:
            pass
        else:
            raise RuntimeError("Synthetic timeout was accepted")
        if (uncertain_state.state(result["permit_sha256"]) != "UNKNOWN"
                or HostGenerationPermitState(state_root / "unknown-state.sqlite3").recover_unfinished() != 0):
            raise RuntimeError("Synthetic UNKNOWN was not durable")
        try:
            uncertain_executor.dispatch(package)
        except RunnerError:
            pass
        else:
            raise RuntimeError("Synthetic UNKNOWN was redispatched")
        if len(uncertain_transport.calls) != 1:
            raise RuntimeError("Synthetic UNKNOWN caused Fake retry")
        output = {"result": "NATIVE_FAKE_PASS", "request_id": prepared["request_id"],
                  "case_id": summary["case_id"], "run_id": summary["run_id"],
                  "proposal_sha256": hashlib.sha256(proposal).hexdigest(),
                  "response_sha256": hashlib.sha256(response_path.read_bytes()).hexdigest(),
                  "p1_status": summary["p1_status"], "ledger_state": summary["ledger_state"],
                  "fake_transport_calls": len(transport.calls),
                  "credential_manager_access": 0, "real_api_calls": 0,
                  "unknown_fake_retried": False, "host_state_dir": str(state_root),
                  "host_exchange_dir": str(stage)}
        print(json.dumps(output, sort_keys=True))
        return 0
    finally:
        stdout.close()
        stderr.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Native Fake acceptance stopped: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
