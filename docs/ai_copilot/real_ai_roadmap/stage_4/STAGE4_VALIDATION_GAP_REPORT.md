# Stage 4.3 Validation Gap Review — 2026-11-30

## Baseline and findings

Reviewed the synchronized six Stage 4 files, `STAGE4_3_REPORT.md`, `STAGE4_FINAL_EXECUTION_REPORT.md`, `STAGE4_ARCHITECTURE_ASSESSMENT.md`, `src/scenario_generator.py`, `src/run_planning.py`, the issued Synthetic Brief path, and published fixture artifacts. The six source/test files are in the intended `src/ai_copilot/` and `tests/` locations, use existing `jsonschema`/Pandas dependencies, and do not duplicate a production tool executor. Production `tools=[]`/`tool_choice=none` remains separate.

### Gap 1 — Tool-result explanation

Previously, the local Gateway checked source values inside its handler but the outer execution boundary only checked result shape. The Mock Orchestrator constructed all facts itself; it did not test a proposed post-tool explanation. This was a confirmed offline validation gap, not evidence that a real model fabricated values.

Remediation: the handler now returns an issued Brief with its result. The outer Gateway independently revalidates that Brief and requires exact canonical equality of tool name, Run/Scenario/Context IDs, section, source references and record values before exposing a result. A scripted offline explanation can then select structured facts only when each exact field/value/source tuple exists in the verified result. Missing fields, invalid types, empty results, mismatched run IDs, conflicting KPI values, unsupported fact claims and numeric narrative summaries are rejected with safe codes. No raw source values or credentials enter error messages.

New `tests/test_stage4_local_e2e.py` cases cover valid Mock explanation, fabricated KPI and invalid explanation rejection, and five malformed or conflicting handler-result variants. These tests verify the local contract; **real-model post-tool explanation remains NOT VERIFIED** because no Real API request is authorized. Qualitative narrative truth still requires future validation and human review.

### Gap 2 — Dynamic what-if simulation

`src/scenario_generator.py::generate_sequential_scenarios` already accepts explicit demand/capacity multipliers, affected plants/weeks and backlog policy. `src/run_planning.py::run_sequential_planning` consumes configured scenarios. The Stage 4 `inspect_synthetic_scenario` tool, however, accepts only one of four previously published scenario IDs plus a section. It has **no arbitrary-parameter input contract**, nor a bounded tool path that runs a fresh complete Planning pipeline and returns an issued Brief. Therefore dynamic what-if through the AI tool is **NOT COVERED**. Exposing it would require a separately reviewed tool contract, run lifecycle, data source, resource/time limits, result provenance and authorization decision; no new capability was silently added.

Offline supplementary tests use the existing SyntheticHarness snapshot and call the existing parameterized generator directly. They verify: multiple valid combinations; missing, negative, out-of-range, inconsistent and out-of-horizon parameters; no mutation of source frames; and near-exact equality of generated results with the already published Planning artifacts (floating-point CSV round-trip tolerance `1e-12`). These prove the engine interface's existing behavior, **not** a Stage 4 AI-tool dynamic simulation path.

## Scope and safety

Changed only `src/ai_copilot/local_tool_gateway.py`, `src/ai_copilot/local_tool_orchestrator.py` and `tests/test_stage4_local_e2e.py` within the six-file Stage 4 Batch. No Planning Engine rule, P5 lock, Cloud setting, Credential, provider default or production Tool Calling path changed. No Real API request was made. Focused WP4.3 suite: 16 PASS; existing parameterized scenario suites: 33 PASS. Full relevant regression result is recorded in the updated Stage 4.3 and final reports.
