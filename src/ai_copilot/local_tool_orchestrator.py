"""Offline mock AI-to-Tool orchestration; never calls a real provider."""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
import json
import re

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, SCENARIOS, validate_local_tool_call,
)
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution
from src.synthetic_context import SyntheticContext, SyntheticHarness


@dataclass(frozen=True)
class LocalToolAnswer:
    summary: str
    executions: tuple[LocalToolExecution, ...]
    facts: tuple[dict, ...]


class ScriptedOfflineFunctionProvider:
    """Test-only selector that returns Responses-style output items, never executes."""

    def __init__(self, output_items: tuple[dict, ...], *,
                 explanation: dict | None = None) -> None:
        if type(output_items) is not tuple or (explanation is not None and type(explanation) is not dict):
            raise LocalToolRejected("MOCK_PROVIDER_INVALID")
        self._items = output_items
        self._explanation = deepcopy(explanation)
        self.calls = 0

    def select(self, question: str) -> tuple[dict, ...]:
        if self.calls:
            raise LocalToolRejected("MOCK_RETRY_FORBIDDEN")
        self.calls += 1
        return self._items

    def explain(self) -> dict | None:
        return deepcopy(self._explanation)


class LocalToolOrchestrator:
    """Bind a scripted offline selection to a read-only local gateway."""

    def __init__(self, gateway: LocalPlanningToolGateway,
                 provider: ScriptedOfflineFunctionProvider) -> None:
        if (type(gateway) is not LocalPlanningToolGateway
                or type(provider) is not ScriptedOfflineFunctionProvider):
            raise LocalToolRejected("ORCHESTRATOR_INVALID")
        self._gateway = gateway
        self._provider = provider

    def run(self, question: str) -> LocalToolAnswer:
        if type(question) is not str or not 1 <= len(question.strip()) <= 500:
            raise LocalToolRejected("QUESTION_INVALID")
        output = self._provider.select(question)
        if len(output) > 2:
            raise LocalToolRejected("TOO_MANY_TOOL_CALLS")
        executions = []
        seen = set()
        for item in output:
            if type(item) is not dict or item.get("call_id") in seen:
                raise LocalToolRejected("CALL_INVALID")
            seen.add(item.get("call_id"))
            executions.append(self._gateway.execute(item))
        return validate_tool_explanation(tuple(executions), self._provider.explain())


_NUMBER_TOKEN = re.compile(r"[A-Za-z0-9._%/-]*[0-9][A-Za-z0-9._%/-]*")


def _number_tokens(text: str) -> set[str]:
    """ASCII tokens that contain a digit, without surrounding sentence punctuation."""
    return {token.strip(".-/") for token in _NUMBER_TOKEN.findall(text)} - {""}


def verifiable_number_tokens(executions: tuple[LocalToolExecution, ...],
                             question: str | None = None) -> set[str]:
    """Digit-bearing tokens a summary may use (Owner decision 2026-12-01, option B).

    Allowed: tokens that appear verbatim in the verified tool result (string values
    such as identifiers and dates, numeric values in their exact JSON form or the
    integer form of an integer-valued float, source references, scenario IDs,
    what-if inputs) and tokens the user wrote in the question. Rounded or
    converted numbers are not allowed.
    """
    allowed: set[str] = set()
    for execution in executions:
        result = execution.result
        texts = [execution.tool_name, str(result.get("scenario_id", ""))]
        values = [v for record in result["records"] for v in record["values"].values()]
        texts += [record["source_ref"] for record in result["records"]]
        inputs = result.get("simulation_inputs")
        if isinstance(inputs, dict):
            values += list(inputs.values())
        for value in values:
            if isinstance(value, str):
                texts.append(value)
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                allowed.add(json.dumps(value))
                if float(value).is_integer():
                    allowed.add(str(int(value)))
        for text in texts:
            allowed |= _number_tokens(text)
    if isinstance(question, str):
        allowed |= _number_tokens(question)
    return allowed


# --- Spelled-out numbers (S10 fix, 2026-12-02) ------------------------------------
_EN_SMALL = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_EN_TENS = {w: 10 * i for i, w in enumerate(
    "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
_EN_SCALES = {"hundred": 100, "thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}
_EN_SPECIAL = {"dozen": 12.0, "half": 0.5}
_EN_WORD = re.compile(r"[A-Za-z]+")
_ZH_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "兩": 2, "两": 2, "三": 3, "四": 4, "五": 5,
              "六": 6, "七": 7, "八": 8, "九": 9}
_ZH_UNITS = {"十": 10, "百": 100, "千": 1_000, "萬": 10_000, "万": 10_000, "億": 10**8, "亿": 10**8}
_ZH_NUMBER = re.compile(r"(百分之)?([零〇一二兩两三四五六七八九十百千萬万億亿]+)(點[零〇一二三四五六七八九]+)?")
# Common words that contain numeral characters but are not quantities.
_ZH_NON_NUMERIC = ("一些", "一致", "一般", "一併", "一并", "一起", "一定", "一直", "統一", "统一", "唯一",
                   "一旦", "一律", "一同", "一樣", "一样", "進一步", "进一步", "一方面", "同一", "一部分",
                   "一邊", "一边", "兩者", "两者", "十分", "萬一", "万一", "千萬", "千万", "一時", "一时",
                   "一切", "不一", "逐一", "一下", "一點", "一点", "一環", "一环", "一項或多項")


def _zh_value(digits: str) -> float | None:
    total, section, current = 0, 0, 0
    for char in digits:
        if char in _ZH_DIGITS:
            current = _ZH_DIGITS[char]
        elif char in ("萬", "万", "億", "亿"):
            section = (section + current) * _ZH_UNITS[char]
            total, section, current = total + section, 0, 0
        elif char in _ZH_UNITS:
            section += (current or 1) * _ZH_UNITS[char]
            current = 0
        else:
            return None
    return float(total + section + current)


def _spelled_numbers(text: str) -> list[float]:
    """Values of spelled-out English/Chinese numbers (ordinals and idioms excluded).

    A bare 'one' / '一' (article-like count) is not returned.
    """
    values: list[float] = []
    words = [w.lower() for w in _EN_WORD.findall(text)]
    i = 0
    while i < len(words):
        word = words[i]
        if word in _EN_SPECIAL:
            values.append(_EN_SPECIAL[word])
            i += 1
            continue
        if word in _EN_SMALL or word in _EN_TENS:
            total, current, length = 0, 0, 0
            while i < len(words) and (words[i] in _EN_SMALL or words[i] in _EN_TENS
                                      or words[i] in _EN_SCALES or (words[i] == "and" and length)):
                w = words[i]
                if w in _EN_SMALL:
                    current += _EN_SMALL[w]
                elif w in _EN_TENS:
                    current += _EN_TENS[w]
                elif w in _EN_SCALES:
                    current = max(current, 1) * _EN_SCALES[w]
                    if _EN_SCALES[w] >= 1_000:
                        total, current = total + current, 0
                length += 1
                i += 1
            value = float(total + current)
            if not (length == 1 and value == 1.0):
                values.append(value)
            continue
        i += 1
    cleaned = text
    for idiom in _ZH_NON_NUMERIC:
        cleaned = cleaned.replace(idiom, " ")
    for match in _ZH_NUMBER.finditer(cleaned):
        start = match.start()
        if start > 0 and cleaned[start - 1] == "第":
            continue  # Ordinal (第一筆).
        value = _zh_value(match.group(2))
        if value is None:
            continue
        if match.group(3):
            decimals = "".join(str(_ZH_DIGITS[c]) for c in match.group(3)[1:])
            value = float(f"{int(value)}.{decimals}")
        if match.group(2) == "一" and not match.group(1) and not match.group(3):
            continue  # Article-like '一' (一項產品).
        values.append(value)
    if "一半" in text or "半數" in text:
        values.append(0.5)
    return values


def _numeric_values(executions: tuple[LocalToolExecution, ...], question: str | None) -> list[float]:
    values: list[float] = []
    for execution in executions:
        result = execution.result
        raw = [v for record in result["records"] for v in record["values"].values()]
        inputs = result.get("simulation_inputs")
        if isinstance(inputs, dict):
            raw += list(inputs.values())
        values += [float(v) for v in raw if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if isinstance(question, str):
        for token in _number_tokens(question):
            try:
                values.append(float(token.rstrip("%")))
            except ValueError:
                pass
        values += _spelled_numbers(question)
    return values


# --- Verified percentage form (Owner decision 2026-12-02) ---------------------------
# Only ratio-type values may be restated as a percentage; quantities (backlog,
# workload, units) may not, so "Backlog 6" can never become "600%".
_RATIO_FIELD = re.compile(r"(_Rate|Utilization|_Multiplier|_multiplier)$")
_PERCENT_TOKEN = re.compile(r"([0-9]{1,4})(?:\.([0-9]{1,2}))?%")  # ASCII digits only


def _ratio_values(executions: tuple[LocalToolExecution, ...]) -> list[float]:
    """Numeric values of ratio-type fields and what-if multipliers in the verified result."""
    values: list[float] = []
    for execution in executions:
        result = execution.result
        items = [(k, v) for record in result["records"] for k, v in record["values"].items()]
        inputs = result.get("simulation_inputs")
        if isinstance(inputs, dict):
            items += list(inputs.items())
        values += [float(v) for k, v in items if isinstance(k, str) and _RATIO_FIELD.search(k)
                   and isinstance(v, (int, float)) and not isinstance(v, bool)]
    return values


def _verified_percentage(token: str, ratios: list[float]) -> bool:
    """True if ``token`` (e.g. ``53.8%``) is a verified ratio x 100, rounded to its decimals.

    At most two decimals are accepted, and the token must round-trip: for 0.538461...,
    ``54%``, ``53.8%`` and ``53.85%`` pass, while ``53.9%`` or ``50%`` fail.
    """
    match = _PERCENT_TOKEN.fullmatch(token)
    if not match:
        return False
    decimals = len(match[2] or "")
    shown = float(token[:-1])
    tolerance = 0.5 * 10 ** -decimals + 1e-9
    return any(abs(shown - ratio * 100) <= tolerance for ratio in ratios)


def summary_numbers_verifiable(summary: str, executions: tuple[LocalToolExecution, ...],
                               question: str | None = None) -> bool:
    """True when every number in the summary is traceable to the tool result or question.

    Digit tokens must appear verbatim (option B), or be the code-verified percentage
    form of a verified ratio (Owner decision 2026-12-02). Spelled-out numbers (English
    and Chinese) must equal a numeric value of the verified result or the question.
    """
    if any(char.isdigit() and char not in "0123456789" for char in summary):
        return False  # Full-width or other non-ASCII digits cannot be verified.
    summary = summary.replace("\uff05", "%")  # Full-width percent sign.
    unverified = _number_tokens(summary) - verifiable_number_tokens(executions, question)
    if unverified:
        ratios = _ratio_values(executions)
        if not all(_verified_percentage(token, ratios) for token in unverified):
            return False
    allowed = _numeric_values(executions, question)
    return all(any(abs(value - known) < 1e-9 for known in allowed)
               for value in _spelled_numbers(summary))


# --- Semantic consistency (S10 fix, 2026-12-02) --------------------------------------
_SCENARIOS = ("Baseline", "Demand_Surge", "Capacity_Disruption", "Combined_Stress")
_FUTURE_PERIOD = re.compile(
    r"\b(next|coming|upcoming|following)\s+(day|week|month|quarter|year)s?\b|\bforecast|\bpredict"
    r"|\bprojection|\bin the future\b|下(個|一|个)?(週|周|月|季|年|期)|明年|明天|未來|未来|預測|预测",
    re.IGNORECASE)
_UNAVAILABLE_METRIC = re.compile(
    r"lead[- ]?time|\bcost|\bprice|\bmargin|\bprofit|\brevenue|\bcustomers?\b|supplier performance"
    r"|前置時間|前置时间|交期|成本|價格|价格|毛利|利潤|利润|營收|营收|客戶|客户",
    re.IGNORECASE)


def _has_quantity(summary: str) -> bool:
    """Numbers that state an amount (identifiers such as P-3 or dates are not amounts)."""
    plain = re.findall(r"(?<![A-Za-z0-9-])\d+(?:\.\d+)?%?(?![A-Za-z0-9-])", summary)
    return bool(plain) or bool(_spelled_numbers(summary))


def semantic_consistency_reasons(summary: str, executions: tuple[LocalToolExecution, ...],
                                 question: str | None) -> list[str]:
    """Reject a verified value presented as a different period, metric or scenario.

    Number-source matching cannot detect substitution (S10: the ending-horizon
    backlog presented as a next-quarter shortage), so amounts are forbidden in the
    summary when the question asks for something the tool result cannot provide.
    Aggregation-level mismatches are not reliably detectable by rules; the
    instructions cover them and the fact table shows each value's field.
    """
    if not isinstance(question, str):
        return []
    reasons = []
    quantity = _has_quantity(summary)
    if quantity and _FUTURE_PERIOD.search(question):
        reasons.append("QUANTITY_FOR_UNSUPPORTED_PERIOD")
    if quantity and _UNAVAILABLE_METRIC.search(question):
        reasons.append("QUANTITY_FOR_UNAVAILABLE_METRIC")
    returned = {e.result.get("scenario_id") for e in executions
                if e.tool_name != "simulate_synthetic_what_if"}
    requested = {s for s in _SCENARIOS if re.search(re.escape(s), question, re.IGNORECASE)}
    if returned and requested and not requested <= returned:
        disclosed = all(re.search(re.escape(s), summary, re.IGNORECASE) for s in returned)
        if quantity or not disclosed:
            reasons.append("SCENARIO_MISMATCH_UNDISCLOSED")
    return reasons


def no_tool_rejection_reasons(summary: object, question: str | None = None) -> tuple[str, ...]:
    """Diagnose a rejected no-tool answer with allowlisted rule identifiers only.

    Diagnostic only: acceptance is decided solely by ``validate_tool_explanation``.
    """
    if type(summary) is not str:
        return ("SHAPE_INVALID",)
    reasons = []
    if not 1 <= len(summary.strip()) <= 500:
        reasons.append("SUMMARY_LENGTH_INVALID")
    if not summary_numbers_verifiable(summary, (), question):
        reasons.append("SUMMARY_UNVERIFIED_NUMBER")
    reasons.extend(semantic_consistency_reasons(summary, (), question))
    return tuple(reasons)


def validate_tool_explanation(executions: tuple[LocalToolExecution, ...],
                              proposed: dict | None, *,
                              question: str | None = None) -> LocalToolAnswer:
    """Allow only exact source-backed facts in an offline or later model explanation."""
    if type(executions) is not tuple or any(type(x) is not LocalToolExecution for x in executions):
        raise LocalToolRejected("EXPLANATION_INVALID")
    facts = []
    for execution in executions:
        result = execution.result
        for record in result["records"]:
            for field, value in record["values"].items():
                facts.append({"tool_name": execution.tool_name,
                              "scenario_id": result["scenario_id"],
                              "source_ref": record["source_ref"],
                              "field": field, "value": value})
    if proposed is None:
        summary = ("Verified synthetic Planning evidence was retrieved."
                   if executions else "No Planning data lookup was required.")
        selected = facts
    else:
        if (type(proposed) is not dict or set(proposed) != {"summary", "facts"}
                or type(proposed["summary"]) is not str
                or not 1 <= len(proposed["summary"].strip()) <= 500
                or not summary_numbers_verifiable(proposed["summary"], executions, question)
                or semantic_consistency_reasons(proposed["summary"], executions, question)
                or type(proposed["facts"]) is not list
                or len(proposed["facts"]) > 20
                or (executions and not proposed["facts"])
                or (not executions and proposed["facts"])):
            raise LocalToolRejected("EXPLANATION_INVALID")
        available = {canonical_bytes(fact) for fact in facts}
        selected = []
        seen = set()
        for fact in proposed["facts"]:
            if type(fact) is not dict or set(fact) != {
                "tool_name", "scenario_id", "source_ref", "field", "value"}:
                raise LocalToolRejected("EXPLANATION_INVALID")
            try:
                identity = canonical_bytes(fact)
            except (TypeError, ValueError):
                raise LocalToolRejected("EXPLANATION_INVALID") from None
            if identity not in available or identity in seen:
                raise LocalToolRejected("EXPLANATION_FACT_MISMATCH")
            seen.add(identity)
            selected.append(fact)
        summary = proposed["summary"].strip()
    return LocalToolAnswer(summary, executions, tuple(selected))


_TOPIC_TERMS = (
    ("planning_summary", ("demand", "forecast", "需求", "預測")),
    ("inventory_analysis", ("inventory", "shortage", "replenish", "庫存", "短缺", "補貨")),
    ("capacity_analysis", ("capacity", "bottleneck", "產能", "瓶頸")),
    ("service_analysis", ("service", "backlog", "unmet", "服務", "積壓", "未滿足")),
    ("risk_analysis", ("risk", "風險")),
)


def select_offline_tool_calls(question: str, *, role: str, scenario: str) -> tuple[dict, ...]:
    """Deterministic, closed intent preview; this is not model tool selection."""
    if (type(question) is not str or not 1 <= len(question.strip()) <= 500
            or role not in ("PLANNER", "BUYER") or scenario not in SCENARIOS):
        raise LocalToolRejected("QUESTION_INVALID")
    lowered = question.casefold()
    sections = [section for section, words in _TOPIC_TERMS
                if any(word in lowered for word in words)]
    if role == "BUYER" and ("capacity_analysis" in sections
                             or "scenario" in lowered or "情境" in lowered):
        raise LocalToolRejected("ROLE_FORBIDDEN")
    if len(sections) > 2:
        raise LocalToolRejected("QUESTION_UNSUPPORTED")
    if ("scenario" in lowered or "情境" in lowered) and role == "PLANNER":
        if len(sections) > 1:
            raise LocalToolRejected("QUESTION_UNSUPPORTED")
        sections = sections or ["service_analysis"]
        names_and_args = [("inspect_synthetic_scenario",
                           {"scenario": scenario, "section": sections[0]})]
    else:
        names_and_args = [("read_planning_section", {"section": section})
                          for section in sections]
    calls = []
    for index, (name, arguments) in enumerate(names_and_args, start=1):
        encoded = json.dumps(arguments, sort_keys=True)
        validate_local_tool_call(name, encoded, role=role)
        calls.append({"type": "function_call", "name": name,
                      "arguments": encoded, "call_id": f"call_{index}"})
    return tuple(calls)


def run_offline_product_question(harness: SyntheticHarness, context: SyntheticContext,
                                 review: ValidatedBrief, question: str,
                                 *, role: str) -> LocalToolAnswer:
    """Reuse Stage 4's gateway after checking the active signed synthetic Context."""
    if (type(harness) is not SyntheticHarness or type(context) is not SyntheticContext
            or type(review) is not ValidatedBrief):
        raise LocalToolRejected("CONTEXT_INVALID")
    try:
        harness.verify(context)
        if review.verify()["run_context"]["Scenario"] != context.scenario:
            raise LocalToolRejected("CONTEXT_INVALID")
    except LocalToolRejected:
        raise
    except (OSError, ValueError, TypeError, KeyError):
        raise LocalToolRejected("CONTEXT_INVALID") from None
    calls = select_offline_tool_calls(question, role=role, scenario=context.scenario)
    gateway = LocalPlanningToolGateway(review, role=role, harness=harness)
    return LocalToolOrchestrator(
        gateway, ScriptedOfflineFunctionProvider(calls)).run(question)
