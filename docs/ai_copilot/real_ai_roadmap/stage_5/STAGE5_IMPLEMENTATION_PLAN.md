# Stage 5 — Copilot Product Integration Plan (2026-11-30)

## Authorization and baseline

Owner authorized Stage 5 planning and conditional implementation on 2026-11-30. Stage 8 is the absolute roadmap boundary: Stage 5 product integration, Stage 6 Real AI end-to-end validation, Stage 7 Cloud security/release preparation, Stage 8 Cloud deployment/acceptance. This task implements Stage 5 only. No Real API, credential access, production dispatch, Cloud change, commit or push is authorized.

Repository `main`, local `HEAD`, `origin/main`, and fresh GitHub `main` all resolve to `f6e0bf70910540f318ad20ec89337d48e209c5b7`. At start: 22 modified tracked paths, 59 untracked entries, zero staged. Pre-existing work is preserved. Stage 4 report: `docs/ai_copilot/real_ai_roadmap/stage_4/STAGE4_PUBLICATION_FINAL_REPORT.md`; six Stage 4 source/test files are tracked. Stage 4 provides only a scripted offline function selector and source-backed local tools; real-model post-tool explanation and dynamic what-if AI execution remain unverified.

## Actual architecture and gap inventory

| Area | Current evidence | Stage 5 gap |
|---|---|---|
| Navigation and natural-language input | `dashboard/scenario_planning_app.py` routes to `dashboard/copilot_view.py`; Copilot already has authenticated password gate, question input, Fake response display | No Stage 4 local tool action appears in the App |
| Authentication | `cloud_access.py` verifies the configured password and signed session grant; `copilot_view._ai_access` gates the page and clears expired context | Reuse the gate for tool preview; no new auth architecture |
| Context | `SyntheticHarness.issue/verify`, `prepare_brief`, `ValidatedBrief.verify()` produce pinned synthetic evidence | Bind tool result to currently selected Run/Scenario and clear stale result on context/role change |
| Planner/Buyer | `local_tool_contracts.py` grants sections by role; Buyer cannot inspect a scenario or capacity section | Add role selection to the existing page and apply the existing backend role policy |
| Tool orchestration | `LocalToolOrchestrator`, `LocalPlanningToolGateway`, and `ScriptedOfflineFunctionProvider` validate Responses-shaped calls and source-backed outputs | Add a minimal deterministic offline question-to-approved-call adapter and connect it to the App; no real model/provider dispatch |
| Planning/UI | Existing Planning, KPI, WP1/WP2 and CSV workflows are separate | Display exact tool facts and source references as verified Planning results, with a clearly labelled offline explanation |

No approved architecture or business rule needs changing. Cloud real-provider code is historical and remains gated by its existing configuration; Stage 5 does not activate or extend it. Production `tools=[]` / `tool_choice=none`, Fake default, `AI_REAL_PROVIDER_ENABLED=False`, `REAL_PROVIDER_DISPATCH_LOCKED=True`, fixed `gpt-6-luna` are unchanged.

## Sequential work packages

1. **WP5.1 — Authenticated role/context UI.** Add Planner/Buyer selection in the existing Decision Copilot page, bind local preview to the currently verified synthetic Brief, and clear stale tool state on role/context/authorization changes. Acceptance: no tool route before AI Access; wrong/stale context fails closed; existing navigation and Fake path intact. Focused AppTest and context tests.
2. **WP5.2 — Offline local tool flow.** Reuse Stage 4 registry, Gateway and Orchestrator; add only a closed deterministic selector for supported question terms and a new explicit offline preview action. Its Responses-shaped dummy calls are never sent to a model. Acceptance: role policy, arguments, two-tool bound, issued Brief provenance, safe unavailable/error handling; no real network or production operation. Focused selector/gateway tests.
3. **WP5.3 — Result presentation and E2E stability.** Show verified source-backed facts, Run/Scenario/Context IDs, tool status and a clearly differentiated offline summary. Test Planner/Buyer questions, no-tool/invalid cases, stale session, unchanged Fake workflow and main Planning navigation. Run relevant application regression suites. Browser visual and Real API behavior remain NOT COVERED.

## Authorization check

All three WPs use the existing local offline architecture, synthetic data, Fake/Mock provider and existing AI Access gate. They require no new Owner decision or out-of-scope change. Proceed directly to implementation. Dynamic arbitrary-parameter what-if AI execution, real-model tool explanation, durable Cloud abuse controls, paid validation, Cloud release and deployment are `OUT OF SCOPE / FUTURE STAGE` (Stages 6–8 as appropriate). Stage 8 is the absolute endpoint.
