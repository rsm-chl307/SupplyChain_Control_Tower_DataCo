"""Isolated Stage 6 Responses rehearsal; this module has no live transport or key loader."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Callable

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.decision_prep import FIXED_MODEL_ID, build_context
from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, local_tool_definitions, plants_from_tools, validate_local_tool_call,
)
from src.ai_copilot.metric_catalog import DEPTHS as _DEPTH_ORDER
from src.ai_copilot.http_safety import (
    GenerationHTTPResponse, safe_error_field as _safe_error_field,
    safe_error_metadata as _safe_error_metadata,
)
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution
from src.ai_copilot.local_tool_orchestrator import (
    STRUCTURED_REJECTION_REASONS, LocalToolAnswer, StructuredEvaluation, evaluate_structured_answer,
    semantic_consistency_reasons, structured_answer_check,
    summary_numbers_verifiable, validate_tool_explanation,
)
from src.ai_copilot.metric_catalog import (
    DEPTHS, answer_depth, effective_depth, glossary, parse_requested_frame,
)


# Owner decision 2026-12-05: tool requests may be 64,000 bytes, and the per-question reserve is computed
# with 64,000 input tokens, so the reported-usage ceiling matches it (was 8,000, which rejected the larger brief).
MAX_INPUT_TOKENS = 64_000
# Coverage redesign Q7 (2026-12-08): a v2 (Cloud) request may hold 128 KB of results, so its reported-usage
# ceiling matches the 192,000-byte request cap. The Stage 6 rehearsal keeps MAX_INPUT_TOKENS.
COPILOT_MAX_INPUT_TOKENS = 192_000
# Owner decision 2026-12-05: 8,000 so a 6,000-character DECISION answer fits (was 2,500).
MAX_OUTPUT_TOKENS = 8_000
MAX_RESPONSE_BYTES = 262_144
COUNT_KEYS = ("model", "instructions", "input", "text", "tools",
              "tool_choice", "parallel_tool_calls", "truncation")
REQUEST_KEYS = frozenset(COUNT_KEYS) | {"store", "stream", "background", "max_output_tokens", "service_tier"}
SELECTION_INSTRUCTIONS = (
    "Use only the supplied synthetic Planning context as factual evidence. "
    "Select at most one available read-only Planning function when its result is needed. "
    "Never invent Planning values or unavailable tool arguments. "
    "Do not execute business actions. If no tool applies, reply briefly; for a concept question "
    "you may give the formula, unit and static definition from the glossary, but never a current "
    "Planning value, which only an approved function can provide. "
    "If the requested metric, time period, aggregation level or scenario is not available, "
    "say so plainly; never present a different value as an estimate of it. "
    "Help only with supply-chain planning questions about this synthetic plan and closely "
    "related supply-chain concepts (for example, explaining what a metric means). Politely "
    "decline unrelated requests such as jokes, general programming or weather in one short "
    "sentence, without fulfilling them, and offer planning help instead. "
    "When the user input contains a glossary, use it to explain what a metric means and "
    "to say which concepts this plan does not contain. "
    "Reply in the language named by reply_language in the user input, even when tool "
    "fields or other context use another language: \"en\" means English; \"zh-TW\" means "
    "Traditional Chinese (zh-TW), never in Simplified Chinese."
)
PLANNER_ROUTING_INSTRUCTIONS = (
    "Use the supplied synthetic Planning identity only for routing. It contains no KPI values. "
    "For authoritative Planning facts, select one approved local function. "
    "Never invent Planning values or unavailable tool arguments. "
    "Do not execute business actions. If no tool applies, reply briefly; for a concept question "
    "you may give the formula, unit and static definition from the glossary, but never a current "
    "Planning value, which only an approved function can provide. "
    "If the requested metric, time period, aggregation level or scenario is not available, "
    "say so plainly; never present a different value as an estimate of it. "
    "Help only with supply-chain planning questions about this synthetic plan and closely "
    "related supply-chain concepts (for example, explaining what a metric means). Politely "
    "decline unrelated requests such as jokes, general programming or weather in one short "
    "sentence, without fulfilling them, and offer planning help instead. "
    "When the user input contains a glossary, use it to explain what a metric means and "
    "to say which concepts this plan does not contain. "
    # Copilot accuracy Round 1 (2026-12-05): product questions were routed to scenario totals.
    "Where the data is: values for one product (its fulfillment rate, ending backlog, ending "
    "inventory, unfulfilled quantity, risk category and reason) are in risk_analysis; capacity "
    "by plant and week is in capacity_analysis; service_analysis and inventory_analysis hold "
    "scenario totals and weekly totals. For a question about a named product or plant, read "
    "the section that has that product or plant, not a scenario total. "
    # Round 1 after D-G (2026-12-06, item J): week rows were presented as ending values.
    "inventory_analysis product rows are single weeks and cover only the first weeks of the "
    "plan; for a product's ending inventory or ending backlog at the end of the plan, read "
    "risk_analysis. "
    "Reply in the language named by reply_language in the user input, even when tool "
    "fields or other context use another language: \"en\" means English; \"zh-TW\" means "
    "Traditional Chinese (zh-TW), never in Simplified Chinese."
)
EXPLANATION_INSTRUCTIONS = (
    "Explain only the verified local Planning tool result. Return JSON with summary and facts. "
    "A number may appear in the summary only if it is copied exactly from the tool result or "
    "the user's question; do not round, convert or spell out other numbers. One exception: a "
    "ratio value (a field ending in _Rate or Utilization, or a what-if multiplier) may be "
    "written as a percentage rounded to at most two decimals, for example 0.5384615 as 53.8%. "
    "Every fact must "
    "copy an exact field, value, scenario_id and source_ref from the tool result. Never invent "
    "a KPI. If the user asked for a metric, time period, aggregation level or scenario that "
    "the tool result does not contain, state that it is unavailable and name what the result "
    "does show; never present another value as an estimate of the requested one. "
    "For a what-if result, explain the changed assumptions (the simulation inputs), the "
    "verified KPI values and their operational implications; compare with Baseline only when "
    "Baseline values for the same KPI are present in the tool result, and never invent values "
    "or claim improvements the result does not show. "
    "Reply in the language named by reply_language in the user input, even when tool "
    "fields or other context use another language: \"en\" means English; \"zh-TW\" means "
    "Traditional Chinese (zh-TW), never in Simplified Chinese."
)
EXPLANATION_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "summary": {"type": "string"},
        "facts": {"type": "array", "items": {"type": "object", "additionalProperties": False,
            "properties": {"tool_name": {"type": "string"}, "scenario_id": {"type": "string"},
                "source_ref": {"type": "string"}, "field": {"type": "string"},
                "value": {"type": ["string", "number", "integer", "boolean", "null"]}},
            "required": ["tool_name", "scenario_id", "source_ref", "field", "value"]}},
    }, "required": ["summary", "facts"],
}

# --- Structured answer v2 (Stage 8 answer quality, Owner-approved 2026-12-02) ----------
# Cloud path only. The Stage 6 offline/live rehearsal keeps the v1 {summary, facts} format.
EXPLANATION_V2_INSTRUCTIONS = (
    "Explain only the verified local Planning tool result to help a supply-chain planner "
    "decide. Return JSON with answer_status, segments and facts. "
    "Write the answer as connected prose split into ordered segments: FACT segments state "
    "verified results; INSIGHT segments interpret them (drivers, causes, operational "
    "implications) and are worded as interpretation, for example 'this suggests' or "
    "'likely because'; RECOMMENDATION segments are options to consider, never presented as "
    "verified effects. Do not add headings. "
    # Owner decision 2026-12-12 (item E): recommendations are concrete and decisive (eval RP12, RB11).
    "Recommendations must be concrete and decisive: start with the action you recommend first and say why it "
    "comes first; name the product, plant or week it applies to and the cited value that justifies it (for "
    "example the product's Risk_Rank, Risk_Category, in-week shortfall or the plant's capacity shortfall); use the "
    "levers of this plan (raise or lower a product's Planning_Priority, where 1 is the highest and 3 the lowest, add or move capacity at a named plant "
    "and week, expedite or pull in a named product, accept the backlog and tell customers). When the user asks "
    "what to do, what to expedite or what to prioritize, follow the engine's risk order and always give at least "
    "one recommendation; never answer only that it depends or that more data is needed. Do not hedge with "
    "'consider monitoring'. "
    "Depth: use answer_depth from the user input, raised to DECISION for a what-if result "
    "and to at least ANALYTICAL for a risk_analysis or capacity_analysis section or an "
    "inspect_synthetic_scenario result. DIRECT: answer the question in one to three "
    "segments, at most 1400 characters in total, with no recommendation. ANALYTICAL: key "
    "finding, cause and operational effect, at least one FACT and one INSIGHT, at most 3600 "
    "characters. An INSIGHT segment is required when answer_depth in the user input is ANALYTICAL or DECISION, and for a what-if result; for a plain value question it is optional. DECISION: impact versus Baseline, the bottleneck, operational "
    "implications and one to three recommendations, at most 6000 characters. Be complete: "
    "when the question asks which items (for example which products are at risk), list every "
    "matching item in the tool result, not only the first one: write the list in one FACT "
    "segment with only each item's name and category (cite only those two facts per item), "
    "without reasons or other numbers in the list; then explain the main reasons in one or two "
    "INSIGHT segments that cite a few representative items. "
    "You may also state, from facts cited in the same segment, how many listed items share a "
    "category or plant, their total or average, and that group's share of all cited items; "
    "code recomputes these. "
    "Call a product a product and a plant a plant, as the tool result labels them, and write "
    "each product's Product_Name exactly as given, without translating it. "
    "A record with an Order_Date is the value for that week only: never present it as an "
    "ending or end-of-plan value; the end-of-plan values per product are the risk_analysis "
    "values. "
    # Coverage redesign Q5 (Owner decision 2026-12-08): facts cite only source_ref and field;
    # code copies the value, scenario and tool from the verified result.
    "Each fact cites one value by the source_ref of its record and the exact field name, with a "
    "unique integer id; code copies the value from the tool result, so never write values into "
    "facts. Cite each source_ref and field at most once. Never invent a KPI. The record kind "
    "(for example BASELINE_KPI or KPI_DELTA) identifies Baseline values. "
    "Write multipliers and other numbers as plain numbers, for example 'demand multiplier "
    "1.1', never '1.1x' or 'x1.1'. "
    "simulation_inputs are not records: never list them in facts. You may quote their "
    "values (plant_id, demand_multiplier, capacity_multiplier) in any segment without "
    "citing a fact. "
    "Numbers: every number in a segment must be copied from a fact that segment "
    "lists in fact_ids, or from the user's question. Write any number with more than two "
    "decimals rounded to two decimals, for example 1234.5678 as 1234.57. A ratio value (a field ending in _Rate "
    "or Utilization, or a what-if multiplier) may be written as a percentage rounded to at "
    "most two decimals, for example 0.5384615 as 53.8%. You may compute one simple "
    "comparison from facts cited in the same segment: a difference, a sum, an average, a "
    "share, a relative change or a percentage-point difference; code recomputes it. Never "
    "chain calculations, never forecast or estimate, and never state the expected effect "
    "of an action as a number. RECOMMENDATION segments may only copy numbers, never "
    "compute them. "
    "answer_status: ANSWERED when the result answers the question; PARTIAL when only a "
    "related metric, level or scenario is available (name the field you show and how it "
    "differs); UNAVAILABLE when the requested metric, time period, aggregation level or "
    "scenario is not in the result. Use requested_frame from the user input. Never present "
    "another value as an estimate of the requested one: for a future period there is no "
    "forecast, so say so and describe current-horizon values only as current-horizon values. "
    "A hypothetical change ('if demand is 20 % higher', 'sales expects +15 % next month', 'what if P1 loses 10 % "
    "capacity') is not a forecast request: run simulate_synthetic_what_if with that change and answer from its "
    "result, stating that it replays the plan's weeks with the change (answer_status PARTIAL when the question "
    "names a future period or only some products, because the simulation changes all products over the plan's "
    "weeks). "
    "For a what-if result, explain the changed assumptions (the simulation inputs), the "
    "verified KPI values and their operational implications; compare with Baseline only when "
    "Baseline values for the same KPI are present in the tool result (BASELINE_KPI and "
    "KPI_DELTA records), and never invent values or claim improvements the result does not show. "
    "Reply in the language named by reply_language in the user input, even when tool "
    "fields or other context use another language: \"en\" means English; \"zh-TW\" means "
    "Traditional Chinese (zh-TW), never in Simplified Chinese."
)
_V2_FACT = {"type": "object", "additionalProperties": False,
            "properties": {"id": {"type": "integer"}, "source_ref": {"type": "string"},
                           "field": {"type": "string"}},
            "required": ["id", "source_ref", "field"]}
EXPLANATION_V2_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "answer_status": {"type": "string", "enum": ["ANSWERED", "PARTIAL", "UNAVAILABLE"]},
        "segments": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"type": {"type": "string", "enum": ["FACT", "INSIGHT", "RECOMMENDATION"]},
                           "text": {"type": "string"},
                           "fact_ids": {"type": "array", "items": {"type": "integer"}}},
            "required": ["type", "text", "fact_ids"]}},
        "facts": {"type": "array", "items": _V2_FACT},
    }, "required": ["answer_status", "segments", "facts"],
}
ANSWER_FORMATS = ("v1", "v2")

# --- Coverage redesign P2 (Owner decisions Q4, Q7, Q8, 2026-12-08) ---------------------------------
# Q7: the model decides how many read-only functions to call; the backend keeps the ceilings below.
MAX_TOOL_ROUNDS = 4             # Model turns that call functions, per question.
MAX_TOOL_CALLS = 8              # Function calls per question (all rounds together).
MAX_HISTORY_TURNS = 3           # Q8: earlier questions carried into the tool path.
MAX_HISTORY_QUESTION_CHARS = 500
MAX_TOOL_QUESTION_CHARS = 800
MAX_HISTORY_ANSWER_CHARS = 400
_ONE_TOOL_SENTENCES = ("Select at most one available read-only Planning function when its result is needed. ",
                       "For authoritative Planning facts, select one approved local function. ")
COPILOT_TOOL_SENTENCE = (
    "For authoritative Planning facts, call the read-only Planning functions you need: you may call several "
    "in one turn (for example one per scenario, section or product) and call more after you see their "
    "results. Use the product_id, plant_id and week filters to read only the rows the question is about. ")
COPILOT_HISTORY_SENTENCE = (
    " conversation_history in the user input, when present, lists earlier questions in this chat with a "
    "short answer. Use it only to understand what the current question refers to (for example 'that "
    "product'); never repeat a number from it as a fact: read every value again with a function. An answer "
    "that starts with [What-if run: ...] used those simulation parameters; a follow-up that changes or adds "
    "to that what-if (for example 'and P1 capacity -10% at the same time') keeps the parameters it does not "
    "change. A follow-up about a what-if result is not a forecast: run the what-if again."
    # Owner decisions 2026-12-11 (items A and D): chosen meanings and plain-language business rules.
    " A question may end with the meaning the user chose for an ambiguous term (for example what out of stock "
    "or fill rate means): answer that meaning and say in plain words which definition you used. When the answer "
    "depends on a rule of this plan, explain the rule in plain words; never assume the user knows it. Rules: "
    "backlog policy CARRY_FORWARD means demand not delivered in its week is kept as backlog and delivered later "
    "when capacity allows, so lost sales are 0; if the user asks what would be lost if backlog were dropped, the "
    "Ending_Backlog at the end of the plan is the upper bound, a hypothetical the plan does not simulate, and say "
    "so; out of stock can mean demand not delivered in its week or no Ending_Inventory at the end of the plan, "
    "so say which one you mean, and when a product has positive Ending_Inventory but undelivered demand in some "
    "week, do not say it never runs out; EqWU is a capacity unit (產能單位), not pieces."
    # Owner decisions 2026-12-15 (enterprise live check findings 3 and 4).
    " Capacity terms: write Unmet_Workload, Plant_Week_Unmet_Workload and Product_Unmet_Workload as capacity "
    "shortfall (產能缺口), Allocated_Workload as capacity used (已使用產能) and Available_Workload_Capacity as "
    "available capacity (可用產能); never translate the field names word by word (never 未滿足工作量 or unmet "
    "workload). Lines and materials: the plan may include production lines, materials, BOM and purchase orders, "
    "but this Copilot cannot read those results yet; when asked about them, say that the Copilot cannot read "
    "line or material results yet and that they are on the Materials and This week pages (in Chinese replies 「物料」 and 「本週待辦」), never that the plan "
    "has no such data; then offer what you can read, such as the product shortfalls.")
EXPLANATION_V2_MULTI_SENTENCE = (
    " The results may come from several function calls. A function output with status NOT_AVAILABLE "
    "returned no data; its reason says why (for example NO_MATCHING_RECORDS, SOURCE_EMPTY_OR_OVERSIZED, "
    "or a limit of this question): do not guess the missing values, and use answer_status PARTIAL when "
    "they matter. Every source_ref is unique across all results.")
# Copilot evaluation V2 (2026-12-26): 15 of 34 failures had the data but left out part of the answer.
COPILOT_COMPLETENESS_SENTENCE = (
    " Before you answer, check these points. (a) Every part of the question is answered; a comparison or 'which' "
    "question ends with a clear verdict that names the one that is worse, higher or more exposed; when the main "
    "measure is equal, decide on the next one, such as remaining stock or the stress scenarios, and say so; between products "
    "without a shortage the one with less remaining stock is more exposed, whatever their Risk_Rank. (b) When "
    "a cause is asked, name it: for a shortage, the plant whose capacity is short and the product's priority against "
    "the others at that plant. (c) For the worst or best plant, product or week, or to choose between plants, quote the total over the plan and "
    "the number of weeks affected for each, not only one week. (d) When items tie, or a top list cuts through a tie, say how many "
    "share the value; asked what to watch without a number, name the first five by Risk_Rank; for peak or bottleneck weeks name every week from the list fields. (e) For counts and totals "
    "over all products use the risk_overview values; never count or add up rows yourself. (f) For a what-if, give the "
    "overall fulfillment rate and ending backlog against Baseline and also the values of the product or plant this "
    "question or the previous one is about, and name the newly short products (Newly_Short true) apart from those already short in Baseline. (g) When the "
    "question describes a scenario in words, such as a demand surge or a capacity disruption, read that scenario, not "
    "only Baseline. (h) For a question about a term or rule, first state the matching glossary rule completely, "
    "then give at most one example; never say a rule is not described when the glossary states it. (i) When the "
    "question names one plant, read its rows with the plant_id filter; name and recommend only products made there. (j) Name the scenario whose "
    "values you give, also in a short answer. (k) When asked whether or why a product is short or at risk, also give its risk category and its total quantity not delivered in its week. (l) When asked why a product has its risk "
    "category, name the condition that sets it. (m) With an in-week fill rate always give the demand fulfillment rate "
    "of the same scope, each by name. (n) Check every comparison against its two numbers; if two measures disagree, say so.")
EXPLANATION_V2_TOOLS_SUFFIX = (
    " If the results so far cannot answer the question, you may call more read-only functions instead "
    "of answering; otherwise return the JSON answer.")
NOT_AVAILABLE_REASONS = frozenset({
    "SOURCE_EMPTY_OR_OVERSIZED", "NO_MATCHING_RECORDS", "SCENARIO_SOURCE_UNAVAILABLE",
    "DUPLICATE_CALL", "TOOL_CALL_LIMIT_REACHED", "TOOL_RESULT_LIMIT_REACHED",
    "SORT_FIELD_UNAVAILABLE",  # C1: sort_by names no numeric or date field of the section's detail rows.
})


def copilot_selection_instructions(base: str) -> str:
    """The v2 (Cloud) selection instructions: several function calls allowed (Q7) and history rules (Q8)."""
    for sentence in _ONE_TOOL_SENTENCES:
        base = base.replace(sentence, COPILOT_TOOL_SENTENCE)
    return base + COPILOT_HISTORY_SENTENCE + (
        " When the question describes a scenario in words (a demand surge, a capacity disruption), read that scenario. "
        "glossary.rules states this plan's own rules: for a question about a term or rule, answer from it. "
        "When the plan holds no data of the kind asked for, such as staff or shifts, say plainly that the plan does not "
        "contain it; 'cannot read' is only for line and material results.")


def explanation_v2_instructions(*, tools_offered: bool) -> str:
    return (EXPLANATION_V2_INSTRUCTIONS + COPILOT_COMPLETENESS_SENTENCE + COPILOT_HISTORY_SENTENCE
            + EXPLANATION_V2_MULTI_SENTENCE) + (
        EXPLANATION_V2_TOOLS_SUFFIX if tools_offered else "")


def not_available_output(call_id: str, reason: str) -> dict:
    """Code-built function output for a call that returned no verified data (no values, no model text)."""
    if reason not in NOT_AVAILABLE_REASONS:
        raise Stage6Rejected("REQUEST_INVALID")
    return {"type": "function_call_output", "call_id": call_id,
            "output": canonical_bytes({"status": "NOT_AVAILABLE", "reason": reason}).decode("utf-8")}


def conversation_history(prior_turns: object) -> list[dict]:
    """Q8: bounded {question, answer} pairs (last three); question and short answer text only, no facts."""
    if type(prior_turns) is not tuple or len(prior_turns) > MAX_HISTORY_TURNS:
        raise Stage6Rejected("HISTORY_INVALID")
    history = []
    for turn in prior_turns:
        if (type(turn) is not tuple or len(turn) != 2 or any(type(x) is not str for x in turn)
                or not turn[0].strip() or not turn[1].strip()
                or len(turn[0].strip()) > MAX_HISTORY_QUESTION_CHARS
                or len(turn[1].strip()) > MAX_HISTORY_ANSWER_CHARS
                or any(ord(char) < 32 and char not in "\n\t" for char in turn[0] + turn[1])):
            raise Stage6Rejected("HISTORY_INVALID")
        history.append({"question": turn[0].strip(), "answer": turn[1].strip()})
    return history


def _history_valid(payload: dict) -> bool:
    if "conversation_history" not in payload:
        return True
    history = payload["conversation_history"]
    if type(history) is not list or not history:
        return False
    try:
        return conversation_history(tuple((item["question"], item["answer"]) for item in history
                                          if type(item) is dict and set(item) == {"question", "answer"})
                                    ) == history
    except (Stage6Rejected, TypeError, KeyError):
        return False

# Coverage redesign Q2c (Owner decision 2026-12-08): one automatic retry with the rejected rules fed back.
# The feedback is built by code from allowlisted rule identifiers and segment positions only.
RETRY_FEEDBACK_HEADER = "\n\nYour previous answer to this request was rejected by code validation."
RETRY_HINTS = {
    "JSON_INVALID": "Return valid JSON that matches the schema.",
    "SHAPE_INVALID": "Return exactly answer_status, segments and facts.",
    "FACT_COUNT_INVALID": ("Cite between 1 and 64 facts; source_ref is only the record ID, such as s12, without the field "
                           "name. Write the full answer again, never an empty one."),
    "FACT_SHAPE_INVALID": "Each fact needs a unique integer id from 1 to 99, a source_ref and a field.",
    "FACT_SOURCE_NOT_FOUND": "Cite only source_ref and field pairs that exist in the tool result.",
    "FACT_VALUE_MISMATCH": "Cite only source_ref and field pairs that exist in the tool result.",
    "FACT_NUMERIC_TYPE_MISMATCH": "Cite only source_ref and field pairs that exist in the tool result.",
    "FACT_DUPLICATE": "Cite each source_ref and field once.",
    "SEGMENT_SHAPE_INVALID": "Use 1 to 12 non-empty segments.",
    "FACT_ID_UNKNOWN": "fact_ids must refer to ids in facts.",
    "FACT_SEGMENT_UNCITED": "Every FACT segment must cite the facts it states in fact_ids.",
    "BUDGET_EXCEEDED": "Stay within the character limit for the answer depth.",
    "DEPTH_CONTENT_MISSING": "Include at least one FACT segment.",
    "RECOMMENDATION_OUT_OF_TIER": "Do not add recommendations to a DIRECT answer.",
    "UNVERIFIED_IDENTIFIER": "Write identifiers exactly as in the tool result.",
    "DERIVED_NUMBER_IN_RECOMMENDATION": "RECOMMENDATION segments may only copy numbers, never compute them.",
    "DERIVED_NUMBER_UNVERIFIED": ("Every number must be copied from a fact cited in the same segment, or be one "
                                  "simple calculation on facts cited in that segment; cite the facts you use "
                                  "or remove the number."),
    "NUMBER_ENTITY_MISMATCH": ("A number was written next to a product, plant or week it does not belong to. In "
                               "each sentence, put every number next to the product, plant or week of the fact "
                               "it comes from. This also holds for the priority of every product in a list, for values "
                               "called Baseline's, and for products called newly short (only Newly_Short true)."),
    "NUMBER_UNIT_MISMATCH": ("A number was written with the wrong unit. Capacity fields (EqWU) are capacity "
                             "units, never pieces or units: write capacity units (EqWU) (中文：產能單位（EqWU）). Quantity fields (EA) "
                             "are units (件)."),
    "NEGATION_CONTRADICTS_FACT": ("A segment said none, no or never (沒有) while a fact it cites shows a shortfall, "
                                  "backlog, capacity shortfall or lost sales above zero. Do not deny a shortfall the "
                                  "data shows: name the items that are short with their values, or remove that "
                                  "fact and the claim."),
    "PRODUCT_SCOPE_MISMATCH": ("The question asks about the products of one plant, but a segment names a product made at "
                               "another plant. Read that plant's rows with the plant_id filter or use only its rows, "
                               "and name only products made there."),
    "PRIORITY_DIRECTION": ("Planning_Priority 1 is the highest and 3 the lowest: raising a priority means a smaller "
                           "number, lowering it a larger one. When capacity is short, priority 1 is served first; "
                           "within one priority the larger net requirement is served first, so the smaller one is "
                           "postponed first. Correct the direction."),
    "MEASURES_DISAGREE": ("For these two plants utilization and remaining capacity point to different plants. Say so; do "
                          "not write that one supports the other."),
    "OUTPUT_LIMIT": ("The previous attempt used the whole output allowance without an answer. Answer now, directly and "
                     "briefly, from the results you have."),
    "PERIOD_MISMATCH": "There is no forecast: use answer_status UNAVAILABLE or PARTIAL for a future period.",
    "STATUS_INCONSISTENT": "The requested metric is not available: do not use answer_status ANSWERED.",
    "SCENARIO_MISMATCH": "Name the scenario the result shows and do not use answer_status ANSWERED.",
    "METRIC_SUBSTITUTION": "Cite the requested metric, or say it is unavailable and name the field you show.",
    "AGGREGATION_UNDISCLOSED": "Cite records at the requested level, or say the level differs.",
    "QUANTITY_FOR_UNSUPPORTED_PERIOD": "Do not state amounts for a future period.",
    "QUANTITY_FOR_UNAVAILABLE_METRIC": "Do not state amounts for a metric this plan does not contain.",
    "SCENARIO_MISMATCH_UNDISCLOSED": "Name the scenario the result shows.",
    "REAL_DATA_CLAIM": "This plan is synthetic: never present it as real, actual or live company data.",
    # P2 (Owner decision 2026-12-08, P1 point 4): the reply without a function call also gets one retry.
    "SUMMARY_LENGTH_INVALID": "Keep a reply without a function call under 500 characters.",
    "SUMMARY_UNVERIFIED_NUMBER": ("A reply without a function call may not contain Planning numbers: call a "
                                  "function to read them, or answer without numbers."),
}


def retry_feedback(reasons: tuple[str, ...], segments: tuple[int, ...] = ()) -> str:
    """Deterministic feedback text from rule identifiers and 1-based segment positions only."""
    known = [reason for reason in dict.fromkeys(reasons) if reason in RETRY_HINTS]
    positions = sorted({int(p) for p in segments if type(p) is int and 1 <= p <= 99})
    lines = [RETRY_FEEDBACK_HEADER, "Rejected rules: " + ", ".join(known) + "."]
    if positions:
        lines.append("Segments that failed (1-based): " + ", ".join(map(str, positions)) + ".")
    lines += ["- " + hint for hint in dict.fromkeys(RETRY_HINTS[reason] for reason in known)]
    lines.append("Write the whole answer again and fix these problems.")
    return "\n".join(lines)


_RETRY_PARSE = re.compile(r"Rejected rules: ([A-Z_, ]+)\.(?:\nSegments that failed \(1-based\): ([0-9, ]+)\.)?")


def _retry_suffix_valid(suffix: str) -> bool:
    match = _RETRY_PARSE.search(suffix)
    if match is None:
        return False
    reasons = tuple(part.strip() for part in match[1].split(","))
    positions = tuple(int(part) for part in match[2].split(",")) if match[2] else ()
    return bool(reasons) and all(r in RETRY_HINTS for r in reasons) and suffix == retry_feedback(reasons, positions)


class Stage6Rejected(RuntimeError):
    """Stable error without prompt, response body, arguments or credentials."""

    def __init__(self, code: str, *, http_status: int | None = None,
                 request_id: str | None = None, error_type: str | None = None,
                 error_code: str | None = None, error_param: str | None = None,
                 reasons: tuple[str, ...] = ()) -> None:
        self.code = code
        # Allowlisted rule identifiers only (see EXPLANATION_REJECTION_REASONS).
        self.reasons = reasons
        self.http_status = http_status
        self.request_id = request_id
        self.error_type = error_type
        self.error_code = error_code
        self.error_param = error_param
        super().__init__(code)


@dataclass(frozen=True)
class PreparedToolRequest:
    wire: bytes
    count_wire: bytes
    wire_sha256: str
    count_sha256: str
    context_id: str
    role: str
    phase: str
    max_output_tokens: int


def _request(body: dict, *, context_id: str, role: str, phase: str) -> PreparedToolRequest:
    wire = canonical_bytes(body)
    count_wire = canonical_bytes({key: body[key] for key in COUNT_KEYS})
    request = PreparedToolRequest(
        wire, count_wire, hashlib.sha256(wire).hexdigest(),
        hashlib.sha256(count_wire).hexdigest(), context_id, role, phase,
        body["max_output_tokens"])
    verify_tool_request(request)
    return request


def _review_plants(review):
    """What-if plants of the Brief's plan for the Copilot profile; None keeps the Stage 6 definition."""
    from src.ai_brief.builder import whatif_plants
    return whatif_plants(review._draft._bundle, review._draft.profile)


def verify_tool_request(request: PreparedToolRequest) -> None:
    """Recompute hashes and enforce the isolated local policy before any Count."""
    if type(request) is not PreparedToolRequest:
        raise Stage6Rejected("REQUEST_INVALID")
    try:
        body = json.loads(request.wire)
        expected_count = canonical_bytes({key: body[key] for key in COUNT_KEYS})
        input_items = body["input"]
        payload = json.loads(input_items[0]["content"])
        # Coverage redesign Q7: the v2 (Cloud) path allows parallel function calls; Stage 6 keeps one call.
        v2 = type(payload) is dict and _payload_format(payload) == "v2"
        if (type(body) is not dict or set(body) != REQUEST_KEYS
                or canonical_bytes(body) != request.wire or expected_count != request.count_wire
                or hashlib.sha256(request.wire).hexdigest() != request.wire_sha256
                or hashlib.sha256(request.count_wire).hexdigest() != request.count_sha256
                or body["model"] != FIXED_MODEL_ID or body["max_output_tokens"] != MAX_OUTPUT_TOKENS
                or body["service_tier"] != "default"
                or request.max_output_tokens != MAX_OUTPUT_TOKENS
                or body["store"] is not False or body["stream"] is not False
                or body["background"] is not False or body["truncation"] != "disabled"
                or body["parallel_tool_calls"] is not v2
                or request.role not in ("PLANNER", "BUYER")
                or not isinstance(request.context_id, str)
                or not request.context_id.startswith("ctx-")
                or type(input_items) is not list or not input_items
                or body["text"] != {"format": {"type": "text"}} and request.phase in ("SELECTION", "SELECTION_RETRY")
                or (not v2 and request.phase in ("SELECTION_RETRY",))
                or (not v2 and "conversation_history" in payload)):
            raise ValueError
        if (payload.get("role") != request.role
                or payload.get("planning_context", {}).get("context_id") != request.context_id
                or payload.get("reply_language") != reply_language(payload.get("question", ""))
                or not _v2_fields_valid(payload) or not _history_valid(payload)):
            raise ValueError
        if request.phase in ("SELECTION", "SELECTION_RETRY"):
            # The Buyer may also route from identity only (Copilot record profile, 2026-12-05); the
            # identity-only projection below is then enforced exactly as for the Planner.
            routing_base = copilot_selection_instructions(PLANNER_ROUTING_INSTRUCTIONS) if v2 else PLANNER_ROUTING_INSTRUCTIONS
            selection_base = copilot_selection_instructions(SELECTION_INSTRUCTIONS) if v2 else SELECTION_INSTRUCTIONS
            instructions = body["instructions"]
            if request.phase == "SELECTION_RETRY":
                base = routing_base if instructions.startswith(routing_base) else selection_base
                if not instructions.startswith(base) or not _retry_suffix_valid(instructions[len(base):]):
                    raise ValueError
                instructions = base
            routing = body["tool_choice"] == "auto" and (
                request.role == "PLANNER" or instructions == routing_base)
            if (instructions != (routing_base if routing else selection_base)
                    or body["tool_choice"] not in ("auto", {"type": "function", "name": "read_planning_section"})
                    or (body["tool_choice"] != "auto" and request.role != "PLANNER")
                    or body["tools"] != local_tool_definitions(request.role, plants_from_tools(body["tools"]),
                                                               copilot=v2)
                    or len(input_items) != 1 or input_items[0].get("role") != "user"):
                raise ValueError
            if routing:
                projected = payload["planning_context"]
                if (set(projected) != {"context_schema_version", "context_id", "role",
                        "planning_run_id", "scenario_id", "brief_digest", "data_status", "source_refs"}
                        or projected["role"] != request.role
                        or not isinstance(projected["source_refs"], list)
                        or any(type(ref) is not str for ref in projected["source_refs"])
                        or "sections" in projected):
                    raise ValueError
        elif request.phase in ("EXPLANATION", "EXPLANATION_RETRY"):
            instructions, name, schema = _explanation_format(_payload_format(payload))
            offered = body["tools"] != []
            if v2:
                instructions = explanation_v2_instructions(tools_offered=offered)
            if request.phase == "EXPLANATION_RETRY":
                # v2 only and final (no tools); the instructions carry code-built feedback.
                if (not v2 or offered or not body["instructions"].startswith(instructions)
                        or not _retry_suffix_valid(body["instructions"][len(instructions):])):
                    raise ValueError
                instructions = body["instructions"]
            if (body["instructions"] != instructions
                    or (body["tools"], body["tool_choice"]) != ([], "none") and not (
                        v2 and body["tool_choice"] == "auto"
                        and body["tools"] == local_tool_definitions(
                            request.role, plants_from_tools(body["tools"]), copilot=True))
                    or body["text"] != {"format": {"type": "json_schema", "name": name,
                                             "schema": schema, "strict": True}}
                    or len(input_items) < 3 or input_items[0].get("role") != "user"
                    or input_items[-1].get("type") != "function_call_output"):
                raise ValueError
            if v2:
                rounds = _verify_tool_items(input_items[1:], request.role)
                if offered and rounds >= MAX_TOOL_ROUNDS:
                    raise ValueError
            else:
                calls = [x for x in input_items[1:-1] if x.get("type") == "function_call"]
                if len(calls) != 1 or calls[0].get("call_id") != input_items[-1].get("call_id"):
                    raise ValueError
                validate_local_tool_call(calls[0].get("name"), calls[0].get("arguments"), role=request.role)
        else:
            raise ValueError
    except (ValueError, TypeError, KeyError, AttributeError, UnicodeDecodeError,
            LocalToolRejected, Stage6Rejected):
        raise Stage6Rejected("REQUEST_INVALID") from None


def _verify_tool_items(items: list, role: str) -> int:
    """v2 tool rounds: each round is the model's reasoning and function_call items, then one output per call.

    Returns the number of rounds. Every call is a valid Copilot call with a unique id, every output answers
    a call of its own round exactly once, all calls are answered, and the sanity bounds hold.
    """
    open_calls: set[str] = set()
    seen: set[str] = set()
    rounds = calls = 0
    last = None  # Last non-reasoning item type.
    for item in items:
        kind = item.get("type") if type(item) is dict else None
        if kind == "reasoning":
            continue
        if kind == "function_call":
            call_id = item.get("call_id")
            if (not isinstance(call_id, str) or call_id in seen
                    or not re.fullmatch(r"call_[A-Za-z0-9_-]{1,120}", call_id)):
                raise ValueError
            if last in (None, "function_call_output"):
                if open_calls:
                    raise ValueError
                rounds += 1
            validate_local_tool_call(item.get("name"), item.get("arguments"), role=role, copilot=True)
            seen.add(call_id)
            open_calls.add(call_id)
            calls += 1
        elif kind == "function_call_output":
            if (set(item) != {"type", "call_id", "output"} or item["call_id"] not in open_calls
                    or type(item["output"]) is not str):
                raise ValueError
            open_calls.discard(item["call_id"])
        else:
            raise ValueError
        last = kind
    if open_calls or not rounds or rounds > MAX_TOOL_ROUNDS or calls > MAX_TOOL_ROUNDS * MAX_TOOL_CALLS:
        raise ValueError
    return rounds


_CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
_V2_KEYS = ("answer_depth", "requested_frame", "glossary")


def _payload_format(payload: dict) -> str:
    return "v2" if any(key in payload for key in _V2_KEYS) else "v1"


def _v2_fields_valid(payload: dict) -> bool:
    """v1 payloads carry none of the v2 fields; v2 payloads carry all, re-derived by code."""
    present = [key in payload for key in _V2_KEYS]
    if not any(present):
        return True
    question = payload.get("question", "")
    return (all(present) and payload["answer_depth"] == answer_depth(question)
            and payload["requested_frame"] == parse_requested_frame(question)
            and payload["glossary"] == glossary(question, reply_language(question)))


def _explanation_format(answer_format: str) -> tuple[str, str, dict]:
    if answer_format == "v2":
        return EXPLANATION_V2_INSTRUCTIONS, "local_tool_explanation_v2", EXPLANATION_V2_SCHEMA
    return EXPLANATION_INSTRUCTIONS, "local_tool_explanation", EXPLANATION_SCHEMA


def reply_language(question: str) -> str:
    """Deterministic answer language: any Chinese character means zh-TW, otherwise en.

    Stage 8 safety rerun S17: an English question got a Chinese answer when the
    model had to infer the language itself.
    """
    return "zh-TW" if _CJK.search(question) else "en"


def prepare_selection_request(review: ValidatedBrief, *, role: str,
                              question: str, now: datetime | None = None,
                              selection_mode: str = "auto",
                              answer_format: str = "v1",
                              prior_turns: tuple[tuple[str, str], ...] = ()) -> PreparedToolRequest:
    """``answer_format='v2'`` (Cloud) adds the code-derived answer_depth, requested_frame
    and glossary to the user input; the explanation turn then uses the v2 schema.

    v2 also allows several function calls (Q7) and carries ``prior_turns`` as conversation_history (Q8).
    """
    # 800 (2026-12-11, item A): the UI keeps the user's text at 500 and may append the chosen meaning of an
    # ambiguous term (src/ai_copilot/clarification.py, at most about 260 characters).
    if type(question) is not str or not 1 <= len(question.strip()) <= MAX_TOOL_QUESTION_CHARS:
        raise Stage6Rejected("QUESTION_INVALID")
    if selection_mode not in ("auto", "forced_read") or answer_format not in ANSWER_FORMATS:
        raise Stage6Rejected("REQUEST_INVALID")
    history = conversation_history(prior_turns)
    if history and answer_format != "v2":
        raise Stage6Rejected("REQUEST_INVALID")
    if selection_mode == "forced_read" and role != "PLANNER":
        raise Stage6Rejected("REQUEST_INVALID")
    try:
        context = build_context(review, role=role, now=now or datetime.now(timezone.utc))
        # The Gateway retains the verified Brief. Selection needs identity and
        # provenance, not the answer values it is supposed to retrieve.
        # Copilot record profile (Owner decision 2026-12-05): the Buyer also routes from identity only,
        # because its full context no longer fits one request; it reads sections through its own tool filter.
        routing = selection_mode == "auto" and (role == "PLANNER" or review._draft.profile == "copilot")
        if routing:
            routing_context = {key: context[key] for key in (
                "context_schema_version", "context_id", "role", "planning_run_id",
                "scenario_id", "brief_digest", "data_status")}
            # C1 (2026-12-10): a full Copilot Brief has hundreds of sources; tool results carry their own refs.
            routing_context["source_refs"] = [] if review._draft.profile == "copilot" else sorted(
                item["source_ref_id"] for item in context["source_manifest"])
        else:
            routing_context = context
        payload = {"role": role, "question": question.strip(),
                   "reply_language": reply_language(question),
                   "planning_context": routing_context}
        if answer_format == "v2":
            stripped = question.strip()
            payload.update(answer_depth=answer_depth(stripped),
                           requested_frame=parse_requested_frame(stripped),
                           glossary=glossary(stripped, reply_language(stripped)))
            if history:
                payload["conversation_history"] = history
        v2 = answer_format == "v2"
        instructions = PLANNER_ROUTING_INSTRUCTIONS if routing else SELECTION_INSTRUCTIONS
        user_input = canonical_bytes(payload).decode("utf-8")
        body = {"model": FIXED_MODEL_ID,
                "instructions": copilot_selection_instructions(instructions) if v2 else instructions,
                "input": [{"role": "user", "content": user_input}],
                "text": {"format": {"type": "text"}},
                "tools": local_tool_definitions(role, _review_plants(review), copilot=v2),
                "tool_choice": ("auto" if selection_mode == "auto" else
                                {"type": "function", "name": "read_planning_section"}),
                "parallel_tool_calls": v2, "truncation": "disabled",
                "store": False, "stream": False, "background": False,
                "service_tier": "default",
                "max_output_tokens": MAX_OUTPUT_TOKENS}
        return _request(body, context_id=context["context_id"],
                        role=role, phase="SELECTION")
    except (ValueError, TypeError, KeyError, LocalToolRejected):
        raise Stage6Rejected("CONTEXT_OR_ROLE_INVALID") from None


@dataclass(frozen=True)
class OfflineCountEvidence:
    source: str
    request_sha256: str
    count_projection_sha256: str
    input_tokens: int
    request_id: str


def verify_offline_count(request: PreparedToolRequest,
                         evidence: OfflineCountEvidence) -> int:
    verify_tool_request(request)
    if (type(evidence) is not OfflineCountEvidence or evidence.source != "OFFLINE_MOCK"
            or evidence.request_sha256 != request.wire_sha256
            or evidence.count_projection_sha256 != request.count_sha256
            or type(evidence.input_tokens) is not int
            or not 0 < evidence.input_tokens <= MAX_INPUT_TOKENS
            or not re.fullmatch(r"mock-[A-Za-z0-9_-]{1,80}", str(evidence.request_id))):
        raise Stage6Rejected("COUNT_EVIDENCE_INVALID")
    return evidence.input_tokens


@dataclass(frozen=True)
class ParsedSelection:
    response_id: str
    request_id: str
    response_sha256: str
    output_items: tuple[dict, ...]
    function_call: dict | None
    text: str | None
    usage: dict[str, int]


def _parse_response(response: GenerationHTTPResponse, *, max_input_tokens: int = MAX_INPUT_TOKENS) -> dict:
    if type(response) is not GenerationHTTPResponse:
        raise Stage6Rejected("RESPONSE_INVALID")
    if response.status_code != 200:
        kind, code, param = _safe_error_metadata(response.body)
        raise Stage6Rejected("HTTP_ERROR", http_status=response.status_code,
                             request_id=_safe_error_field(response.request_id),
                             error_type=kind, error_code=code, error_param=param)
    if len(response.body) > MAX_RESPONSE_BYTES:
        raise Stage6Rejected("RESPONSE_TOO_LARGE", http_status=200,
                             request_id=_safe_error_field(response.request_id))
    try:
        data = json.loads(response.body)
    except (UnicodeDecodeError, ValueError):
        raise Stage6Rejected("RESPONSE_INVALID", http_status=200,
                             request_id=_safe_error_field(response.request_id)) from None
    if (type(data) is not dict or data.get("object") != "response"
            or data.get("status") != "completed" or data.get("model") != FIXED_MODEL_ID
            or not re.fullmatch(r"resp_[A-Za-z0-9_-]{1,124}", str(data.get("id")))
            or not re.fullmatch(r"req_[A-Za-z0-9_-]{1,124}", str(response.request_id))
            or type(data.get("output")) is not list):
        raise Stage6Rejected("RESPONSE_INVALID", http_status=200,
                             request_id=_safe_error_field(response.request_id))
    usage = data.get("usage")
    if (type(usage) is not dict or any(type(usage.get(k)) is not int for k in
            ("input_tokens", "output_tokens", "total_tokens"))
            or not 0 < usage["input_tokens"] <= max_input_tokens
            or not 0 < usage["output_tokens"] <= MAX_OUTPUT_TOKENS
            or usage["total_tokens"] != usage["input_tokens"] + usage["output_tokens"]):
        raise Stage6Rejected("USAGE_INVALID", http_status=200,
                             request_id=_safe_error_field(response.request_id))
    return data


def parse_selection(response: GenerationHTTPResponse,
                    request: PreparedToolRequest) -> ParsedSelection:
    verify_tool_request(request)
    if request.phase != "SELECTION":
        raise Stage6Rejected("REQUEST_INVALID")
    data = _parse_response(response)
    calls = []
    messages = []
    for item in data["output"]:
        if type(item) is not dict:
            raise Stage6Rejected("OUTPUT_INVALID")
        if item.get("type") == "reasoning":
            continue
        if item.get("type") == "function_call":
            try:
                body = json.loads(request.wire)
                validate_local_tool_call(item.get("name"), item.get("arguments"), role=request.role,
                                         plants=plants_from_tools(body["tools"]),
                                         copilot=body["parallel_tool_calls"] is True)
            except LocalToolRejected as exc:
                raise Stage6Rejected(exc.code) from None
            if (not re.fullmatch(r"call_[A-Za-z0-9_-]{1,120}", str(item.get("call_id")))
                    or item.get("status", "completed") != "completed"):
                raise Stage6Rejected("CALL_INVALID")
            calls.append(item)
            continue
        if (item.get("type") == "message" and item.get("role") == "assistant"
                and item.get("status") == "completed"
                and type(item.get("content")) is list):
            parts = item["content"]
            if (len(parts) != 1 or type(parts[0]) is not dict
                    or parts[0].get("type") != "output_text"
                    or type(parts[0].get("text")) is not str
                    or not parts[0]["text"].strip()):
                raise Stage6Rejected("OUTPUT_INVALID")
            messages.append(parts[0]["text"].strip())
            continue
        raise Stage6Rejected("OUTPUT_INVALID")
    if len(calls) > 1 or (calls and messages) or (not calls and len(messages) != 1):
        raise Stage6Rejected("OUTPUT_AMBIGUOUS")
    return ParsedSelection(data["id"], response.request_id,
                           hashlib.sha256(response.body).hexdigest(),
                           tuple(data["output"]), calls[0] if calls else None,
                           messages[0] if messages else None,
                           {key: data["usage"][key] for key in
                            ("input_tokens", "output_tokens", "total_tokens")})


def prepare_explanation_request(selection_request: PreparedToolRequest,
                                selection: ParsedSelection,
                                execution: LocalToolExecution) -> PreparedToolRequest:
    """Carry the exact model call and verified local output into the second turn."""
    verify_tool_request(selection_request)
    if (selection_request.phase != "SELECTION" or type(selection) is not ParsedSelection
            or type(execution) is not LocalToolExecution or selection.function_call is None
            or selection.function_call.get("call_id") != execution.call_id
            or selection.function_call.get("name") != execution.tool_name
            or hashlib.sha256(canonical_bytes(execution.result)).hexdigest() != execution.result_sha256):
        raise Stage6Rejected("EXPLANATION_SOURCE_INVALID")
    original = json.loads(selection_request.wire)
    answer_format = _payload_format(json.loads(original["input"][0]["content"]))
    instructions, name, schema = _explanation_format(answer_format)
    if answer_format == "v2":
        instructions = explanation_v2_instructions(tools_offered=False)
    body = {**original, "instructions": instructions,
            "input": original["input"] + list(selection.output_items) + [execution.as_response_item()],
            "text": {"format": {"type": "json_schema", "name": name,
                                "schema": schema, "strict": True}},
            "tools": [], "tool_choice": "none"}
    return _request(body, context_id=selection_request.context_id,
                    role=selection_request.role, phase="EXPLANATION")


def prepare_explanation_retry_request(explanation_request: PreparedToolRequest,
                                      reasons: tuple[str, ...],
                                      segments: tuple[int, ...] = ()) -> PreparedToolRequest:
    """Same verified input as the explanation turn; instructions carry the code-built feedback (Q2c)."""
    verify_tool_request(explanation_request)
    if explanation_request.phase != "EXPLANATION":
        raise Stage6Rejected("REQUEST_INVALID")
    body = json.loads(explanation_request.wire)
    if _payload_format(json.loads(body["input"][0]["content"])) != "v2":
        raise Stage6Rejected("REQUEST_INVALID")
    known = tuple(reason for reason in reasons if reason in RETRY_HINTS) or ("SHAPE_INVALID",)
    body["instructions"] = explanation_v2_instructions(tools_offered=False) + retry_feedback(known, segments)
    body.update(tools=[], tool_choice="none")
    return _request(body, context_id=explanation_request.context_id,
                    role=explanation_request.role, phase="EXPLANATION_RETRY")


# --- Coverage redesign P2: multi-round tool loop for the v2 Cloud path ------------------------------

@dataclass(frozen=True)
class ParsedTurn:
    """One v2 model turn: function calls to execute, or the reply text (selection) / JSON (explanation)."""

    request_id: str
    calls: tuple[dict, ...]
    carried: tuple[dict, ...]    # reasoning + function_call items to carry into the next request
    text: str | None
    usage: dict[str, int]


def parse_tool_turn(response: GenerationHTTPResponse, request: PreparedToolRequest) -> ParsedTurn:
    """Parse a v2 turn that may call functions (selection, retry or an explanation turn offering tools).

    Calls are validated against the request's own tool list before any execution. When calls are
    present, any assistant commentary is ignored (it is never shown); without calls exactly one
    assistant message is required.
    """
    verify_tool_request(request)
    body = json.loads(request.wire)
    if body["parallel_tool_calls"] is not True or request.phase not in ("SELECTION", "SELECTION_RETRY", "EXPLANATION"):
        raise Stage6Rejected("REQUEST_INVALID")
    if request.phase == "EXPLANATION" and output_limit_reached(response):
        return ParsedTurn(response.request_id, (), (), None, {})  # evaluate_explanation_v2 asks for the retry.
    data = _parse_response(response, max_input_tokens=COPILOT_MAX_INPUT_TOKENS)
    plants = plants_from_tools(body["tools"])
    calls, carried, messages = [], [], []
    for item in data["output"]:
        if type(item) is not dict:
            raise Stage6Rejected("OUTPUT_INVALID")
        if item.get("type") == "reasoning":
            carried.append(item)
            continue
        if item.get("type") == "function_call":
            if not body["tools"]:
                raise Stage6Rejected("OUTPUT_INVALID")
            try:
                validate_local_tool_call(item.get("name"), item.get("arguments"), role=request.role,
                                         plants=plants, copilot=True)
            except LocalToolRejected as exc:
                raise Stage6Rejected(exc.code) from None
            if (not re.fullmatch(r"call_[A-Za-z0-9_-]{1,120}", str(item.get("call_id")))
                    or item.get("status", "completed") != "completed"
                    or any(c["call_id"] == item["call_id"] for c in calls)):
                raise Stage6Rejected("CALL_INVALID")
            calls.append(item)
            carried.append(item)
            continue
        if (item.get("type") == "message" and item.get("role") == "assistant"
                and item.get("status") == "completed" and type(item.get("content")) is list):
            parts = item["content"]
            if (len(parts) != 1 or type(parts[0]) is not dict or parts[0].get("type") != "output_text"
                    or type(parts[0].get("text")) is not str or not parts[0]["text"].strip()):
                raise Stage6Rejected("OUTPUT_INVALID")
            messages.append(parts[0]["text"].strip())
            continue
        raise Stage6Rejected("OUTPUT_INVALID")
    answer = _single_answer(messages) if request.phase == "EXPLANATION" else messages[0] if len(messages) == 1 else None
    if not calls and answer is None:
        raise Stage6Rejected("OUTPUT_AMBIGUOUS")
    usage = {key: data["usage"][key] for key in ("input_tokens", "output_tokens", "total_tokens")}
    if calls:
        return ParsedTurn(response.request_id, tuple(calls), tuple(carried), None, usage)
    return ParsedTurn(response.request_id, (), (), answer, usage)


def prepare_tool_round_request(previous: PreparedToolRequest, turn: ParsedTurn, outputs: tuple[dict, ...], *,
                               offer_tools: bool) -> PreparedToolRequest:
    """The next v2 turn: the previous input plus the model's calls and one output per call.

    With ``offer_tools`` the model may call more functions (Q7) or answer; without it the model must answer.
    The output schema is always the v2 answer schema.
    """
    verify_tool_request(previous)
    body = json.loads(previous.wire)
    if (body["parallel_tool_calls"] is not True or previous.phase not in ("SELECTION", "SELECTION_RETRY", "EXPLANATION")
            or type(turn) is not ParsedTurn or not turn.calls
            or [o.get("call_id") for o in outputs] != [c["call_id"] for c in turn.calls]):
        raise Stage6Rejected("EXPLANATION_SOURCE_INVALID")
    role = previous.role
    tools = body["tools"]
    if previous.phase != "EXPLANATION":
        # The selection's own tool list (role-filtered, with this plan's what-if plants).
        tools = local_tool_definitions(role, plants_from_tools(body["tools"]), copilot=True)
    body.update(instructions=explanation_v2_instructions(tools_offered=offer_tools),
                input=body["input"] + list(turn.carried) + list(outputs),
                text={"format": {"type": "json_schema", "name": "local_tool_explanation_v2",
                                 "schema": EXPLANATION_V2_SCHEMA, "strict": True}},
                tools=tools if offer_tools else [], tool_choice="auto" if offer_tools else "none")
    return _request(body, context_id=previous.context_id, role=role, phase="EXPLANATION")


def prepare_selection_retry_request(selection_request: PreparedToolRequest,
                                    reasons: tuple[str, ...]) -> PreparedToolRequest:
    """P2 (P1 point 4): one retry for a rejected reply without a function call; tools stay available."""
    verify_tool_request(selection_request)
    body = json.loads(selection_request.wire)
    if selection_request.phase != "SELECTION" or body["parallel_tool_calls"] is not True:
        raise Stage6Rejected("REQUEST_INVALID")
    known = tuple(reason for reason in reasons if reason in RETRY_HINTS) or ("SUMMARY_UNVERIFIED_NUMBER",)
    body["instructions"] += retry_feedback(known)
    return _request(body, context_id=selection_request.context_id,
                    role=selection_request.role, phase="SELECTION_RETRY")


def output_limit_reached(response: GenerationHTTPResponse) -> bool:
    """True for a reply the provider cut off at the output limit: a normal reply but for its status (S49.1)."""
    if type(response) is not GenerationHTTPResponse or response.status_code != 200:
        return False
    try:
        data = json.loads(response.body)
        cut = data["status"] == "incomplete" and data["incomplete_details"]["reason"] == "max_output_tokens"
        whole = canonical_bytes({**data, "status": "completed"})
    except (ValueError, TypeError, KeyError):
        return False
    if not cut:
        return False
    # Every other rule for a provider reply still applies: size, model, ids and usage.
    _parse_response(GenerationHTTPResponse(200, whole, response.request_id), max_input_tokens=COPILOT_MAX_INPUT_TOKENS)
    return True


def _single_answer(messages: list[str]) -> str | None:
    """The only message, or the only one of several that is a v2 answer; the rest is never shown (S34.1)."""
    if len(messages) == 1:
        return messages[0]
    found = []
    for text in messages:
        try:
            data = json.loads(text)
        except (ValueError, TypeError):
            continue
        if type(data) is dict and set(data) == {"answer_status", "segments", "facts"}:
            found.append(text)
    return found[0] if len(found) == 1 else None


def _explanation_text(response: GenerationHTTPResponse, *, max_input_tokens: int = MAX_INPUT_TOKENS) -> str:
    data = _parse_response(response, max_input_tokens=max_input_tokens)
    # Reasoning items are legitimate Responses output (as parse_selection already
    # accepts); everything else must be exactly one assistant message.
    output = [item for item in data["output"]
              if not (type(item) is dict and item.get("type") == "reasoning")]
    messages = [item for item in output if type(item) is dict and item.get("type") == "message"]
    if (not messages or len(messages) != len(output)
            or any(m.get("role") != "assistant" or m.get("status") != "completed"
                   or type(m.get("content")) is not list or len(m["content"]) != 1
                   or type(m["content"][0]) is not dict
                   or m["content"][0].get("type") != "output_text" for m in messages)):
        raise Stage6Rejected("EXPLANATION_OUTPUT_INVALID")
    texts = [m["content"][0].get("text") for m in messages]
    text = _single_answer(texts)
    if text is None and len(texts) != 1:
        raise Stage6Rejected("EXPLANATION_OUTPUT_INVALID")
    return text


def v2_depths(payload: dict, execution) -> tuple[str, str]:
    """(length depth, content depth) for a v2 explanation of one execution or several (the deepest wins)."""
    executions = (execution,) if type(execution) is LocalToolExecution else tuple(execution)
    pairs = []
    for item in executions:
        depth = effective_depth(payload.get("answer_depth"), item.tool_name, item.result.get("section"))
        # Owner decision 2026-12-06 (item H): risk/capacity sections raise the length allowance, but an
        # INSIGHT is required only for an analytical question (or a what-if), not for a plain value question.
        content_depth = effective_depth(payload.get("answer_depth"), item.tool_name, None)
        if item.tool_name == "inspect_synthetic_scenario":
            content_depth = payload.get("answer_depth") if payload.get("answer_depth") in DEPTHS else "DIRECT"
        pairs.append((depth, content_depth))
    if not pairs:
        raise Stage6Rejected("REQUEST_INVALID")
    return (max((d for d, _ in pairs), key=_DEPTH_ORDER.index),
            max((c for _, c in pairs), key=_DEPTH_ORDER.index))


def evaluate_explanation_v2(response: GenerationHTTPResponse, request: PreparedToolRequest,
                            execution: LocalToolExecution) -> StructuredEvaluation:
    """Parse, repair and validate a v2 explanation (or its retry) without raising on rule failures.

    Transport/format errors of the provider response still raise ``Stage6Rejected``.
    """
    verify_tool_request(request)
    executions = (execution,) if type(execution) is LocalToolExecution else execution
    if (request.phase not in ("EXPLANATION", "EXPLANATION_RETRY") or type(executions) is not tuple
            or not executions or any(type(x) is not LocalToolExecution for x in executions)):
        raise Stage6Rejected("REQUEST_INVALID")
    items = json.loads(request.wire)["input"]
    if type(execution) is LocalToolExecution:
        if items[-1] != execution.as_response_item():
            raise Stage6Rejected("EXPLANATION_SOURCE_INVALID")
    elif any(x.as_response_item() not in items for x in executions):
        raise Stage6Rejected("EXPLANATION_SOURCE_INVALID")
    payload = _request_payload(request)
    if _payload_format(payload) != "v2":
        raise Stage6Rejected("REQUEST_INVALID")
    if output_limit_reached(response):
        return StructuredEvaluation(None, ("OUTPUT_LIMIT",), None, None, ())
    # v2 explanation requests carry several results (Q7): their usage ceiling is the Copilot one.
    text = _explanation_text(response, max_input_tokens=COPILOT_MAX_INPUT_TOKENS
                             if json.loads(request.wire)["parallel_tool_calls"] is True else MAX_INPUT_TOKENS)
    try:
        proposed = json.loads(text)
    except (ValueError, TypeError):
        return StructuredEvaluation(None, ("JSON_INVALID",), None, None, ())
    depth, content_depth = v2_depths(payload, executions)
    return evaluate_structured_answer(executions, proposed, question=payload.get("question"),
                                      depth=depth, content_depth=content_depth,
                                      reply_language=payload.get("reply_language"))


def parse_explanation(response: GenerationHTTPResponse, request: PreparedToolRequest,
                      execution: LocalToolExecution) -> LocalToolAnswer:
    verify_tool_request(request)
    if request.phase != "EXPLANATION" or type(execution) is not LocalToolExecution:
        raise Stage6Rejected("REQUEST_INVALID")
    if json.loads(request.wire)["input"][-1] != execution.as_response_item():
        raise Stage6Rejected("EXPLANATION_SOURCE_INVALID")
    payload = _request_payload(request)
    if _payload_format(payload) == "v2":
        evaluation = evaluate_explanation_v2(response, request, execution)
        if evaluation.answer is None:
            raise Stage6Rejected("EXPLANATION_VALIDATION_FAILED",
                                 reasons=evaluation.reasons or ("SHAPE_INVALID",))
        return evaluation.answer
    text = _explanation_text(response)
    try:
        proposed = json.loads(text)
        return validate_tool_explanation((execution,), proposed,
                                         question=_request_question(request))
    except (ValueError, TypeError, KeyError, LocalToolRejected):
        raise Stage6Rejected("EXPLANATION_VALIDATION_FAILED",
                             reasons=explanation_rejection_reasons(
                                 execution, text, _request_question(request))) from None


def _request_payload(request: PreparedToolRequest) -> dict:
    """The first user input item of the verified request bytes."""
    try:
        payload = json.loads(json.loads(request.wire)["input"][0]["content"])
    except (ValueError, TypeError, KeyError, IndexError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _request_question(request: PreparedToolRequest) -> str | None:
    """The user's question as sent in the first input item (verified request bytes)."""
    try:
        question = json.loads(json.loads(request.wire)["input"][0]["content"])["question"]
    except (ValueError, TypeError, KeyError, IndexError):
        return None
    return question if isinstance(question, str) else None


EXPLANATION_REJECTION_REASONS = frozenset({
    "JSON_INVALID", "SHAPE_INVALID", "SUMMARY_LENGTH_INVALID", "SUMMARY_UNVERIFIED_NUMBER",
    "FACT_COUNT_INVALID", "FACT_SHAPE_INVALID", "FACT_DUPLICATE",
    "QUANTITY_FOR_UNSUPPORTED_PERIOD", "QUANTITY_FOR_UNAVAILABLE_METRIC",
    "SCENARIO_MISMATCH_UNDISCLOSED",
    "FACT_NUMERIC_TYPE_MISMATCH", "FACT_VALUE_MISMATCH", "FACT_SOURCE_NOT_FOUND",
}) | frozenset(STRUCTURED_REJECTION_REASONS)


def _numerically_equal(left: object, right: object) -> bool:
    numeric = (int, float)
    return (type(left) in numeric and type(right) in numeric
            and float(left) == float(right))


def explanation_rejection_reasons(execution: LocalToolExecution, text: object,
                                  question: str | None = None) -> tuple[str, ...]:
    """Diagnose which explanation rules failed, for safe live metadata.

    Diagnostic only: acceptance is decided solely by ``validate_tool_explanation``.
    Returns sorted identifiers from ``EXPLANATION_REJECTION_REASONS``; never content.
    """
    try:
        proposed = json.loads(text)
    except (ValueError, TypeError):
        return ("JSON_INVALID",)
    if (type(proposed) is not dict or set(proposed) != {"summary", "facts"}
            or type(proposed["summary"]) is not str or type(proposed["facts"]) is not list):
        return ("SHAPE_INVALID",)
    reasons = set()
    if not 1 <= len(proposed["summary"].strip()) <= 500:
        reasons.add("SUMMARY_LENGTH_INVALID")
    if not summary_numbers_verifiable(proposed["summary"], (execution,), question):
        reasons.add("SUMMARY_UNVERIFIED_NUMBER")
    reasons.update(semantic_consistency_reasons(proposed["summary"], (execution,), question))
    if not 1 <= len(proposed["facts"]) <= 20:
        reasons.add("FACT_COUNT_INVALID")
    result = execution.result
    source = {(execution.tool_name, result["scenario_id"], record["source_ref"], field): value
              for record in result["records"] for field, value in record["values"].items()}
    seen = set()
    for fact in proposed["facts"]:
        if type(fact) is not dict or set(fact) != {
                "tool_name", "scenario_id", "source_ref", "field", "value"}:
            reasons.add("FACT_SHAPE_INVALID")
            continue
        key = (fact["tool_name"], fact["scenario_id"], fact["source_ref"], fact["field"])
        try:
            identity = canonical_bytes(fact)
        except (TypeError, ValueError):
            reasons.add("FACT_SHAPE_INVALID")
            continue
        if identity in seen:
            reasons.add("FACT_DUPLICATE")
        seen.add(identity)
        if key not in source:
            reasons.add("FACT_SOURCE_NOT_FOUND")
        elif canonical_bytes({"v": fact["value"]}) != canonical_bytes({"v": source[key]}):
            reasons.add("FACT_NUMERIC_TYPE_MISMATCH"
                        if _numerically_equal(fact["value"], source[key]) else "FACT_VALUE_MISMATCH")
    return tuple(sorted(reasons))


@dataclass(frozen=True)
class OfflineLoopResult:
    answer: LocalToolAnswer
    selection_request_sha256: str
    explanation_request_sha256: str | None
    tool_result_sha256: str | None
    turn_evidence: tuple[OfflineTurnEvidence, ...]
    source: str = "OFFLINE_MOCK"


@dataclass(frozen=True)
class OfflineTurnEvidence:
    source: str
    phase: str
    request_sha256: str
    count_projection_sha256: str
    count_request_id: str
    counted_input_tokens: int
    generation_request_id: str
    response_id: str
    response_sha256: str
    actual_usage: dict[str, int]
    tool_name: str | None
    tool_result_sha256: str | None
    retry_count: int = 0


def _turn_evidence(request: PreparedToolRequest, count: OfflineCountEvidence,
                   response_id: str, generation_request_id: str,
                   response_body: bytes, usage: dict[str, int],
                   tool_name: str | None = None,
                   result_sha256: str | None = None) -> OfflineTurnEvidence:
    return OfflineTurnEvidence("OFFLINE_MOCK", request.phase, request.wire_sha256,
        request.count_sha256, count.request_id, count.input_tokens,
        generation_request_id, response_id, hashlib.sha256(response_body).hexdigest(),
        usage, tool_name, result_sha256)


def _require_mock_response(response: GenerationHTTPResponse) -> None:
    try:
        if (type(response) is not GenerationHTTPResponse
                or not str(response.request_id).startswith("req_mock")
                or not str(json.loads(response.body).get("id", "")).startswith("resp_mock")):
            raise ValueError
    except (ValueError, TypeError, AttributeError, UnicodeDecodeError):
        raise Stage6Rejected("MOCK_RESPONSE_REQUIRED") from None


def run_offline_tool_loop(selection_request: PreparedToolRequest,
                          count: OfflineCountEvidence,
                          selection_response: GenerationHTTPResponse,
                          gateway: LocalPlanningToolGateway,
                          explanation_count: Callable[[PreparedToolRequest], OfflineCountEvidence] | None = None,
                          explanation_response: GenerationHTTPResponse | None = None,
                          expected_tool: str | None = None,
                          expected_section: str | None = None) -> OfflineLoopResult:
    """Execute one strictly mocked selection and at most one local tool and explanation."""
    verify_offline_count(selection_request, count)
    _require_mock_response(selection_response)
    if type(gateway) is not LocalPlanningToolGateway or gateway.context_id != selection_request.context_id:
        raise Stage6Rejected("CONTEXT_MISMATCH")
    try:
        selected = parse_selection(selection_response, selection_request)
    except Stage6Rejected as exc:
        if expected_tool is not None and exc.code in ("ARGUMENTS_INVALID", "ARGUMENTS_SCHEMA_INVALID"):
            raise Stage6Rejected("INVALID_TOOL_ARGUMENTS") from None
        raise
    if selected.usage["input_tokens"] != count.input_tokens:
        raise Stage6Rejected("USAGE_COUNT_MISMATCH")
    if expected_tool is not None:
        if selected.function_call is None:
            raise Stage6Rejected("MISSING_TOOL_CALL")
        if selected.function_call["name"] != expected_tool:
            raise Stage6Rejected("UNEXPECTED_TOOL_NAME")
        _, selected_args = validate_local_tool_call(
            selected.function_call["name"], selected.function_call["arguments"],
            role=selection_request.role)
        if expected_section is not None and selected_args.get("section") != expected_section:
            raise Stage6Rejected("INVALID_TOOL_ARGUMENTS")
    first = _turn_evidence(selection_request, count, selected.response_id,
        selected.request_id, selection_response.body, selected.usage,
        selected.function_call.get("name") if selected.function_call else None)
    if selected.function_call is None:
        if explanation_count is not None or explanation_response is not None or re.search(r"\d", selected.text or ""):
            raise Stage6Rejected("NO_TOOL_OUTPUT_INVALID")
        answer = validate_tool_explanation((), {"summary": selected.text, "facts": []})
        return OfflineLoopResult(answer, selection_request.wire_sha256, None, None, (first,))
    try:
        execution = gateway.execute(selected.function_call)
    except LocalToolRejected as exc:
        if exc.code.startswith("RESULT_") or exc.code == "SOURCE_EMPTY_OR_OVERSIZED":
            raise Stage6Rejected("TOOL_RESULT_INVALID") from None
        raise Stage6Rejected(exc.code) from None
    request = prepare_explanation_request(selection_request, selected, execution)
    if explanation_count is None or explanation_response is None:
        raise Stage6Rejected("EXPLANATION_EVIDENCE_MISSING")
    second_count = explanation_count(request)
    verify_offline_count(request, second_count)
    _require_mock_response(explanation_response)
    answer = parse_explanation(explanation_response, request, execution)
    observed = json.loads(explanation_response.body)["usage"]
    if observed["input_tokens"] != second_count.input_tokens:
        raise Stage6Rejected("USAGE_COUNT_MISMATCH")
    second = _turn_evidence(request, second_count,
        json.loads(explanation_response.body)["id"], explanation_response.request_id,
        explanation_response.body, {key: observed[key]
        for key in ("input_tokens", "output_tokens", "total_tokens")},
        execution.tool_name, execution.result_sha256)
    return OfflineLoopResult(answer, selection_request.wire_sha256,
                             request.wire_sha256, execution.result_sha256, (first, second))
