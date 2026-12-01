# Local Real Input Token Count E2E Preflight

**Date:** 2026-11-24
**Scope:** Preparation and read-only verification only. No request was prepared or dispatched.

## Verdict

**NOT READY** for the one real Input Token Count E2E at this moment. The repository has approved synthetic sources and callable APIs to create a fresh EV-05 workflow, and the exchange/Runner handoff has prior acceptance evidence. However, there is no current trusted Run/Brief/ProviderRequest, no workflow UUID, and no prepared package. The P5 orchestrator has no operator CLI, and its `ValidatedBrief` must remain live in the issuing harness process until collection. Additionally, a real Input Token Count dispatch still requires separate explicit Owner authorization; this preflight is not that authorization.

No code, tests, configuration, Ledger, or Runner state was modified. No request package was created.

## Historical EV-05 Evidence

The original record is `EV05_COUNT` in `src/ai_copilot/token_count_evidence.py`; the historical execution is described in `docs/ai_copilot/AI_COPILOT_V1_2_P5_LIVE_TOKEN_COUNT_TEST_REPORT.md` and reconciled in `tmp/WINDOWS_API_RUNNER_CONSOLIDATED_ACCEPTANCE_REPORT.md`.

It records 7,471 input tokens, HTTP 200, alias `gpt-6-luna`, OpenAI request ID `req_dc236dcf5d604305a7e587eaae14e7a8`, and the full/projection digests below:

- Full payload: `e163dbcfe524984ae23bc4084ea85007ec66b8b4f83ef7f12eefd45d1677a69c`
- Count projection: `e1ccdfb7e31f0a5331fe616e807f40fdc421dc02ee1f53731c4174358212b72f`

That Run and payload were transient and closed. The evidence record lacks Run ID, manifest, Brief and ProviderRequest digests, fixture/evidence references, Runner UUID, execution profile, and response-package identity. The historical request ID is the API's `req_...` ID, not a Runner UUID. A later EV-05 record counted 7,477 tokens for different full and projection digests. The existing evidence gate binds counts to both exact payload digests, and the regression suite verifies the original 7,471 record is stale for the current fresh EV-05 request. **Neither historical count is reusable for a newly issued Run.** Do not reconstruct trusted objects from either record.

## Trusted Inputs and Creation Source

The authoritative case is `EV-05` in `docs/ai_copilot/p5_offline_evaluation/cases.v2.json`: fixture `v1_1`, scenario `Baseline`, `max_records: 4`, and `comparison: true`.

The repository provides a trusted creation path:

1. `SyntheticHarness()` reads the pinned synthetic fixture, runs the existing deterministic planning workflow in its own temporary workspace, validates published Run artifacts, and issues a live `SyntheticContext` with `issue("Baseline")` (`src/synthetic_context.py`).
2. For EV-05, the caller constructs the same-Run Baseline/Demand_Surge comparison from the harness-issued context and calls `prepare_brief(..., comparison=..., max_records=4)` (`src/ai_brief/adapter.py`, `src/ai_brief/workflow.py`). The harness-issued context, manifest and artifacts are verified; the Brief is not accepted from a file or reconstructed from hashes.
3. `build_request()` makes the exact `ProviderRequest` from that `ValidatedBrief` (`src/ai_copilot/provider.py`) with model `gpt-6-luna`, `max_output_tokens=25000`, timeout 180 seconds, and profile `P5_PAID_ACCEPTANCE`.
4. `P5TokenCountOrchestrator.prepare("EV-05", review, request)` validates the case/Run/Brief/request and creates the Runner UUID and package. `create_windows_handoff(uuid)` produces the copy and Runner commands.

The P5 case binding in `src/ai_copilot/windows_runner_exchange.py::_validate_case_run` enforces the case's fixture, scenario, comparison presence and record limit. Existing offline tests build P5 contexts using these trusted components. No fresh trusted objects were issued during this audit.

**Lifecycle constraint:** `ValidatedBrief.verify()` depends on the live issuer/harness context. The workflow DB persists identifiers and digests, not a replacement trusted Brief. Keep the issuing Python process, harness, `ValidatedBrief`, and exact `ProviderRequest` alive through the manual Windows exchange and `collect_response()`. If the process/context is lost, stop; do not reconstruct it from the response or create a replacement UUID for an unresolved workflow.

## Local Readiness Inventory

| Prerequisite | Status | Evidence / missing action |
|---|---|---|
| Historical EV-05 count for a fresh workflow | **BLOCKED** | Exact old digests/context do not match a fresh Run; do not reuse 7,471 or 7,477. |
| Authoritative EV-05 Case and pinned synthetic source | **READY** | `cases.v2.json` identifies `v1_1` / Baseline / 4 records / comparison. Trusted issuance and Brief validation functions exist. |
| Fresh trusted Run and `ValidatedBrief` | **NOT READY** | None currently prepared. Must create through live `SyntheticHarness` and `prepare_brief` as above. |
| Exact P5 `ProviderRequest` and profile | **NOT READY** | None currently prepared. Must build from that same Brief with the approved model/profile/parameters. |
| P5 Orchestrator | **READY WITH LIMITATION** | `P5TokenCountOrchestrator` supports prepare, handoff, persisted state and collect; no command-line/operator entrypoint creates context and holds it live through collection. |
| Runner Request UUID / request package | **NOT READY** | No UUID is created until `prepare()`. Do not invent one. |
| Configured Container exchange | **READY** | `P5_WINDOWS_RUNNER_EXCHANGE_PATH` is unset in this process. Default is `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange`. `requests/` and `responses/` exist and are empty. |
| P5 workflow SQLite | **READY / EMPTY** | Default `<exchange>/.p5_token_count_workflow.sqlite3` does not exist, so there is no local tracked pending workflow. It is created on orchestrator state access/preparation. |
| Orphan request files | **READY / NONE FOUND** | Default `requests/` directory is empty. No package is present to reconcile. |
| Windows exchange path | **READY (prior Owner-reported)** | `C:\SupplyChainCopilot\api_exchange`, as used in prior handoff/deployment reports. Not accessed in this session. |
| Windows Runner package / CLI | **READY (prior Owner-reported)** | Native Python 3.15.2, module import and CLI help were reported passed. Reused; not rerun. |
| Credential Manager presence | **READY (prior Owner-reported only)** | Prior Owner result: `PRESENT`. No credential was accessed, retrieved, validated, or used in this session. |
| Docker Desktop / `docker cp` | **READY (prior Owner-reported only)** | Prior Windows bidirectional file-transfer check was reported passed. This Linux shell has no Docker CLI, so no host command was run here. |
| Runner duplicate state | **NOT VERIFIED** | Runner state is host-local at `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3` per `tools/windows_api_runner/api_runner.py::_host_state_path`; it was not inspected. Fresh Run/payload identity should be distinct, but existing host state must still reject duplicates fail-closed. No new UUID exists to check. |
| Windows raw acceptance transcript | **NOT VERIFIED** | Consolidated report qualifies native results as Owner-reported; raw console transcript is not stored. This preflight relies on those prior results without claiming independent reproduction. |
| One real Input Token Count dispatch | **REQUIRES OWNER AUTHORIZATION** | This task authorizes preflight only. Separate explicit authorization is required before a future Runner dispatch. The Runner's manual `EXECUTE` confirmation remains mandatory. |
| Responses Generation / paid campaign | **OUT OF SCOPE** | Not needed or authorized for this task; no P1 Generation, Ledger reservation, Owner Approval, or campaign action. |

The consolidated report records 54/54 offline integration tests passing. This is evidence for Docker-side fake transport and validation only, not proof of a new count or a new native Windows run.

## Paths and State

- Container: `codex-sandbox-lab-005`
- Container exchange: `/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange`
- Windows Runner root: `C:\SupplyChainCopilot\runner`
- Windows exchange: `C:\SupplyChainCopilot\api_exchange`
- P5 workflow state: `<Container exchange>/.p5_token_count_workflow.sqlite3`
- Windows Runner state: `%LOCALAPPDATA%\SupplyChainCopilot\runner_state.sqlite3`

No `P5_WINDOWS_RUNNER_EXCHANGE_PATH` override was set in the inspected process. The Windows-side paths and transfer readiness above are reused from prior Owner-reported acceptance; this session did not access Windows files or Docker Desktop.

## Ordered E2E Procedure After Owner Review

Keep one Python process open from trusted context creation until collection, so it retains the live harness, Brief and ProviderRequest. Use only the case definition and existing trusted builders described above. Do not reuse historical counts.

1. Create a fresh `SyntheticHarness`, issue the EV-05 Baseline context, construct the exact same-Run comparison required by the case, and call `prepare_brief(..., max_records=4)`. Stop unless status is `VALIDATED` and the returned object is a `ValidatedBrief`.
2. Build the exact `ProviderRequest` with `model_snapshot="gpt-6-luna"`, `max_output_tokens=25000`, `timeout_seconds=180`, and `execution_profile="P5_PAID_ACCEPTANCE"`.
3. Construct `P5TokenCountOrchestrator()` using the configured/default exchange; call `prepare("EV-05", review, request)` exactly once. Record the returned Run ID, Brief/ProviderRequest digests, full payload digest, projection digest and generated UUID. Do not repeat if a workflow/package already exists.
4. Call `create_windows_handoff(prepared.request_id)` and review its metadata. Use the exact commands it returns; the following are the default-path command forms, with the UUID supplied only by P5 preparation:

   ```powershell
   $ContainerName = 'codex-sandbox-lab-005'
   $ContainerExchange = '/workspace/SupplyChain_Control_Tower_DataCo/tmp/windows_runner_exchange'
   $RequestId = '<UUID returned by P5 prepare>'
   $HostExchange = 'C:\SupplyChainCopilot\api_exchange'
   docker cp "${ContainerName}:$ContainerExchange/requests/$RequestId.json" "$HostExchange\requests\$RequestId.json"
   py -3 -m tools.windows_api_runner.api_runner "$HostExchange\requests\$RequestId.json" --exchange $HostExchange
   docker cp "$HostExchange\responses\$RequestId.json" "${ContainerName}:$ContainerExchange/responses/"
   ```

   The existing Python APIs can be kept alive in an interactive Python session; this is the concrete EV-05 construction sequence. It is provided for a separately authorized execution and was **not run** during this preflight:

   ```python
   from src.synthetic_context import SyntheticHarness
   from src.ai_brief.adapter import load_context
   from src.ai_brief.workflow import prepare_brief
   from src.ai_copilot.provider import build_request
   from src.ai_copilot.p5_token_count_orchestrator import P5TokenCountOrchestrator
   from src.scenario_comparison import ComparisonInput, ComparisonScope, compare_published_results

   harness = SyntheticHarness()
   context = harness.issue("Baseline")
   bundle = load_context(harness, context)
   manifest, tables = bundle.manifest(), bundle.tables()
   scope = ComparisonScope(
       tuple(manifest["Scope"]["Product_IDs"]),
       tuple(tables["initial_state"].Plant_ID.unique()),
       *manifest["Scope"]["Planning_Horizon"],
       (3,),
   )
   comparison = compare_published_results(
       ComparisonInput(manifest, tables, "Baseline"),
       ComparisonInput(manifest, tables, "Demand_Surge"),
       scope,
   )
   outcome = prepare_brief(harness, context, comparison=comparison, max_records=4)
   assert outcome.status == "VALIDATED" and outcome.review is not None
   review = outcome.review
   request = build_request(
       review, model_snapshot="gpt-6-luna", max_output_tokens=25000,
       timeout_seconds=180, execution_profile="P5_PAID_ACCEPTANCE",
   )
   workflow = P5TokenCountOrchestrator()
   prepared = workflow.prepare("EV-05", review, request)
   handoff = workflow.create_windows_handoff(prepared.request_id)
   print(handoff.to_markdown())
   # Keep this Python process and the harness/review/request objects alive.
   # After the operator returns with the response copied to the Container:
   workflow.mark_response_pending(prepared.request_id)
   record, evidence = workflow.collect_response(
       prepared.request_id, "EV-05", review, request
   )
   assert record.state.value == "COLLECTED"
   print(evidence.input_tokens, evidence.request_id, evidence.full_payload_sha256,
         evidence.count_projection_sha256)
   harness.close()
   ```

   The Runner displays request metadata and requires the operator to type `EXECUTE`. This is a separate human dispatch confirmation and must not be bypassed. The command above is documentation only and was not run.
5. In the original Python process, mark the same UUID response pending and call `collect_response(request_id, "EV-05", review, request)`. Do not create a replacement request if response is missing, malformed, mismatched or uncertain.
6. Verify the returned `ExactTokenCount`: same Case, Run, manifest, Brief, ProviderRequest, model/profile, UUID, full payload digest and count projection digest; HTTP success; integer count within 25,000. Confirm workflow state `COLLECTED` and preserve the returned evidence/response metadata.

There is no standalone P5 prepare/collect CLI in the repository. The Python sequence above uses existing trusted APIs and mirrors the checked-in synthetic case construction pattern; the caller must preserve the live trusted objects and process while the operator performs the Windows steps. A future operator-facing wrapper would be an implementation change and is not part of this preflight.

## Expected Outputs and Stop Conditions

Before handoff, P5 should report one fresh EV-05 Run, the exact approved model/profile, a single generated UUID and both digests. The Windows Runner must accept that package without duplicate-state conflict and display the matching identity before its manual confirmation. After a successful count, its response must match the same UUID/Case/Run/model/digests, and P5 collection must return exact count evidence with state `COLLECTED`.

Stop and preserve the original UUID on any existing/untracked request, duplicate identity, unexpected profile/model, token count above 25,000, Runner failure, timeout/UNKNOWN, response persistence error, response identity/digest mismatch, or loss of the original live Brief/ProviderRequest. No retry or replacement UUID is permitted for unresolved work. A new exact count is required for a new Run's bytes.

## Authorization Boundary and Recommendation

This report authorizes **zero** API calls. A future one-request execution requires separate explicit Owner authorization for exactly one Input Token Count request, then the existing human `EXECUTE` confirmation on Windows after reviewing the generated handoff. Credential Manager may be used only by the Runner during that separately authorized operation; it was not accessed in this preflight. This is not authorization for Responses Generation, another Case, retries, Owner Approval consumption, Ledger reservation, or campaign activation.

**Recommendation: NOT READY.** First review this report, then separately authorize the one Input Token Count execution and have the operator create fresh trusted EV-05 objects in one live Python workflow process. Before dispatch, confirm the generated identity/digests and ensure the host Runner has no duplicate or unresolved identity. No Run, package, UUID, or request has been prepared by this task.
