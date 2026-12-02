"""Windows-only acceptance harness using the repository's existing FakeTransport."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import sys
import tempfile
import time


def load_existing_fake_fixture(path: Path):
    spec = importlib.util.spec_from_file_location("existing_fake_runner_tests", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Existing FakeTransport fixture could not be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "FakeCredentials") or not hasattr(module, "FakeTransport"):
        raise RuntimeError("Existing FakeTransport fixture is incomplete")
    return module


class LocalFakeExchange:
    """Minimal local file exchange used only for a FakeTransport UNKNOWN check."""

    def __init__(self, root: Path):
        self.local_exchange = root
        self.requests_dir = root / "requests"
        self.responses_dir = root / "responses"
        self.requests_dir.mkdir(parents=True, exist_ok=True)
        self.responses_dir.mkdir(parents=True, exist_ok=True)
        self.returned = {}

    def fetch_requests(self):
        return tuple(sorted(self.requests_dir.glob("*.json")))

    def upload_response(self, response_path, request_id):
        self.returned[request_id] = Path(response_path).read_bytes()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runner-root", required=True)
    parser.add_argument("--container", required=True)
    parser.add_argument("--container-exchange", required=True)
    parser.add_argument("--host-exchange", required=True)
    parser.add_argument("--fake-fixture", required=True)
    parser.add_argument("--expected-case", default="EV-02")
    parser.add_argument("--timeout-seconds", type=int, default=360)
    args = parser.parse_args()

    runner_root = Path(args.runner_root).resolve(strict=True)
    sys.path.insert(0, str(runner_root))
    fixtures = load_existing_fake_fixture(Path(args.fake_fixture).resolve(strict=True))

    from tools.windows_api_runner.api_runner import (
        ALLOWED_MODEL, OPERATION, ApiRunner, ExecutionStateStore, HttpResult,
        RunnerError, canonical_json_bytes, read_request_file, validate_request_package,
    )
    from tools.windows_api_runner.auto_run_policy import LocalAutoRunPolicy
    from tools.windows_api_runner.worker import DockerCliExchange, WindowsRunnerWorker

    fake_credentials = fixtures.FakeCredentials("fake-only-test-credential")
    fake_transport = fixtures.FakeTransport(result=HttpResult(
        200, "req_fake_windows_e2e", b'{"model":"gpt-6-luna","input_tokens":1234}'))
    policy = LocalAutoRunPolicy(
        True, (OPERATION,), (ALLOWED_MODEL,), (args.expected_case,),
        1, 1_048_576, 786_432)

    with tempfile.TemporaryDirectory(prefix="p5-fake-worker-state-") as state_dir:
        state_store = ExecutionStateStore(Path(state_dir) / "fake-state.sqlite3")
        runner = ApiRunner(fake_credentials, fake_transport, state_store)
        if runner.credential_store is not fake_credentials or runner.transport is not fake_transport:
            raise RuntimeError("Fake-only dependencies were not bound to ApiRunner")
        exchange = DockerCliExchange(
            args.container, args.container_exchange, args.host_exchange)
        worker = WindowsRunnerWorker(
            exchange=exchange, runner=runner,
            policy_path=Path(state_dir) / "unused-real-policy.json",
            policy_loader=lambda _path: policy)

        deadline = time.monotonic() + args.timeout_seconds
        while time.monotonic() < deadline:
            try:
                requests = exchange.fetch_requests()
            except RunnerError:
                time.sleep(1)
                continue
            requests = tuple(path for path in requests if path.name.endswith(".json"))
            if requests:
                if len(requests) != 1:
                    raise RuntimeError("Isolated fake exchange contains unexpected requests")
                request_path = requests[0]
                request = read_request_file(request_path)
                package = request.package
                if package["case_id"] != args.expected_case:
                    raise RuntimeError("Fake E2E request Case does not match the expected Case")
                if request_path.name != f"{package['request_id']}.json":
                    raise RuntimeError("Request filename and UUID differ")

                # Exercise Windows-side invalid package validation without transport.
                invalid_cases = []
                tampered = dict(package)
                tampered["payload"] = dict(package["payload"])
                tampered["payload"]["input"] = "tampered synthetic input"
                invalid_cases.append(tampered)
                bad_operation = dict(package)
                bad_operation["operation"] = "responses_generation"
                invalid_cases.append(bad_operation)
                bad_uuid = dict(package)
                bad_uuid["request_id"] = "not-a-uuid"
                invalid_cases.append(bad_uuid)
                extra_field = dict(package)
                extra_field["unexpected"] = True
                invalid_cases.append(extra_field)
                for candidate in invalid_cases:
                    try:
                        validate_request_package(canonical_json_bytes(candidate))
                    except RunnerError:
                        continue
                    raise RuntimeError("An invalid synthetic Request Package was accepted")
                if fake_transport.calls or fake_credentials.calls:
                    raise RuntimeError("Validation tests unexpectedly reached FakeTransport")

                # A valid UUID under a different filename must also be rejected by the Worker.
                wrong_name = exchange.requests_dir / "00000000-0000-4000-8000-000000000099.json"
                wrong_name.write_bytes(request_path.read_bytes())
                before = len(fake_transport.calls)
                # The rejection is expected; capture its log locally so the
                # acceptance stderr contains only unexpected failures.
                capture = logging.Logger("fake-e2e-expected-filename-rejection")
                messages = []
                class Capture(logging.Handler):
                    def emit(self, record):
                        messages.append(record.getMessage())
                capture.addHandler(Capture())
                original_logger = worker.logger
                worker.logger = capture
                try:
                    rejected = worker._process_path(wrong_name, policy)
                finally:
                    worker.logger = original_logger
                wrong_name.unlink(missing_ok=True)
                if (rejected != 0 or len(fake_transport.calls) != before
                        or not any("filename does not match" in message for message in messages)):
                    raise RuntimeError("Wrong-filename UUID was not safely rejected")

                worker.poll_once()

                response_path = exchange.responses_dir / f"{package['request_id']}.json"
                if response_path.is_file() and exchange.has_response(package["request_id"]):
                    response_bytes = response_path.read_bytes()
                    response = json.loads(response_bytes)
                    identity_fields = (
                        "request_id", "case_id", "run_id", "operation", "model",
                        "payload_digest", "brief_digest", "provider_request_digest",
                        "count_projection_digest", "run_manifest_sha256")
                    if any(response.get(field) != package.get(field) for field in identity_fields):
                        raise RuntimeError("Fake Worker response identity does not match request")
                    if response.get("http_status") != 200 or response.get("response_body", {}).get("input_tokens") != 1234:
                        raise RuntimeError("Existing FakeTransport response was not collected")

                    # Re-poll and construct a fresh Worker against the same durable state.
                    worker.poll_once()
                    restarted = WindowsRunnerWorker(
                        exchange=exchange, runner=runner,
                        policy_path=Path(state_dir) / "unused-real-policy.json",
                        policy_loader=lambda _path: policy)
                    restarted.poll_once()
                    if len(fake_transport.calls) != 1 or fake_credentials.calls != 1:
                        raise RuntimeError("Duplicate poll/restart caused another Fake dispatch")

                    # Exercise uncertain transport/restart safety with the same existing FakeTransport.
                    unknown_root = Path(state_dir) / "unknown-case"
                    unknown_exchange = LocalFakeExchange(unknown_root / "exchange")
                    unknown_package = dict(package)
                    unknown_package["request_id"] = "00000000-0000-4000-8000-000000000098"
                    unknown_package["run_id"] = package["run_id"] + "-unknown-test"
                    unknown_path = unknown_exchange.requests_dir / f"{unknown_package['request_id']}.json"
                    unknown_path.write_bytes(canonical_json_bytes(unknown_package) + b"\n")
                    unknown_request = read_request_file(unknown_path)
                    unknown_credentials = fixtures.FakeCredentials("another-fake-only-credential")
                    unknown_transport = fixtures.FakeTransport(error=TimeoutError("synthetic uncertain transport"))
                    unknown_state = ExecutionStateStore(unknown_root / "unknown-state.sqlite3")
                    unknown_runner = ApiRunner(unknown_credentials, unknown_transport, unknown_state)
                    unknown_worker = WindowsRunnerWorker(
                        exchange=unknown_exchange, runner=unknown_runner,
                        policy_path=unknown_root / "unused-real-policy.json",
                        policy_loader=lambda _path: policy)
                    unknown_worker.poll_once()
                    unknown_state_row = unknown_state.execution(unknown_package["request_id"])
                    if unknown_state_row is None or unknown_state_row[5] != "UNKNOWN":
                        raise RuntimeError("Fake uncertain transport did not remain UNKNOWN")
                    restarted_unknown_worker = WindowsRunnerWorker(
                        exchange=unknown_exchange, runner=unknown_runner,
                        policy_path=unknown_root / "unused-real-policy.json",
                        policy_loader=lambda _path: policy)
                    restarted_unknown_worker.poll_once()
                    if len(unknown_transport.calls) != 1 or unknown_credentials.calls != 1:
                        raise RuntimeError("UNKNOWN restart caused another Fake dispatch")

                    print(json.dumps({
                        "result": "FAKE_WINDOWS_WORKER_PASS",
                        "request_id": package["request_id"],
                        "case_id": package["case_id"],
                        "run_id": package["run_id"],
                        "operation": package["operation"],
                        "model": package["model"],
                        "request_package_sha256": hashlib.sha256(request_path.read_bytes()).hexdigest(),
                        "response_package_sha256": hashlib.sha256(response_bytes).hexdigest(),
                        "payload_sha256": package["payload_digest"],
                        "count_projection_sha256": package.get("count_projection_digest"),
                        "fake_transport": type(fake_transport).__name__,
                        "fake_transport_calls": len(fake_transport.calls),
                        "fake_credential_provider": type(fake_credentials).__name__,
                        "fake_credential_calls": fake_credentials.calls,
                        "docker_response_bytes_verified": True,
                        "invalid_package_cases_rejected": len(invalid_cases) + 1,
                        "duplicate_poll_and_restart_redispatched": False,
                        "unknown_restart_redispatched": False,
                        "unknown_case_state": unknown_state_row[5],
                    }, sort_keys=True))
                    return 0
            time.sleep(1)

        raise RuntimeError("Timed out waiting for the isolated P5 request/response workflow")


if __name__ == "__main__":
    raise SystemExit(main())
