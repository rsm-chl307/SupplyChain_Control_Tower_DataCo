# Stage 4 Architecture Assessment — 2026-11-30

## Baseline and execution flow

The published WP3 chain is `6c2ccd4` → `bb091e4` → `f7370bb` on GitHub `main`. The original dirty checkout retains the same final source content for the relevant AI modules, but its local HEAD remains `81ed8e2`; Stage 4 work here is local and will not be committed or pushed. Existing root work remains protected.

The approved deterministic path is `SyntheticHarness` → published Planning artifacts → `prepare_brief` → `ValidatedBrief.verify()` → `decision_prep.build_context` → `decision_controls.prepare_envelope` → Fake Provider/locked real boundary → `validate_response`. `src/ai_brief/validation.py` verifies an issued Brief against source-backed evidence. `src/ai_copilot/provider_base.py` and the production `decision_controls.py` both forbid tools; `src/ai_copilot/provider.py` retains `REAL_PROVIDER_DISPATCH_LOCKED=True`; Cloud defaults to Fake when `AI_REAL_PROVIDER_ENABLED` is absent/False. Stage 3.4–3.5 used an isolated Responses `function_call` probe; it defined no executable tools. No existing local Tool Registry or Gateway was found.

## Reuse and scope

- Reuse `ValidatedBrief.verify()` and its source manifest for read-only values and provenance; it carries published Planning Engine results without recomputing KPIs.
- Reuse `SyntheticHarness` only for approved synthetic scenarios already produced by the deterministic Planning pipeline in its disposable workspace. Scenario selection is a controlled analysis of those published scenarios, not arbitrary parameter mutation or production execution.
- Reuse Responses API `function_call` shape (`type`, `name`, JSON `arguments`, `call_id`) and `tool_choice` concepts from Stage 3.4; do not alter production request gates or Cloud UI.
- Initial two tools: `read_planning_section` for bounded demand, inventory, capacity, service and risk sections; `inspect_synthetic_scenario` for a Planner-only approved scenario and section. Demand is the existing `Scenario_Qualified_Demand` field in `planning_summary`; no new metric is invented.
- Buyer permits only `planning_summary`, `inventory_analysis`, `service_analysis`, `risk_analysis`; Planner permits all five sections. Scenario inspection is Planner only. Neither role has write tools.

## Dependencies and boundaries

WP4.1: immutable local registry, closed input/output schemas, role permissions and sanitized error contract. WP4.2: local gateway that validates Responses-style calls and routes to verified Brief or approved SyntheticHarness scenario; bounded outputs, timeout, source-equality validation and traceability. An offline Mock selector/interpreter composes tool results without invoking Real API. WP4.3: end-to-end synthetic tests, malformed/unauthorized/error cases, source-value equality and production guard regression.

Security risks: model-produced arguments are untrusted; allowlist tool names, strict JSON parsing, closed schemas, role checks and provenance checks are mandatory. Timeouts must fail safely. A local Python object is not a production authorization service. No arbitrary filesystem/network/shell tool, real API call, P5 dispatch or Cloud activation is included. The Planning Engine remains authoritative. Rich dynamic scenario simulation, supplier/PO data and production Tool Calling remain outside this stage.

No approved architecture constraint blocks a **local-only offline** implementation. The existing production `tools=[]`/`tool_choice=none` constraint must remain unchanged.
