# P5 paid acceptance engineering baseline — Owner decisions 1–6

Confirmed 2026-11-22 UTC. This is a policy baseline for implementation and offline mock verification. It does **not** authorize a real API call, campaign activation, credential use, or spending.

| Decision | Binding policy |
|---|---|
| 1. Evaluation | Preserve the existing `cases.v2.json` eight-slot corpus (EV-01–EV-07, EV-08-LR). Six 1–5 dimensions use weights 25/20/20/15/10/10. Case and campaign quality require score at least 80/100, every dimension at least 3/5, zero Critical Failures and explicit high-risk/low-risk case requirements. No missing review may pass. |
| 2. Model/API | Candidate alias `gpt-6-luna`; record the returned model ID, with no frozen snapshot requirement. Keep P1 schema and validate its wire compatibility before paid use. Input and output caps 25,000 tokens each; output includes reasoning tokens. Reasoning `medium`, timeout 180 seconds, retries zero. |
| 3. Payload/retention/budget | Only the existing minimized **synthetic** Brief projection. `store=false`; default abuse-monitoring retention up to 30 days with documented exceptions, not zero retention. USD 0.02 per call and USD 0.16 across the eight slots. Recheck pricing before future paid authorization. Local limits cannot guarantee a provider-side charge cap after dispatch. |
| 4. Ledger/adapter | Extend the existing eight-call ledger, preserve offline and P3 behavior. Separate implementation mode, Owner gate and paid acceptance authorization. Record actual usage and charge; missing/unverifiable accounting becomes UNKNOWN; overrun holds the campaign. Adapter capability may be implemented, but real dispatch remains locked in this task. |
| 5. Verification | Full mock transport, relevant synthetic-only V1.1–P5 regression and all P5-D security cases. Any required FAIL/BLOCKED stops dependent work until fixed and rerun. Zero Critical Failures required. |
| 6. Execution | Strict EV-01 → EV-08-LR order. One slot at a time; reconcile accounting and obtain independent human quality review before the next. Any abnormal outcome or reached/exceeded budget stops. No automatic retry, fallback or model switch. |

The two reviewers and distinct adjudicator remain human roles. Their decisions are recorded, not inferred from model self-scoring. A technically valid P1 response may still fail business-quality review. `cases.v1.json` and pinned V1.1 fixture bytes/hashes remain historical and unchanged.

## Authority boundary

This task grants engineering and offline mock testing only. A future **separate** Owner authorization must approve the exact eight synthetic payloads and request digests, current pricing basis, account entitlement, local campaign provisioning and each paid submission. No environment flag or Demo login alone grants paid authority. P5 paid evaluation and P6 deployment remain unauthorized.
