# Phase 1 Usage Consumption Forensic Report

Investigation date: 2026-11-19 UTC. Incident: Supply Chain Copilot Phase 1 assessment and execution on 2026-11-19. All times below are UTC.

## 1. Executive summary

The rapid depletion is supported by local telemetry. The **300-minute Codex usage meter reached 100% at 04:01:23**, approximately **13 minutes 56 seconds after the first execution subagent started**, or **18 minutes 53 seconds after the execution task began**. Execution did not start with an unused allowance: the first execution usage snapshot already showed **31% used**. The preceding assessment and report-saving activity had reached 30%.

The strongest explanation is **a large existing conversation inherited by three concurrently active execution subagents, followed by frequent model requests carrying that context again**. The main agent recorded 12,515,876 tokens during execution; its three execution subagents recorded another 30,457,834. Together they recorded **42,973,710 tokens over 126 usage records**. Most input was cached. These are cumulative model-processing counts, including repeatedly supplied context, **not unique repository content, uncached tokens, quota units, or an invoice**.

Subagents were a significant measured amplifier, but were not the sole cause. The main agent alone repeatedly processed roughly 297,000–351,000 input tokens per request. Earlier assessment activity consumed allowance, and a separate concurrent deployment audit contributed 554,745 recorded tokens. Test harness failures, repeated file inspection, coordination, and polling added work. There is no evidence that a runaway number of subagents or a model-generation retry storm caused this incident.

The restriction was **not a session context-window exhaustion**. Logs show a shared plan/workspace usage restriction: `limit_id=codex`, `window_minutes=300`, `used_percent=100`, followed by `limit_id=premium`, `rate_limit_reached_type=workspace_member_credits_depleted`, and a workspace-out-of-credits error. Thus, the five-hour allowance was exhausted and credit availability also prevented continuation. Local evidence does not establish whether the underlying credit shortage was workspace-wide or specific to the member; the machine-readable reason and human-readable message differ in specificity.

Preserve every Phase 1 deliverable. Reduce overhead by starting from a compact checkpoint, using narrowly scoped worker context, limiting initial concurrency, ending completed workers instead of keeping them polling, and allocating acceptance work across usage windows when needed. No implementation or settings changes were made in this investigation.

## 2. Evidence sources and method

### Local evidence register

| ID | Source | Use |
|---|---|---|
| E1 | `/root/.codex/sessions/2026/11/18/rollout-2026-11-18T12-21-12-01a1ee9a-9afd-7701-8ea7-d62e4d25a8b5.jsonl` | Main conversation, task boundaries, tool calls, usage records, rate-limit snapshots, errors |
| E2 | `/root/.codex/sessions/2026/11/19/rollout-2026-11-19T03-20-*.jsonl` and `rollout-2026-11-19T03-23-24-*.jsonl` | Four assessment subagents |
| E3 | `/root/.codex/sessions/2026/11/19/rollout-2026-11-19T03-47-27-01a1f1ea-9edf-74e3-8a83-48c2b4d9fb93.jsonl` | Execution coverage worker |
| E4 | `/root/.codex/sessions/2026/11/19/rollout-2026-11-19T03-47-41-01a1f1ea-d49e-7620-bb4e-65498de1157c.jsonl` | Execution risk worker |
| E5 | `/root/.codex/sessions/2026/11/19/rollout-2026-11-19T03-47-53-01a1f1eb-04e3-7d80-892c-cde8faada0c0.jsonl` | Execution reliability worker |
| E6 | `/root/.codex/sessions/2026/11/19/rollout-2026-11-19T03-46-52-01a1f1ea-14f0-79e0-ac7f-2f4eebd6c249.jsonl` | Concurrent deployment audit |
| E7 | `/root/.codex/state_5.sqlite`, `/root/.codex/thread_history_1.sqlite` | Thread lineage, recorded totals, turn timestamps and failure status; opened with SQLite `mode=ro` |
| E8 | `/root/.codex/logs_2.sqlite` | Bounded incident-period warning/error and retry-pattern investigation; opened with SQLite `mode=ro` |
| E9 | `docs/phase_1/PHASE_1_EXECUTION_SPECIFICATION.md`, `PHASE_1_EXECUTION_LOG.md` | Intended ownership, concurrency, tests and deliverables |
| E10 | `tmp/phase_1_reliability/20261119T034337Z_f91753/logs/` and `reports/` | Existing test summaries, browser/performance commands and results |

Session index and session-file inventory were inspected to locate relevant records. No credentials or authentication-file contents were read. Reports use thread IDs rather than account/user identifiers.

### Counting rules

1. Sum each `token_usage_record.payload.usage` once, filtering by the record's owning `thread_id`, UTC interval, and `root_turn_id` where appropriate. All **195 response IDs** counted across assessment, report saving, execution, and the overlapping audit were distinct.
2. Do not sum successive cumulative counters, add `event_msg.token_count` to response usage, or add database totals again. E1 contains earlier work extending back to November 18; its lifetime total is not the Phase 1 incident total.
3. Separate inherited history from a worker's own actions. Forked worker rollouts contain copied parent `session_meta`, `compacted`, response items and task events. For activity counting, use the worker's actual task-start boundary immediately preceding its first owned usage record. Copied parent actions are not additional executions.
4. Cached input is a subset of input. `total_tokens = input_tokens + output_tokens` in the counted records. Reasoning output is a subset of output and is not added a second time.
5. Tool-output sizes, when discussed, are serialized character lengths, not model token counts. Images/base64 cannot be equated to text tokens.

The usage table is reproducible by parsing E1–E6 under these rules. Rate snapshots are shared meter observations, not a per-agent billing ledger.

## 3. Incident timeline

| Time | Verified event | Interpretation |
|---|---|---|
| Nov 18, 12:21:12 | Main thread created (E1) | Phase 1 reused a substantial earlier conversation. |
| Nov 18, 14:41:28 | Main `compacted` event, ordinal 1245 | A prior compaction existed; it did not keep the later incident context small. |
| Nov 19, 03:20:21 | User starts read-only Phase 1 assessment | Separate from implementation authorization. |
| 03:20:34 | Main meter: 0% of 300-minute window, 95% of weekly window | Weekly allowance was already nearly depleted before assessment. |
| 03:20:41–03:20:55 | Three assessment workers start | Coverage, reliability, regression inspection. |
| 03:23:24 | Fourth assessment worker starts | First two workers had completed at 03:23:10 and 03:23:22; four created workers does not mean four simultaneously active. |
| 03:26:40 | Main snapshot: 27% five-hour, 100% weekly | A distinct earlier weekly restriction becomes relevant. |
| 03:29:37 | Assessment turn completes | Assessment activity records 13,968,974 tokens across main and workers. |
| 03:31:26–03:34:18 | User asks to save existing assessment; turn fails | At 03:34:17 meter is 30% five-hour / 100% weekly; then workspace-credit depletion is reported. |
| 03:38:14 | Earlier weekly reset timestamp | Later snapshots show weekly usage reset. Actual credit replenishment or account action is not visible. |
| 03:42:31 | User authorizes specification and execution | Main starts approved Phase 1 work. |
| 03:43:07 | First execution usage snapshot: 31% five-hour / 0% weekly | The five-hour meter did not reset between assessment and execution. |
| 03:43:37 | Evidence-root timestamp embedded in repository path | Existing preflight/snapshot work, not a new investigation output. |
| 03:45:35 | Specification-generation tool script fails with `SyntaxError` | Bounded local retry; specification is subsequently written. |
| 03:46:52–03:52:35 | Separate deployment-status audit runs | Verified overlapping user session, with 13 usage records. |
| 03:47:27 / 03:47:41 / 03:47:53 | Execution coverage / risks / reliability workers start | Three workers plus main; no nested worker creation in their own incident activity. |
| 03:52:42 | Coverage worker finishes initial task | Reactivated at 03:57:12 for additional work; finishes 03:58:50. |
| 03:56:15 | Risks worker finishes initial task | Reactivated at 03:58:14; fails at 04:01:23. |
| 03:57:31 | User requests remaining-task status in active main turn | Steering/status message; no new independent implementation turn recorded. |
| 03:59:24 | Main meter: 91% five-hour / 9% weekly | Rapid consumption continues. |
| 04:01:23.244 | Main snapshot: 100% five-hour / 11% weekly | Five-hour exhaustion is explicit; weekly exhaustion is not the final trigger. |
| 04:01:23.671–04:01:23.684 | Main reports member-credit depletion and fails | Main turn duration: 1,132,676 ms. |
| 04:01:42 | Reliability worker records final usage and fails | Work/telemetry continues briefly after main failure; not proof of a hidden long-running session. |

From first execution worker launch to main exhaustion: approximately **13:56**. From execution authorization to main exhaustion: approximately **18:53**. From first assessment usage to exhaustion: approximately **40:49**. The user's approximately 15-minute observation fits the execution-worker interval, not a fresh 0-to-100 allowance consumed solely by execution.

The incident five-hour reset was reported near **08:20:35 UTC** (`resets_at=1795076435`); early snapshots differ by several seconds. This is a usage-window reset time, not a promised five hours of agent runtime.

## 4. Usage statistics and evidence

### Phase 1 execution and concurrent activity

Per-response usage between execution start and the last incident worker record:

| Agent / activity | Records | Input | Cached input | Output | Total |
|---|---:|---:|---:|---:|---:|
| Main, execution | 38 | 12,482,770 | 12,416,640 | 33,106 | 12,515,876 |
| `p1_coverage` / Confucius | 18 | 6,266,524 | 6,220,800 | 15,555 | 6,282,079 |
| `p1_risks` / Russell | 27 | 9,196,938 | 9,162,880 | 14,437 | 9,211,375 |
| `p1_reliability` / Ampere | 43 | 14,945,274 | 14,899,968 | 19,106 | 14,964,380 |
| **Phase 1 execution subtotal** | **126** | **42,891,506** | **42,700,288** | **82,204** | **42,973,710** |
| Separate deployment audit | 13 | 544,808 | 498,688 | 9,937 | 554,745 |
| **Observed overlapping-period total** | **139** | **43,436,314** | **43,198,976** | **92,141** | **43,528,455** |

Execution subtotal uncached input is **191,218** tokens. Including the deployment audit, it is **237,338**. Recorded reasoning output is **31,061** for execution, or **31,614** including the audit, already included in output above.

The three execution workers add **30,457,834** total tokens to the main's 12,515,876. Their addition makes observed execution processing approximately **3.43 times the main-only recorded total**. This is an arithmetic comparison, **not a prediction that removing workers would cut quota use by that factor**: the main would still need to perform their deliverables, and cached and uncached tokens may have different accounting weights.

### Earlier activity in the same five-hour window

| Activity | Records | Total tokens |
|---|---:|---:|
| Main assessment | 27 | 6,679,186 |
| `ws1_coverage` / Erdos | 8 | 2,078,021 |
| `ws2_reliability` / Maxwell | 6 | 1,507,432 |
| `ws3_regression` / Newton | 9 | 2,346,803 |
| `ws4_acceptance` / Mill | 5 | 1,357,532 |
| **Assessment subtotal** | **55** | **13,968,974** |
| Main assessment-saving turn | 1 | 292,379 |

Assessment input: 13,927,967; cached input: 13,509,376; output: 41,007; uncached input: 418,591. Saving the report records 284,059 input, 283,904 cached input and 8,320 output. Even the narrow saving task carried a large conversation.

### Exact restriction evidence

E1 provides useful audit anchors:

- Ordinal **2442**, 04:01:23.238: final main per-response usage, 350,867 total tokens.
- 04:01:23.244: `codex` primary meter 100%, `window_minutes=300`; secondary meter 11%, `window_minutes=10080`.
- Ordinal **2445**, 04:01:23.671: `limit_id=premium`, `rate_limit_reached_type=workspace_member_credits_depleted`, no available credits reported.
- 04:01:23.684: `task_complete` error: “Your workspace is out of credits. Ask your workspace owner to refill in order to continue.” Error code: `usage_limit_exceeded`.
- E7 independently records the main, risk-follow-up and reliability turns as failed with the same workspace-credit message.

Snapshots identify `plan_type=team`. They do not prove the user's precise commercial plan, entitlement multiplier, billing balance, or workspace credit policy. The strongest supported classification is **shared Codex five-hour allowance exhaustion with a credit fallback/member-credit restriction**, rather than a per-session context error or generic requests-per-minute throttling.

## 5. Main agent and subagent activity analysis

### Inherited context and repeated processing

E3–E5 explicitly identify `forked_from_id` pointing to E1 and contain copied conversation history. Their first owned requests contained **321,703**, **322,079**, and **322,606** input tokens respectively: **966,388 input tokens across the three first requests alone**. First-request cached input was 303,232 for each worker. The large initial requests therefore cannot be explained solely by new files the workers subsequently read.

Worker request ranges were 321,703–362,330 input tokens for coverage, 322,079–348,449 for risks, and 322,606–362,137 for reliability. Main execution requests ranged from 297,103 to 350,769 input tokens. The logged model context window was 475,000. All observed incident settings were `gpt-6.1-sol`, reasoning effort `medium`; there is no evidence of an unexpected model or extreme reasoning override.

There were **no new owned compaction events during assessment/execution on November 19**. Workers contain a copied `compacted` history record, not evidence that each independently performed another compaction. The confirmed issue is large inherited/reused context, not a demonstrated compaction loop or cache failure. Cache hits were extensive; their precise conversion into subscription usage is unavailable.

### Coordination and polling

The three execution workers generated 33 own `wait_agent`/`send_message` calls in total: coverage sent 5 messages; risks sent 6 messages and made 9 waits; reliability sent 7 messages and made 6 waits. Completed coverage and risks workers were later reactivated, which is visible in task boundaries and follow-up calls.

Using the immediately preceding model-emitted action to label each owned usage record:

| Worker | Model records emitting `wait_agent` | Total tokens in those records |
|---|---:|---:|
| Risks | 9 | 3,094,193 |
| Reliability | 6 | 2,083,188 |
| **Combined** | **15** | **5,177,381** |

These tokens belong to **model responses issuing waits**, including the large input context. They are not tokens charged by the passage of time inside the wait tool. The same distinction applies to terminal polling. Reducing repeated decisions to wait can remove context-processing turns without removing acceptance work.

Reliability made 30 own top-level `exec` calls; coverage 11; risks 11. These wrappers can contain multiple terminal/tool operations, so they are not shell-command counts. Reliability repeatedly polled terminal session 97924 from 03:57:31 through 04:00:04, often interleaving result inspections. Some observation was necessary; the short feedback loop is a concrete overhead opportunity.

Concurrency stayed within the execution specification's three workers plus main. Assessment created four workers over time, with no evidence of four simultaneously active. There is no own nested spawning by the execution workers. Delegation was explicitly requested for the earlier Phase 1 tasks; the problem was resource efficiency, not unauthorized delegation.

### Repeated repository reading and duplicated investigations

All three execution workers began by printing the complete execution specification. Coverage and risks also overlapped on `src/scenario_comparison.py` lines 1–80. Main and risks inspected overlapping dashboard/selection areas; earlier assessment workers had already investigated coverage, regression and reliability.

Some shared reading was justified by correctness and worker ownership. However, inherited context plus repeated full specification reads and overlapping inspections added avoidable duplication. Exact token attribution to individual files is unavailable because response input includes the whole conversation.

An important distinction: one main preflight Python command called `Path(...).read_text()` on four documents without printing their contents. Reading bytes inside a terminal process does **not** itself establish that those documents entered model context. The forensic conclusions rely on returned content and usage records, not filesystem-read counts alone.

### Tests, output and local retries

Existing E10 logs show:

| Existing log | Recorded result | Assessment |
|---|---|---|
| `risk_initial_harness.log` | Import error: no `src`; 0 tests | Avoidable harness-path failure |
| `risk_red.log` | 21 tests; 10 failures, 5 errors | Intended red phase mixed with harness/test problems; not all failures are product defects |
| `risk_green_before_default_cleanup.log` / `risk_green.log` | 21 tests pass in each, 0.572 / 0.553 seconds | Repeated green checks; small runtime, additional model turns |
| `risk_run_id_red.log` | 1 test, 2 errors | Additional targeted red investigation |
| `ws1_initial_fixture_failure.log` | 13 tests, 8 errors, 12.188 seconds | Fixture/harness rework |
| `ws1_coverage.log` | 13 tests pass, 16.060 seconds | Successful rerun after changes |

The specification-generation script also failed once with a JavaScript syntax error at 03:45:35 before a replacement command succeeded. These are bounded, observed retries; do not classify every red-to-green test cycle as waste.

Main execution returned approximately 71,672 serialized tool-output characters across 31 outputs, with three outputs containing truncation notices. The largest worker output serialization was 157,650 characters, but it contained a screenshot data URL; it is **not** a 157,650-character terminal dump. Individual saved test logs were modest (largest listed test log: `risk_red.log`, 12,216 bytes). Evidence does not support enormous test output as the primary cause.

E10's `ws2_commands.json` records one performance command with three deliberate samples, one browser command covering two viewports, and one chart-decoding command. Those repetitions serve specified validation objectives; a three-sample timing loop inside Python is not three separate model requests. Test execution runtime and model-token usage must not be conflated. Existing result files were inspected, not rerun; this report does not certify Phase 1 acceptance.

### Background sessions, warnings and unexpected retries

The deployment audit overlapped execution and recorded 554,745 tokens. It explains some additional shared usage but is far smaller than Phase 1 execution processing. A scan of all available rollout files found no additional `token_usage_record` activity outside the identified threads between November 18 22:20 and November 19 04:05. Remote devices/cloud sessions without local logs remain outside visibility.

E8 contains 11 model-list refresh timeout errors and 32 thread-history projection warnings in 03:20–04:05. These concern model discovery and historical turn projection; they do not demonstrate duplicated inference. Searches for `stream disconnected`, `retrying`, and `reconnect` returned zero matching log entries in that interval. No generation retry storm is established. The shared local history is not an account-wide server audit.

## 6. Root causes and confidence levels

| Classification | Finding | Confidence and significance |
|---|---|---|
| **Confirmed** | Five-hour meter exhausted, then credit restriction blocked work | Explicit 300-minute 100% snapshot and workspace/member-credit error; high confidence. |
| **Confirmed** | Execution inherited a partially consumed window | First execution snapshot 31%; prior save snapshot 30%; high confidence. |
| **Confirmed** | Large inherited context multiplied across workers and repeated requests | Fork lineage, approximately 322k-token initial requests, 30,457,834 worker tokens; high confidence in processing amplification. Exact quota-charge contribution is unavailable. |
| **Contributing factor** | Main's own large context and 38 execution requests | 12,515,876 recorded tokens; high confidence. Worker concurrency alone does not explain this. |
| **Contributing factor** | Frequent wait, coordination and terminal-poll decisions | 15 worker wait-emitting records alone carried 5,177,381 tokens; high confidence in overhead, no per-action quota attribution. |
| **Contributing factor** | Earlier assessment plus concurrent deployment audit | Measured totals and shared meter progression; high confidence. |
| **Contributing factor** | Overlapping reading, harness fixes and bounded local retries | Concrete calls and saved failure logs; moderate confidence about avoidable portion. Necessary red/green validation must remain. |
| **Possible factor** | Model/cache accounting weights, tool/schema context, service-side quota behavior | General mechanisms are documented, but incident-specific weights and server accounting are unavailable. No billing-regression conclusion. |
| **Insufficient evidence** | Runaway nested agents, hidden remote activity, generation retry storm, automatic-review agents | Not observed in the available incident records. Local absence does not rule out every remote activity. |
| **Insufficient evidence** | Repeated compaction or context-window overflow caused the stop | No new incident compactions or context-overflow error; evidence instead identifies usage/credit exhaustion. |

Most likely causal chain: **previously consumed allowance → long conversation reused for execution → three full-history worker forks → frequent model/tool/coordination cycles with large context → shared five-hour meter exhausted → unavailable workspace/member credits prevent continuation**.

## 7. Evidence limitations

- No account usage-dashboard export, billing ledger, initial entitlement size, server-side per-agent charges, historical credit transactions, or entitlement multiplier was available. Do not convert tokens into money, compute credits, or percentages of allowance per worker.
- Rate-limit snapshots are asynchronous, rounded and shared across active threads. A meter change after a particular response cannot be attributed entirely to that response or agent. Do not add percentages reported by different threads.
- The weekly meter reset between the earlier failure and execution. The local record cannot establish an owner refill, policy change, or other account action during that interval.
- Reported input counts include repeatedly processed cached context. The 42.97 million execution tokens do not mean 42.97 million new tokens or a 42.97-million-token context window. Token counters do not expose the exact quota calculation.
- Some inter-agent task messages are encrypted in rollouts. Their timing, worker ownership, tool activity and usage are visible, but not every instruction's plaintext. Copied historical events must not be mistaken for worker actions.
- SQLite and rollout files are live local records, not immutable server exports. No forensic evidence copies were created because writes were restricted to this report. Relevant historical events and source paths are recorded for reproducibility.
- Current documentation describes current general behavior; it does not override incident telemetry or prove this workspace's exact plan policy.
- The user's approximately 15-minute observation is consistent with worker-start timing. There is no evidence that execution started with a fresh five-hour allowance.

## 8. Prioritized prevention recommendations

These are recommendations only. No settings, source, tests, fixtures or historical Runs were changed. **Retain all four workstreams, G00–G13, ten NC cases, reliability checks, regression, integrity checks and formal Phase 1 reports.**

### Priority 0 — Before the next implementation continuation

1. **Record both limits and credit state before starting.** Capture the usage dashboard or CLI `/status`, including five-hour/weekly remaining allowance, reset times, workspace/member credit availability and model. Check other active tasks. Do not assume a new prompt or task creates a new allowance. After a credit error, establish the available allowance before launching workers again.
2. **Resume from a compact, verified checkpoint.** Use the approved execution specification plus a short factual handoff: baseline/dirty files, evidence root, completed gates, unresolved failures, exact remaining deliverables and runnable safe commands. Start a fresh main task when the old context remains very large; preserve historical evidence and business rules. A new task reduces history overhead, not account usage already consumed.
3. **Start with main plus one bounded worker.** Increase to two workers only for independent, ready work when remaining allowance and measured pace support it. Use three only deliberately. Serialize dependency-bound browser/integration work while retaining every deliverable. Concurrency controls burn rate; reducing it alone does not guarantee lower total usage.
4. **Avoid full-history inheritance for bounded workers where supported.** Provide only the task contract, applicable AGENTS instructions, frozen rules, exact file ranges, fixture/evidence paths, ownership and required outputs. In this environment a future authorized delegation can use `fork_turns="none"` with that self-contained handoff. Confirm context size using available telemetry; do not assume a short task message cancels inherited history.

### Priority 1 — Eliminate repeated model turns and duplicated investigations

5. **Have workers finish and return once their artifact is ready.** Return result paths, failures and a concise handoff; close the turn while awaiting main integration. Reactivate the same worker only for a specific unresolved issue. Avoid repeated `wait_agent` decisions in an otherwise completed worker.
6. **Centralize preflight and shared facts.** Main establishes baseline, fixture registry, dependency rules and source-freeze state once. Assign disjoint file ownership and acceptance responsibilities. Workers inspect their relevant implementation and assertions without all rediscovering the same repository history. Share concise verified facts, not raw transcripts.
7. **Run long tools to a useful checkpoint.** Prefer a tool-side batch that saves full evidence and returns a bounded summary. Poll long-running terminal/browser work less often, within the need to communicate progress; avoid alternating empty polls and full JSON reads every few seconds. Keep one owner for runtime state and browser readiness.
8. **Bound reading and output.** Use `rg` to locate definitions, then targeted ranges; print result summaries and selected failing traces. Keep complete logs in the authorized evidence directory. Avoid broad dumps of reports, manifests, browser frames or tool catalogs. Treat screenshots as deliberate evidence reads. Do not equate silent disk hashing/reading with model context consumption.

### Priority 2 — Preserve validation while reducing rework

9. **Validate harness assumptions before running suites.** Check import paths, fixture availability, existing virtual environment and approved non-publishing adapters once. Retain meaningful red/green runs, deterministic checks, two viewports and representative performance samples. Repeat a passing suite when changes, failures or dependencies justify it; reuse unchanged evidence otherwise. Do not replace required end-to-end coverage with helper-only success.
10. **Use an explicit verification ledger.** For each gate record source version/hash, fixture, command, result, evidence path and remaining gap. Main integrates worker results through that ledger rather than asking each worker to repeat cross-cutting investigations. A concise progress checkpoint can answer user status questions without reconstructing the whole project.
11. **Separate unrelated concurrent audits when allowance is tight.** Keep deployment or other independent account work in another usage window if possible. This changes scheduling, not Phase 1 scope. Audit other sessions before concluding that all shared-meter movement belongs to the current thread.

### Priority 3 — Plan completion across windows and escalate only demonstrated discrepancies

12. **Schedule all remaining gates across explicit checkpoints/windows.** A practical sequence is: harness/correctness and targeted fixes; source freeze plus browser/export/reliability; safe regression, integrity and final reports. Preserve dependencies and avoid rerunning earlier passing work without cause. Record remaining gates and live runtime ownership before a planned pause; only stop services owned by the implementation task when authorized. No pause/resume or service action was performed here.
13. **Choose model/reasoning per bounded task only when authorized.** Incident effort was already medium. Prefer context and orchestration fixes first. A lighter model may suit mechanical inventory or summaries; correctness-sensitive reasoning still needs suitable capability and independent validation. No model changes are necessary to apply the primary recommendations.
14. **Keep a small usage record at checkpoints.** Capture actual remaining limits, reset time, active worker count, model, response-level input/cached/output deltas and completed gates. Define a conservative reserve before a long acceptance run, without inventing a universal token-to-quota conversion. If future fresh-window depletion remains unexplained, provide the UTC timeline, error code, redacted response/thread references and dashboard evidence to support. Do not publish private rollouts or credentials.

## 9. Official documentation context

Current official documentation states that usage depends on model, task complexity, context, reasoning, tools and caching; local and cloud work share allowances, and weekly limits can apply. The usage dashboard and CLI `/status` expose current limits/reset information. These general rules explain why a five-hour window is not five hours of guaranteed runtime; they do not provide this incident's charging formula. [OpenAI pricing documentation](https://learn.chatgpt.com/docs/pricing).

Official subagent guidance recommends bounded tasks and concise result summaries to protect the main conversation from noisy intermediate work. It also states that higher reasoning effort can increase token usage. This incident's observed effort was medium, and its principal context overhead is measured locally. [OpenAI subagent documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents).

Sources fetched on 2026-11-19. Current plan descriptions should not be substituted for the recorded `team` workspace telemetry.

## 10. Investigation completion record

- **Files inspected:** AGENTS.md; Phase 1 execution specification/log; session index and relevant rollout records; read-only thread/state/log databases; existing Phase 1 test logs and selected result JSON files listed above; official documentation. Repository status was inspected to recognize existing changes.
- **Files changed:** None of the existing project, test, fixture, Run or settings files.
- **Files created:** `docs/phase_1/PHASE_1_USAGE_CONSUMPTION_FORENSIC_REPORT.md` only.
- **Checks performed:** JSONL parsing; response-ID uniqueness; per-thread/root-turn aggregation; cached/input/output arithmetic; worker lineage and activity-boundary checks; timeline/error cross-check against SQLite; bounded retry-pattern searches; existing test-result inspection; final report/table validation.
- **Results:** Quantified local usage and final restriction established. No implementation tests were executed or rerun during this investigation.
- **Outputs generated:** This report. No Planning runs, publication, settings changes, new subagents, commits or pushes.
- **Known issues:** Exact quota charges and workspace/member credit balances remain unavailable; Phase 1 implementation remains outside this investigation and was not resumed.
