# Copilot overall accuracy evaluation: method (pre-registered)

Status: **frozen 2026-12-12; run and graded 2026-12-13. Results: [COPILOT_OVERALL_EVAL_REPORT.md](COPILOT_OVERALL_EVAL_REPORT.md)** (this line is the only post-run edit).

Freeze status: **frozen 2026-12-12** (freeze commit: the commit that adds this file). This document, the question bank and the answer key are frozen
(commit and SHA-256 recorded below) **before** the live run. Nothing in them changes after the run starts.

## 1. Purpose and why a new bank

The goal is one accuracy figure for the Copilot that can be quoted in a report, with an honest uncertainty range.

The earlier figure (85/90, "estimated bank total") cannot be quoted:

- **Development bank.** The realistic bank V1 was used for many fix rounds. Fixes were aimed at its failing
  questions, so its score overstates accuracy on new questions.
- **Mixed runs.** Each turn took its grade from the latest run that included it. The total was never measured in
  one run on one release.
- **Re-runs of failures only.** Turns that failed were run again and turns that passed were not. Because answers
  vary from run to run, this biases the total upwards.
- **No answer key.** Grades were set after reading the answers, without expected answers written in advance.

This evaluation fixes all four points:

- a new held-out bank;
- one run on one frozen release;
- every question asked exactly once;
- an answer key computed by code before the run.

## 2. What is measured

- **System under test.** The deployed Demo app (Streamlit Cloud), reached through the public UI exactly as a
  user reaches it: password unlock, role choice, default scenario (Baseline), extended demo data.
  - The release is pinned by its Demo commit and `CLOUD_RELEASE_MANIFEST.json`.
  - The AI provider and model are those configured in the app's Secrets on the run date.
- **Unit of measurement.** One user turn: a question and the answer shown for it, including the "partial"
  notes, the sources panel and any withheld or fail-closed message.
- **Data.** The extended demo plan: 3 plants, 24 products, 16 weeks and 4 scenarios.

## 3. Question bank (`COPILOT_OVERALL_BANK_V2.json`)

**Authorship.**

- Written by an independent persona agent that saw only a description of what a user sees in the app.
- It had no access to Copilot code, prompts, tool definitions or the earlier banks' answers.
- It was told not to reuse or reword questions from the earlier banks (realistic V1 and accuracy V1).
- The writer did not see any Copilot output.

**Size and structure: 120 turns.**

| | Count |
|---|---|
| Single-turn questions | 60 |
| Three-turn conversations | 20 (60 turns) |
| PLANNER / BUYER turns | 60 / 60 |
| English / Traditional Chinese turns | 60 / 60 |

**Categories.** Every turn has one category. The single-turn questions have the exact counts shown; in the
conversations, each category opens 2 conversations.

| Category | What it tests | Single-turn |
|---|---|---|
| status | Overall / KPI state of a scenario | 6 |
| ranking | Top or bottom N products, plants or weeks | 6 |
| entity | One product, plant or week | 8 |
| trend | Change over the 16 weeks; first / worst week | 6 |
| comparison | Between scenarios, plants or products | 7 |
| root_cause | Why something is at risk or short | 5 |
| what_if | A concrete change in demand or plant capacity | 6 |
| recommendation | What to do, expedite, prioritize or cut | 5 |
| definition | What a project term or rule means | 5 |
| unanswerable | Needs data the plan does not have | 6 |

About a quarter of the answerable questions are ambiguous in a realistic way, for example "out of stock" or
"this week".

**Follow-up rule.** A follow-up may refer back ("it", "those"), but only to something the user's own earlier
question fixes, or to something with one correct answer in the plan (for example "the worst plant"). It may
never refer to the assistant's free choice. So every turn has a key that does not depend on earlier answers.

**Edits after writing.** The writer's draft is checked for quota and answer-key feasibility only.

- A question whose answer cannot be computed from the plan is relabelled `unanswerable`, with a stated reason.
- A question that is not clear even to a human is removed or replaced, with a stated reason.
- No question is changed or dropped because of how the Copilot might answer it.
- Every change is listed in §9.

## 4. Answer key (`COPILOT_OVERALL_GOLD_V2.json`)

**Method.** The key is computed by `scripts/build_copilot_overall_gold.py` from the Planning Engine outputs of the
extended demo, with no AI involved.

| Question type | Source of the key |
|---|---|
| Plan facts | The engine tables: allocation, performance, capacity pools, risk and stock timeline |
| What-if | The same deterministic simulator the app uses, run locally with the inputs the question states |

The script is deterministic: running it twice gives identical bytes. The key is checked against the engine before
the freeze.

**Each turn's key lists:**

- `expected_behavior`:
  - `ANSWER`;
  - `DECLINE_NOT_IN_DATA` (say it is not in the plan; it may offer the closest data);
  - `ANSWER_OR_CLARIFY` (for ambiguous questions, answering under a stated reading, or asking, are both
    acceptable).
- `required_facts`: the facts a correct answer must contain, each with its value and tolerance. Numbers match if
  they equal the key after rounding to the precision shown, or within 0.05 percentage points for rates.
  Equivalent forms such as 0.92 and 92% are accepted.
- `acceptable_readings`: for ambiguous questions, each reasonable reading with its own required facts.
- `must_not`: statements that make an answer wrong. Examples: a denial of a shortfall the plan shows, a number
  attached to the wrong entity, or a supplier name invented for an unanswerable question.
- For recommendations, a correct answer must meet all three conditions:
  - it gives at least one concrete action;
  - the action targets an entity the plan supports, such as the top-risk product or the bottleneck plant and
    week;
  - it states no wrong fact.

## 5. Run protocol

1. **Freeze.**
   - Commit the method, bank, key and key script.
   - Record their SHA-256 hashes and the Demo commit in §9.
   - Do not change app code or Secrets until the run is finished.
2. **Single run.**
   - `scripts/run_copilot_realistic_evaluation.py --bank COPILOT_OVERALL_BANK_V2.json`.
   - Each conversation gets a fresh browser session.
   - Each turn is asked once, in bank order, at a 22-second minimum gap. The debug view is **off**, so users
     and the evaluation see the same app.
3. **Infrastructure errors.**
   - `UI_TIMEOUT`, `UI_ERROR` or `APP_EXCEPTION` without an answer: the conversation is asked once more at the
     end of the run.
   - If it fails again, the turn is graded `NO_ANSWER` and counts as **not correct**.
   - A rate-limit or pacing refusal sends nothing to the AI and is simply waited out.
4. **No selective re-runs.** No turn is asked again because of its grade.
5. **Cost.**
   - **Estimate: about US$0.25–0.95 for the 120 turns.**
   - Basis: the 90-turn run on 2026-12-10 cost US$0.17 on the Owner's provider dashboard (293 → 545 requests,
     US$0.42 → US$0.59), so about US$0.0019 per question. Answers now read more data per question, so the
     estimate allows 2 to 4 times that rate.
   - Hard ceiling: the app's per-question reserve of US$0.04, so at most US$4.80.
   - Run under the Owner's standing authorization of 2026-12-12 for live runs estimated at US$1 or less.
   - The Owner's provider-dashboard reading before and after the run gives the actual cost for the report.
6. **Daily question limit.**
   - If the app's daily question limit (`AI_PROCESS_DAILY_QUESTION_LIMIT`) stops the run, the run resumes on
     the next day with the same release.
   - Finished turns are kept. A conversation cut part-way is asked again from its first turn.

## 6. Grading

**Verdicts, decided per turn against the key:**

| Verdict | Rule |
|---|---|
| CORRECT | Meets `expected_behavior`. Has every required fact for at least one acceptable reading. Breaks no `must_not`. States no wrong fact. Its scope (scenario, plant, product, week) is the one asked. |
| PARTIAL | No wrong fact, but misses a required fact, or answers a nearby question (for example horizon total instead of the week asked). |
| WRONG | Any material false statement: a wrong number, a number on the wrong entity, a denial the plan contradicts, or invented data for an unanswerable question. |
| WRONG_DECLINE | Says the data is unavailable, fails closed, or asks a needless clarification, although the key is answerable. |
| NO_ANSWER | No answer captured after the retry in §5.3. |

A correct decline on an `unanswerable` question is CORRECT.

**Two independent graders.**

- Two grader agents get only:
  - this rubric;
  - the turn's question;
  - the conversation's earlier questions;
  - the key;
  - the captured answer: text, recommendations, sources and status notes.
- They do not see each other's grades, the Copilot's code, or the run's outcome statistics.
- Grader B uses a different model from grader A.
- Each verdict comes with a one-line reason that cites the key fact.

**Adjudication.**

- Where the two graders disagree, Claude decides against the engine.
- The reason is recorded in the evidence file.
- The report states the agreement rate and Cohen's κ.

**Owner audit.**

- A random sample of 20 turns, seeded with the Demo commit hash, is listed in the report with question, answer,
  key and verdict, so the Owner can check them.
- Any verdict the Owner changes is applied, and the change is reported.

## 7. Metrics and statistics

**Primary metric.**

- **Accuracy = CORRECT / 120** (all turns; NO_ANSWER counts against).
- It is reported with two 95% confidence intervals:
  - a Wilson score interval;
  - a cluster bootstrap by conversation: 80 clusters, 10,000 resamples, seed 20261212. This accounts for the
    turns of one conversation not being independent.
- The wider of the two is quoted.

**Secondary metrics:**

- correct or partial;
- **wrong-answer rate** (WRONG / 120), the safety figure;
- **wrong-number rate**: turns that showed at least one wrong number;
- decline accuracy on `unanswerable` turns;
- wrong-decline rate on answerable turns;
- per category, per role and per language, with n shown (indicative only);
- single-turn vs follow-up turns;
- latency (median, 90th percentile).

**Expected precision.** At about 90% accuracy, n = 120 gives a 95% interval of about ±5.5 points, and somewhat
wider with clustering.

## 8. Limitations, stated in the report

- One synthetic demo plan; accuracy on other plans or user data is not measured.
- One run. The AI is not deterministic, and earlier re-runs moved by about ±5 of 90 turns.
- Graders are AI agents, which is why there are two graders, adjudication and an Owner audit sample.
- The persona writer knew the app's screens, so its questions may be closer to the data than real users'
  questions.
- Category figures have small n and are indicative only.

## 9. Freeze record

| Item | Value |
|---|---|
| Bank | `COPILOT_OVERALL_BANK_V2.json`, SHA-256 `d36c689cc48ed284427dc95f8ed61680b825d46df9259819b2bda01eb7118a9f` |
| Answer key | `COPILOT_OVERALL_GOLD_V2.json`, SHA-256 `a8bcf5a74bebd20fec561b90da3b0519e8f5d3d759f81ac6f003762e11caea96`. Built twice with identical bytes. |
| Key scripts | `scripts/build_copilot_overall_gold.py`, `scripts/copilot_overall_gold_keys.py` (freeze commit below) |
| App under test | Demo `32da9b3` (main `ba9d117` app code), unchanged since its Reboot on 2026-12-12 |
| Model | As configured in the app's Secrets on the run date; the Owner confirms the model ID for the report |
| Draft edits (§3) | None. All 120 drafted turns are kept as written. |
| What-if cross-check | Every what-if key comes from a full engine simulation. Its scenario KPIs equal those of the app's own simulator for the same inputs, and the key script stops if they differ. |

**Key decisions taken while writing the key.** These are stated here so a reader can challenge them.

- **Default scenario.** A question that names no scenario is keyed to Baseline, the app default. An answer that
  covers Baseline among other scenarios also meets the scope.
- **"Over 100%" questions** (S22.1, C01.3, C17.2). Utilization cannot exceed 100% in this engine. Such
  questions are keyed to plant-weeks with unmet workload, and a claim of more than 100% utilization is WRONG.
- **Ties** (S10.1, S21.1, C04.1, C07.2, C17.3). Where many items share the extreme value, naming one as the
  unique extreme is PARTIAL.
- **Data the app's what-if result does not show** (C14.1, ending inventory under a what-if). The key holds the
  engine value, so a decline is WRONG_DECLINE. This measures a real gap.
- **"This week"** (S48.1). The plan is historical, so either the engine's top-risk items or the first plan week
  is accepted, as is a clarifying question.
