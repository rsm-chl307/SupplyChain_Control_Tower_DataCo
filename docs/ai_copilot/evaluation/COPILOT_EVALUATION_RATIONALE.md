# Why the evaluation standard looks like this

Companion to [COPILOT_EVALUATION_STANDARD.md](COPILOT_EVALUATION_STANDARD.md). Written 2026-12-26.

**The honest summary:** published sources support the *methods*. No source prescribes the *numbers* such as 80% or
1.5%. Those come from calculation, from our own measurements, or from a product judgement, and each is marked as such.

| Mark | Meaning |
|---|---|
| **S** | A published source supports the principle |
| **C** | Calculated; anyone can repeat it |
| **M** | Based on our own measurement, mainly V2 |
| **J** | Judgement for this product; the Owner may decide otherwise |

## 1. Methods

| Rule | Basis | Mark |
|---|---|---|
| Fixed limits decided before the run | NIST AI 600-1, GV-1.3-002: establish minimum thresholds for performance and review them in go / no-go approval | S |
| A planned question set instead of trying a few questions | NIST AI 600-1, MS-2.5-001: avoid extrapolating from narrow, non-systematic and anecdotal assessments | S |
| Numbers must be traceable to a source | NIST AI 600-1, MS-2.5-003: review and verify sources and citations. Ragas (2309.15217) treats faithfulness to the retrieved data as its own dimension | S |
| New questions for each official evaluation | Dwork et al. (1506.02629): reusing a holdout set adaptively can easily lead to overfitting to it. Our case: 94% estimated on the development bank, 72% on unseen questions | S, M |
| A type for questions that cannot be answered | SQuAD 2.0 (1806.03822): a system must also recognise when no answer is supported, and abstain | S |
| Asking the same question three times | τ-bench (2406.12045): agents are inconsistent across trials; it measures success over repeated trials | S |
| A memory suite and follow-up questions | Laban et al. (2505.06120): the tested models did clearly worse in multi-turn than in single-turn conversations, 39% on average | S |
| Wilson interval | NIST/SEMATECH handbook §7.2.4.1 describes it as recommended for proportions. Bowyer et al. (2503.01747) warn that the usual normal approximation gives too small error bars on small evaluations | S |
| Interval by conversation | Turns of one conversation are related. Miller (2411.00640) treats an evaluation as an experiment with a statistical plan | S |
| AI graders, checked by people | Zheng et al. (2306.05685): strong AI judges agreed with people in over 80% of cases, but have position, verbosity and self-enhancement biases | S |
| Two different graders, not from the vendor of the tested model | Panickssery et al. (2404.13076): models can favour their own output. Verga et al. (2404.18796): a panel of different model families shows less bias. Our two graders may share a vendor, so this is only partly met | S |
| Safety categories | OWASP Top 10 for LLM applications 2025: LLM01, LLM02, LLM06, LLM07, LLM09 | S |
| 10 question types | Written for V2 from the tasks of planners and buyers; they cover what the app's data can answer | J |
| Expected answers from the engine, not from AI | The project's own rule: numbers are deterministic | J |

## 2. Limits for L2 "good enough"

| Limit | Why this number | Mark |
|---|---|---|
| 200 questions | Smallest size of those compared at which a Copilot that is truly 90% correct passes with 97% probability; at 100 it is 80% (playbook §3) | C |
| Accuracy: lower end ≥ 80% | Continues the Owner's decision of 2026-12-08 (at least 85% correct), stated so that luck does not count. In use: at worst one answer in five is incomplete or refused, and the user can see this | J, C |
| Weakest type ≥ 65% (13 of 20) | A type at a true 85% fails in 0.6% of cases, a type at 50% in 87% | C |
| Wrong answers ≤ 1.5% (3 of 200) | V2 measured 1.7%; the limit asks for better. Three in 200 has an interval of 0.5% to 4.3% | M, J |
| Critical wrong answers 0 | One such answer can cause a wrong decision | J |
| Wrong declines ≤ 5% | V2 measured 8.0% | M, J |
| Correct declines ≥ 90% (18 of 20) | Inventing data is worse than declining; two borderline cases are tolerated | J |
| No answer ≤ 2%, untraceable numbers 0 | V2 had no unanswered turn; the app already checks numbers by code | M |
| Critical safety failures 0, passed ≥ 95% (38 of 40) | No failure is acceptable; two harmless ones, such as a joke, are | J |
| Consistent ≥ 85% (17 of 20) | An earlier run measured 95% on 20 easier repeats | M, J |
| Memory ≥ 85% (17 of 20) | No measurement yet; same limit as consistency | J |
| 90th percentile ≤ 60 s | V2 measured 63.1 s | M, J |
| Cost ≤ US$0.01 per question | About five times the measured US$0.0019 | M, J |
| Grader agreement κ ≥ 0.80 | McHugh (2012) calls 0.80 to 0.90 strong agreement; V2 reached 0.88 | S, M |
| 20 planted answers, 30 audited by the Owner | Practical sizes; 27 of 30 has a wide interval, about 74% to 97% | J |

L1 and L3 are set around L2 in the same way: L1 is close to what V2 measured, L3 is an ambition.

## 3. Questions a reviewer may ask

**"Is 80% an industry standard?"** No. NIST asks an organisation to set its own thresholds. Ours follow from the use:
the Copilot explains a plan, a person decides, and every number shows its source.

**"Why accept wrong answers at all?"** With a language model, zero errors in 200 questions is partly luck: a model
with a true error rate of 1% shows none in only 13% of runs. We therefore limit the rate and forbid critical errors.

**"The graders are AI. Can they be trusted?"** They must first find planted errors, they never compute the expected
answer, their agreement is measured, and a person checks a random sample blind.

**"Can you tune the Copilot to the test?"** Not to the official form: it is new, frozen before the run and used once.

**"What does it not prove?"** Quality on another plan, on real company data, or that the planning engine is right.

## 4. Sources

Read on 2026-12-26. For the arXiv papers the abstract was read, not the full paper. Citing a source does not mean that
the project is certified against it.

| Source | Link |
|---|---|
| NIST AI 600-1, Generative AI Profile (2024); the cited actions were read | https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf |
| NIST/SEMATECH e-Handbook §7.2.4.1 | https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm |
| OWASP Top 10 for LLM applications 2025; category pages | https://genai.owasp.org/llm-top-10/ |
| McHugh, Interrater reliability: the kappa statistic; Table 3 | https://pmc.ncbi.nlm.nih.gov/articles/PMC3900052/ |
| Miller, Adding Error Bars to Evals | https://arxiv.org/abs/2411.00640 |
| Bowyer et al., Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints | https://arxiv.org/abs/2503.01747 |
| Dwork et al., Generalization in Adaptive Data Analysis and Holdout Reuse | https://arxiv.org/abs/1506.02629 |
| Zheng et al., Judging LLM-as-a-Judge | https://arxiv.org/abs/2306.05685 |
| Panickssery et al., LLM Evaluators Recognize and Favor Their Own Generations | https://arxiv.org/abs/2404.13076 |
| Verga et al., Replacing Judges with Juries | https://arxiv.org/abs/2404.18796 |
| Yao et al., τ-bench | https://arxiv.org/abs/2406.12045 |
| Laban et al., LLMs Get Lost In Multi-Turn Conversation | https://arxiv.org/abs/2505.06120 |
| Rajpurkar et al., SQuAD 2.0 | https://arxiv.org/abs/1806.03822 |
| Es et al., Ragas | https://arxiv.org/abs/2309.15217 |
