# P5 Owner decision reconciliation

Date: 2026-11-22 UTC. This report records decisions 1–6 against the already published P5-D proposals. Historical reports are retained without rewriting their earlier pending-decision statements.

| Earlier proposal or gap | Confirmed resolution | Affected artifact |
|---|---|---|
| Eight-case corpus proposed | Existing `cases.v2.json` eight slots retained; pinned fixtures and hashes unchanged. | `OWNER_DECISIONS_1_TO_6_BASELINE.md`; quality acceptance spec and worksheet |
| Six 1–5 weights proposed; campaign mean 85 | Weights 25/20/20/15/10/10 confirmed. Overall ≥80, every dimension ≥3, zero Critical Failures. Any severe case failure blocks campaign acceptance; high-risk and Low-risk case requirements remain independent. | Quality evaluator policy and specification |
| Model/snapshot/limits undecided | `gpt-6-luna` alias chosen, no fixed snapshot; returned model ID must be recorded. Input/output 25,000, medium reasoning, 180-second timeout, zero retries. | Provider configuration and request binding |
| $0.02/$0.16 planning figures | Now Owner-selected local ceilings in USD for future paid acceptance; they are **not** authority to spend during this engineering task. | Ledger policy and readiness report |
| Offline-only ledger and blocked adapter | Preserve offline/P3 behavior; implement separately gated paid-capable design while retaining a build/task lock. Mock transport only during this task. | Eight-call campaign, provider adapter, focused tests |
| Unspecified progression | Sequential case order, accounting and human review before next slot; abnormal/UNKNOWN/overrun stops with Owner reconciliation. | Ledger and workflow tests |

The old 0–4 rubric and P5-R worksheet sections remain historical. The confirmed six-dimension 1–5 policy is the active proposed paid-evaluation policy, subject to successful implementation and offline verification. Current official API documentation and account-specific entitlement must still be checked before any future paid call; no live compatibility, actual cost or model quality is inferred here.
