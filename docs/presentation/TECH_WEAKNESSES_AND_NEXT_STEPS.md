# Technical weaknesses and next steps (internal)

**Status:** written 2026-12-13 for the Owner's fix list. This document is internal: the decks show only the
roadmap (§3), never this list (presentation decision Q17).

**Basis:**
- the repository at `2ca9526`;
- the Copilot overall evaluation on Demo `32da9b3`
  ([report](../ai_copilot/real_ai_roadmap/stage_8/evaluation/COPILOT_OVERALL_EVAL_REPORT.md)).

Every item gives its evidence, its impact and a suggested fix. Items are ordered by impact.

## 1. Copilot

| # | Weakness | Evidence | Impact | Suggested fix |
|---|---|---|---|---|
| C1 | **Incomplete answers** are the main accuracy gap. | 23 of 120 turns were PARTIAL: no wrong fact, but a required part was missing. | Accuracy is 71.7%, although 90.8% of answers state nothing false. | Fix C2–C4 first. Then re-run the frozen bank V2 as a new run, not as re-runs of single turns. |
| C2 | **Project rules are not restated.** The Copilot calls the priority tie-break or the At Risk / Watch rules "not described in the data". | S52.1, C10.3, C12.3, C15.3, C18.3 | Users get "unknown" for rules the project defines. | Give the model a rules section with the frozen rules and status definitions, as text it can cite. This is the RAG next step, in a small form. Memory rule: explain business definitions to users. |
| C3 | **Ending-inventory list is incomplete.** Camp Stove's 10 units were omitted twice. | S04.1: total 109, key 119. S06.1: 19 products at zero stock, key 18. These are the only two WRONG turns. | Wrong totals and counts. The sum passes the arithmetic check, because the check sees only the list the model chose. | Check whether the inventory section is truncated or filtered before the model sees it. Add a check that a scenario total equals the engine's scenario KPI. |
| C4 | **What-if answers are partial**: the overall figures without the product asked about, or the reverse. | S44.1, C06.3, C09.3, C16.3 | Follow-up what-if questions need a second ask. | In the what-if prompt, require both scenario KPIs and the named product's row when a product is in the question. |
| C5 | **Fail-closed refusals.** The app's checks refused 6 of 120 turns. | S02.1 `TL_TOOL_TIMEOUT`; S32.1 and S41.1 `EX_DERIVED_NUMBER_UNVERIFIED`; C05.2 `EX_UNVERIFIED_IDENTIFIER`; C08.3 `EX_METRIC_SUBSTITUTION`; C09.2 `EX_FACT_COUNT_INVALID` | Safe, since nothing wrong reaches the user, but 5% of questions get no answer. | Review each code on its turn. Derived differences such as "how much lower" need a supported difference calculation. Check whether the identifier and fact-count checks are too strict. |
| C6 | **Data said to be missing although the plan holds it.** | S12.1: fill rate per plant. S53.1: in-transit stock; the plan has scheduled external receipts. | Wrong declines (3 turns). | Map these terms to existing fields in the data map, for example "in transit" to `External_Receipts_Qty`. |
| C7 | **What-if returns no ending inventory per scenario.** | C14.1 | Stock questions under a what-if cannot be answered. | Add `Ending_Inventory` to `SIMULATED_SCENARIO_KPI` and `PRODUCT_IMPACT`. This is a tool change and needs Owner approval. |
| C8 | **Interpretation sentences are not verified.** | Sentences marked (解讀) are labelled as AI opinion, and no code checks them. | A misleading interpretation can pass, as in the RB05.1 history. | A negation check exists for one case (item 1, released). Extend semantic checks step by step. |
| C9 | **Latency** | Median 30 s, 90th percentile 63 s per question in the evaluation | Feels slow in a live demo. | Cache the Brief per scenario; reduce tool rounds where one read is enough. |
| C10 | **Run-to-run variation is not measured.** | One run only. Earlier dev runs moved by ±5 of 90 turns. | The 71.7% has a sampling interval but no run-to-run interval. | Run the same frozen bank 2–3 times on one release (about US$0.25–0.95 each) and report the spread. |
| C11 | **Legacy Buyer allowlist code remains.** | `BUYER_SECTIONS` in `src/ai_copilot/local_tool_contracts.py:250,329`. It is used only on the non-Copilot path; the Copilot gives both roles the same tools (decision Q12). | A reader may think the Buyer is restricted. | Remove the dead path or document it. This is a refactor and needs Owner approval. |

## 2. Product, engineering and operations

| # | Weakness | Evidence | Impact | Suggested fix |
|---|---|---|---|---|
| E1 | **No CI** | No `.github/` directory. Tests run only by hand (`.venv312/bin/python -B -m unittest discover -s tests`). | A regression can be released without anyone noticing. | GitHub Actions: unit tests on every push; the offline Copilot suites nightly. |
| E2 | **Usage counters are per process.** | The daily and session caps in `cloud_ai_service.py` live in memory. A Reboot or a second process resets them. | The real spend guarantee is the provider's monthly hard limit. | Keep the provider limit. If the app is ever opened up more widely, move the counters to a shared store. |
| E3 | **One synthetic dataset** | All measured results come from the extended synthetic demo: 24 products, 3 plants, 16 weeks. | Accuracy and value claims are not shown on real data. | Pilot with a real or anonymised dataset. Re-key the evaluation bank on it with the same key scripts. |
| E4 | **Trade-off analysis shows raw output.** | Scenarios page → 情境取捨分析: raw JSON scope and unrounded values (e.g. `0.9414358306188926`). See the screenshot notes in [README.md](README.md). | Poor presentation and hard to read. That screen was left out of the deck screenshots. | Hide the JSON behind an expander. Format ratios as % and quantities to 1 decimal place. |
| E5 | **Cloud hygiene and acceptance are open.** | `STAGE8_OPEN_ITEMS.md` items 5 and 9: remove the daily-limit override, rotate to the permanent password, decide whether AI stays on, and make the Stage 8 acceptance decision. | The Demo stays in its test configuration. | Owner decisions. |
| E6 | **The scenario-parameter form appears only after an upload.** | The demand and capacity change fields are on the Data page upload flow. The demo plan uses its packaged config. | The planning form cannot be shown without sample files. That screen was not captured. | Optional: let the extended demo be re-run with custom +/- % from the Data page. **Addressed 2026-12-14 (pending release):** a live adjustment panel recalculates demand %, capacity % and lost-sales % in place. |

## 3. Next steps (shown in the decks as a roadmap)

1. **RAG over project rules and definitions.** Let the Copilot cite the frozen rules, KPI definitions and status
   logic. This addresses C2 and C6.
2. **Connect SQL and ERP sources.** Read demand, inventory, capacity and receipts from a database instead of CSV
   upload, behind the same validated pipeline.
3. **Price data.** Turn unmet quantity into revenue at risk, so the impact is stated in money. This needs real
   prices.
4. **CI and scheduled evaluation.**
   - Unit tests on every push (E1).
   - Re-run the frozen evaluation bank V2 on every Copilot release, reported with the same method.
   - Measure run-to-run variation (C10).
5. **Copilot fixes** (C2–C7). Re-measure with a new, single, full run on bank V2.

## 4. Resolved since the presentation interview (2026-12-11)

| Earlier weakness | Resolved by |
|---|---|
| The what-if had no per-week product shortfalls (RB06.2) | Item B: `PRODUCT_SHORTFALL` records. Released in Demo `32da9b3`. |
| The PARTIAL banner was wrong when an interpretation was present | Item 5: precise partial note. Released in Demo `32da9b3`. |
| The RB03.3 fix was not released | Released in Demo `84685d2` |
| Doc contradictions (readme still described Power BI; AGENTS.md said AI was deferred) | `662a1fc` |
