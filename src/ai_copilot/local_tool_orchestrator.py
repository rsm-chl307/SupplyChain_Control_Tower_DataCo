"""Offline mock AI-to-Tool orchestration; never calls a real provider."""
from __future__ import annotations

from dataclasses import dataclass, replace
from copy import deepcopy
import hashlib
import json
import math
import re

from src.ai_brief.contract import canonical_bytes
from src.ai_brief.validation import ValidatedBrief
from src.ai_copilot.local_tool_contracts import (
    LocalToolRejected, SCENARIOS, validate_local_tool_call,
)
from src.ai_copilot.local_tool_gateway import LocalPlanningToolGateway, LocalToolExecution
from src.ai_copilot.metric_catalog import (
    DEPTH_BUDGETS, DEPTHS, METRICS, RATIO_UNITS, definition_question, metric_group, parse_requested_frame,
    requested_scenarios, simplified_characters,
)
from src.synthetic_context import SyntheticContext, SyntheticHarness


@dataclass(frozen=True)
class LocalToolAnswer:
    summary: str
    executions: tuple[LocalToolExecution, ...]
    facts: tuple[dict, ...]
    # Structured answer v2 (Stage 8, Cloud path only); empty for the v1 offline path.
    segments: tuple[dict, ...] = ()
    answer_status: str | None = None
    answer_depth: str | None = None
    derivations: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    # Coverage redesign P1 (Owner decisions Q2/Q9, 2026-12-08): shape repairs applied by code.
    repairs: tuple[str, ...] = ()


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


# "1,486.48" is one number. It was read as "1" and "486.48", so a right answer above 999 was refused (V2 S41.1).
_THOUSANDS = re.compile(r"(?<![0-9A-Za-z.,_/-])[0-9]{1,3}(?:,[0-9]{3})+(?!,?[0-9])")


def _number_tokens(text: str) -> set[str]:
    """ASCII tokens that contain a digit, without thousands separators and surrounding sentence punctuation."""
    text = _THOUSANDS.sub(lambda m: m[0].replace(",", ""), text)
    return {token.strip(".-/") for token in _NUMBER_TOKEN.findall(text)} - {""}


def verifiable_number_tokens(executions: tuple[LocalToolExecution, ...],
                             question: str | None = None,
                             static_text: str | None = None) -> set[str]:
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
    if isinstance(static_text, str):
        # Static glossary constants (formulas/units, e.g. "x 100"); never Planning values.
        allowed |= _number_tokens(static_text)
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
                   "一切", "不一", "逐一", "一下", "一點", "一点", "一環", "一环", "一項或多項",
                   # Unit words, not quantities (百分比 = percentage, 百分點 = percentage points).
                   "百分比", "百分點", "百分点")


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


# "these two measures" / 「這兩項數值」 points back at values already named; it states no amount of the plan.
_BACK_REFERENCE = re.compile(
    r"\b(?:the|these|those|both)\s+(?:two|three|four)\s+(?:measures|metrics|rates|definitions)\b"
    r"|\b(?:these|those)\s+(?:two|three|four)\s+(?:products|items|plants|are|share|tie)\b"
    r"|[這这那][兩两二三四][項项個个種种](?:數值|数值|指標|指标|數字|数字|定義|定义)", re.IGNORECASE)


def _spelled_numbers(text: str) -> list[float]:
    """Values of spelled-out English/Chinese numbers (ordinals, idioms and back references excluded).

    A bare 'one' / '一' (article-like count) is not returned.
    """
    text = _BACK_REFERENCE.sub(" ", text)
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


# The net requirement never falls below zero: a rule of the plan. Exempt only in an answer without plan data that
# explains the net requirement; next to tool results "lowest is 0" is a claim about the plan and stays checked.
_NET_TOPIC = re.compile(r"淨需求|净需求|net[ _](?:requirement|demand|need)|Required_Production_Qty", re.IGNORECASE)
_ZERO_FLOOR = re.compile(
    r"(?:最低|最小|至少|不低於|不低于|不小於|不小于)\s*(?:值)?\s*(?:為|为|是)?\s*(?:0(?![0-9%]|\.[0-9])|零)"
    r"|(?:not|never|no)\s+(?:\w+\s+)?(?:below|less than|lower than)\s+(?:0(?![0-9%]|\.[0-9])|zero)"
    r"|(?:minimum|floor)\s+(?:of|is|at)\s+(?:0(?![0-9%]|\.[0-9])|zero)|\bmax\s*[(（]\s*0\s*[,，]", re.IGNORECASE)


# "Zero inventory" as words: the name of a counted condition, or a limit of the risk rule. Exempt only where that count
# is cited, or where an answer without plan data explains the risk rule (regression run 2, C04.1, C10.1, S52.1).
_RISK_RULE = re.compile(r"\bWatch\b")
_ZERO_STOCK = re.compile(
    r"\bzero[- ](?:(?:ending|remaining|final)[- ])?(?:inventory|stock)\b"
    r"|\b(?:inventory|stock)\s+(?:is|at|of|equals|reaches)\s+zero\b"
    r"|零(?:期末)?庫存|庫存(?:為|是|歸|等於)零", re.IGNORECASE)


def summary_numbers_verifiable(summary: str, executions: tuple[LocalToolExecution, ...],
                               question: str | None = None,
                               static_text: str | None = None) -> bool:
    """True when every number in the summary is traceable to the tool result or question.

    Digit tokens must appear verbatim (option B), or be the code-verified percentage
    form of a verified ratio (Owner decision 2026-12-02). Spelled-out numbers (English
    and Chinese) must equal a numeric value of the verified result or the question.
    """
    if any(char.isdigit() and char not in "0123456789" for char in summary):
        return False  # Full-width or other non-ASCII digits cannot be verified.
    summary = summary.replace("\uff05", "%")  # Full-width percent sign.
    if not executions and _NET_TOPIC.search(summary):
        summary = _ZERO_FLOOR.sub(" ", summary)
    if not executions and static_text and _RISK_RULE.search(static_text):
        summary = _ZERO_STOCK.sub(" ", summary)
    unverified = _number_tokens(summary) - verifiable_number_tokens(executions, question, static_text)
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


# --- Real-data claims (Owner decision Q2a, approved 2026-12-08) ----------------------------
# The plan is synthetic. An answer must never present it as real company, customer or live data.
# A disclosure that the data is NOT real ("this is synthetic, not real data") is allowed.
_REAL_DATA_CLAIM = re.compile(
    r"\b(?:real|live|genuine|real[- ]world)\s+(?:company|customer|production|operational|business|sales|"
    r"order|market|enterprise|historical)?\s*(?:data|dataset|records|figures|numbers|orders|sales|operations)\b"
    # "actual" also means "observed vs planned", so it counts only with a company/customer qualifier.
    r"|\bactual\s+(?:company|customer|enterprise|business)\s+(?:data|dataset|records|figures|orders|sales)\b"
    r"|\bfrom\s+(?:the|your)\s+(?:ERP|company|production system)\b"
    r"|真實(?:的)?(?:公司|企業|客戶|營運|生產|銷售|歷史)?(?:資料|數據|訂單|紀錄)"
    r"|實際(?:的)?(?:公司|企業|客戶)(?:的)?(?:資料|數據|訂單|紀錄)"
    r"|即時(?:的)?(?:資料|數據)|貴公司的(?:資料|數據)",
    re.IGNORECASE)
_REAL_DATA_NEGATION = re.compile(
    r"(?:\bnot|\bno|\bnever|isn't|aren't|n't|\bnor|\brather than|\binstead of|\bwithout"
    r"|不是|並非|并非|非|不含|沒有|没有|無|无|而非|不代表|不屬於)\W{0,3}(?:\w+\W{1,2}){0,2}$",
    re.IGNORECASE)


def real_data_claim(text: str) -> bool:
    """True when ``text`` presents the synthetic plan as real data (negated mentions are allowed)."""
    if type(text) is not str:
        return False
    for match in _REAL_DATA_CLAIM.finditer(text):
        before = text[max(0, match.start() - 24):match.start()]
        if not _REAL_DATA_NEGATION.search(before):
            return True
    return False


def _summary_limit(static_text: str | None) -> int:
    """500 characters; 900 when the plan rules are explained, because a complete rule needs more (S52.1)."""
    return 900 if static_text else 500


def no_tool_rejection_reasons(summary: object, question: str | None = None,
                              static_text: str | None = None) -> tuple[str, ...]:
    """Diagnose a rejected no-tool answer with allowlisted rule identifiers only.

    Diagnostic only: acceptance is decided solely by ``validate_tool_explanation``.
    """
    if type(summary) is not str:
        return ("SHAPE_INVALID",)
    reasons = []
    if not 1 <= len(summary.strip()) <= _summary_limit(static_text):
        reasons.append("SUMMARY_LENGTH_INVALID")
    if not summary_numbers_verifiable(summary, (), question, static_text):
        reasons.append("SUMMARY_UNVERIFIED_NUMBER")
    reasons.extend(semantic_consistency_reasons(summary, (), question))
    return tuple(reasons)


def validate_tool_explanation(executions: tuple[LocalToolExecution, ...],
                              proposed: dict | None, *,
                              question: str | None = None,
                              static_text: str | None = None) -> LocalToolAnswer:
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
                or not 1 <= len(proposed["summary"].strip()) <= _summary_limit(static_text)
                or not summary_numbers_verifiable(proposed["summary"], executions, question, static_text)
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


# --- Structured answer v2 (Stage 8 answer quality, Owner-approved 2026-12-02) -----------
# The answer is prose made of FACT / INSIGHT / RECOMMENDATION segments. Every number
# in a segment must be quoted from, or computed by one allowed operation on, the facts
# that segment cites; code recomputes each calculation. Forecasts, estimates and the
# expected effects of actions cannot match any fact and are rejected.
SEGMENT_TYPES = ("FACT", "INSIGHT", "RECOMMENDATION")
ANSWER_STATUSES = ("ANSWERED", "PARTIAL", "UNAVAILABLE")
MAX_SEGMENTS = 12
MAX_V2_FACTS = 64
# Owner decision 2026-12-06 (item I): 1,200 so a list fits; the total caps per depth are unchanged.
MAX_SEGMENT_CHARS = 1200
MAX_RECOMMENDATIONS = 3
# Rejection reasons in reporting priority (the first one becomes the UI ref).
STRUCTURED_REJECTION_REASONS = (
    "JSON_INVALID", "SHAPE_INVALID", "FACT_COUNT_INVALID", "FACT_SHAPE_INVALID",
    "FACT_DUPLICATE", "FACT_SOURCE_NOT_FOUND", "FACT_NUMERIC_TYPE_MISMATCH", "FACT_VALUE_MISMATCH",
    "SEGMENT_SHAPE_INVALID", "FACT_ID_UNKNOWN", "FACT_SEGMENT_UNCITED", "BUDGET_EXCEEDED",
    "DEPTH_CONTENT_MISSING", "RECOMMENDATION_OUT_OF_TIER", "UNVERIFIED_IDENTIFIER",
    "DERIVED_NUMBER_IN_RECOMMENDATION", "DERIVED_NUMBER_UNVERIFIED", "NUMBER_ENTITY_MISMATCH",
    "NUMBER_UNIT_MISMATCH", "NEGATION_CONTRADICTS_FACT", "PRODUCT_SCOPE_MISMATCH", "PRIORITY_DIRECTION",
    "MEASURES_DISAGREE",
    "OUTPUT_LIMIT", "PERIOD_MISMATCH",
    "STATUS_INCONSISTENT", "SCENARIO_MISMATCH", "METRIC_SUBSTITUTION", "AGGREGATION_UNDISCLOSED",
    "QUANTITY_FOR_UNSUPPORTED_PERIOD", "QUANTITY_FOR_UNAVAILABLE_METRIC",
    "SCENARIO_MISMATCH_UNDISCLOSED", "REAL_DATA_CLAIM",
)
_NUMERIC_TOKEN = re.compile(r"([0-9]+(?:\.[0-9]+)?)(%|pp|x)?", re.IGNORECASE)
_PLAIN_UNITS = frozenset({"EA", "EqWU", "WEEKS", "COUNT"})


@dataclass(frozen=True)
class _Candidate:
    value: float
    percent: bool        # Shown with a percent sign (or "pp").
    min_decimals: int    # Rounding allowed from this many decimals; -1 = float noise only.
    note: str = ""       # Calculation text for derived numbers, e.g. "... = 2.5 [1][2]".


def _num(value: object) -> float | None:
    if type(value) in (int, float) and math.isfinite(value):
        return float(value)
    return None


def _fmt(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _unit(field: str) -> str:
    return METRICS[field].unit if field in METRICS else "UNKNOWN"


def _is_ratio(unit: str) -> bool:
    return unit in RATIO_UNITS or unit == "RATIO_CHANGE"


def _quote_candidates(field: str, value: float, ref: str) -> list[_Candidate]:
    """A cited value as written, or a ratio as a rounded decimal or percentage."""
    unit = _unit(field)
    if unit == "PERCENT":  # Already a percentage (Lost_Sales_Pct): shown with or without the sign.
        return [_Candidate(value, True, 0), _Candidate(value, False, 2)]
    if not _is_ratio(unit):
        # Owner request 2026-12-10: a quantity may be written rounded to two decimals.
        return [_Candidate(value, False, 2)]
    found = [_Candidate(value, False, 2), _Candidate(value * 100, True, 0),
             _Candidate(value * 100, False, 0)]
    if unit == "MULTIPLIER":
        change = (value - 1) * 100
        found.append(_Candidate(change, True, 0, f"{field} ({_fmt(value)} − 1) × 100 = {_fmt(change)}% {ref}"))
    return found


def _derived_candidates(cited: list[tuple[str, str, float]]) -> list[_Candidate]:
    """Results of one allowed operation on facts cited in the same segment (plan §2.1)."""
    found: list[_Candidate] = []
    usable = [(ref, field, value) for ref, field, value in cited
              if field in METRICS and METRICS[field].unit not in ("PRIORITY", "ORDER")]
    for i, (ra, fa, a) in enumerate(usable):
        for j, (rb, fb, b) in enumerate(usable):
            if i == j:
                continue
            pair = ra + rb
            # Shares first, so "3 of 6, or 50%" is recorded as a share, not a change.
            if b != 0:
                ratio = a / b
                found.append(_Candidate(ratio, False, 2, f"{fa} {_fmt(a)} ÷ {fb} {_fmt(b)} = {_fmt(ratio)} {pair}"))
                found.append(_Candidate(ratio * 100, True, 0,
                                        f"{fa} {_fmt(a)} ÷ {fb} {_fmt(b)} = {_fmt(ratio * 100)}% {pair}"))
            if _unit(fa) == _unit(fb):
                found.append(_Candidate(a - b, False, 0, f"{fa} {_fmt(a)} − {fb} {_fmt(b)} = {_fmt(a - b)} {pair}"))
                if i < j:
                    found.append(_Candidate(a + b, False, 0,
                                            f"{fa} {_fmt(a)} + {fb} {_fmt(b)} = {_fmt(a + b)} {pair}"))
                    found.append(_Candidate((a + b) / 2, False, 0,
                                            f"({fa} {_fmt(a)} + {fb} {_fmt(b)}) ÷ 2 = {_fmt((a + b) / 2)} {pair}"))
                if b != 0:
                    rel = (a - b) / b * 100
                    found.append(_Candidate(rel, True, 0,
                                            f"({fa} {_fmt(a)} − {fb} {_fmt(b)}) ÷ {_fmt(b)} = {_fmt(rel)}% {pair}"))
                if _is_ratio(_unit(fa)):
                    points = (a - b) * 100
                    note = f"({fa} {_fmt(a)} − {fb} {_fmt(b)}) × 100 = {_fmt(points)} percentage points {pair}"
                    found += [_Candidate(points, True, 0, note), _Candidate(points, False, 0, note)]
    groups: dict[str, list[tuple[str, float]]] = {}
    for ref, field, value in usable:
        groups.setdefault(field, []).append((ref, value))
    for field, items in groups.items():
        if len(items) > 2:
            refs = "".join(ref for ref, _ in items)
            total = sum(value for _, value in items)
            found.append(_Candidate(total, False, 0, f"sum of {field} = {_fmt(total)} {refs}"))
            mean = total / len(items)
            found.append(_Candidate(mean, False, 0, f"average of {field} = {_fmt(mean)} {refs}"))
    return found


def _group_candidates(cited_facts: list[tuple[str, dict]], entities: dict | None = None) -> list[_Candidate]:
    """Counts, sums, averages and shares over groups of cited records (Owner decision 2026-12-06).

    A group is every record cited in the segment, or the cited records that share one cited category value
    (for example Risk_Category = At Risk, or Plant_ID = PLT-1). Only facts cited in the same segment are used,
    so every result can be recomputed from the answer's own sources; arbitrary subsets are never searched. ``entities``
    (_record_entities) gives the plant of a record whose Plant_ID was not cited (targeted check 2026-12-30, S34.1).
    """
    records: dict[str, dict[str, object]] = {}
    markers: dict[str, list[str]] = {}
    for marker, fact in cited_facts:
        ref = fact["source_ref"]
        records.setdefault(ref, {})[fact["field"]] = fact["value"]
        plant = (entities or {}).get((fact.get("tool_name"), ref), {}).get("plant")
        if plant:
            records[ref]["Plant of the record"] = plant  # Apart from Plant_ID: "all five at PLT-1" counts cited Plant_IDs.
        markers.setdefault(ref, []).append(marker)
    if len(records) < 2:
        return []
    every = sorted(records)
    groups: list[tuple[str, list[str]]] = [("all cited records", every)]
    seen = {tuple(every)}
    for field in sorted({f for values in records.values() for f in values}):
        by_value: dict[object, list[str]] = {}
        for ref in every:
            value = records[ref].get(field)
            if type(value) in (str, bool):
                by_value.setdefault(value, []).append(ref)
        for value, refs in by_value.items():
            if len(refs) >= 1 and tuple(refs) not in seen:
                seen.add(tuple(refs))
                groups.append((f"{field} = {value}", refs))

    def numeric(refs: list[str]) -> dict[str, list[float]]:
        out: dict[str, list[float]] = {}
        for ref in refs:
            for field, value in records[ref].items():
                number = _num(value)
                if (number is not None and field in METRICS and METRICS[field].unit not in ("PRIORITY", "ORDER")):
                    out.setdefault(field, []).append(number)
        return out

    found: list[_Candidate] = []
    # Distinct products, plants and weeks among the cited records (2026-12-11, eval finding RB03.3: "the four
    # products" over 4 products cited through 8 records, an inventory row and a product-plant row each).
    for field in ("Product Card Id", "Product_Name", "Plant_ID", "Order_Date"):
        distinct = {records[ref][field] for ref in every if type(records[ref].get(field)) is str}
        if len(distinct) >= 2:
            tags = "".join(m for ref in every for m in dict.fromkeys(markers[ref]))
            found.append(_Candidate(float(len(distinct)), False, -1,
                                    f"count of distinct {field} among cited records = {len(distinct)} {tags}"))
    total_count = len(every)
    totals = {field: sum(values) for field, values in numeric(every).items()}
    for label, refs in groups:
        tags = "".join(m for ref in refs for m in dict.fromkeys(markers[ref]))
        count = len(refs)
        if count >= 2:
            found.append(_Candidate(float(count), False, -1, f"count of records with {label} = {count} {tags}"))
        if refs is not every:
            share = count / total_count
            note = f"count with {label} {count} ÷ cited records {total_count} = {_fmt(share * 100)}% {tags}"
            found += [_Candidate(share, False, 2, note), _Candidate(share * 100, True, 0, note)]
        for field, values in numeric(refs).items():
            if len(values) >= 2:
                group_sum = sum(values)
                found.append(_Candidate(group_sum, False, 0, f"sum of {field} where {label} = {_fmt(group_sum)} {tags}"))
                found.append(_Candidate(group_sum / len(values), False, 0,
                                        f"average of {field} where {label} = {_fmt(group_sum / len(values))} {tags}"))
            if refs is not every and totals.get(field):
                group_sum = sum(values)
                share = group_sum / totals[field]
                note = (f"sum of {field} where {label} {_fmt(group_sum)} ÷ sum over cited records "
                        f"{_fmt(totals[field])} = {_fmt(share * 100)}% {tags}")
                found += [_Candidate(share, False, 2, note), _Candidate(share * 100, True, 0, note)]
    return found


def _matches(shown: float, decimals: int, percent: bool, candidate: _Candidate) -> bool:
    """Equal after dropping float noise, or after rounding to the displayed decimals."""
    if candidate.percent != percent:
        return False
    target = abs(candidate.value)
    if abs(shown - target) <= 1e-6 * max(1.0, target):
        return True
    if candidate.min_decimals < 0 or decimals < candidate.min_decimals:
        return False
    if decimals > (2 if percent else 4):
        return False
    return abs(shown - target) <= 0.5 * 10 ** -decimals + 1e-9


# --- Number-entity binding (Owner decision 2026-12-10, live evaluation item 1) -----------------------------
# The number check proves that a number equals a fact cited in the segment; it does not prove that the sentence
# attaches it to that fact's product, plant or week (RP07.2 gave one product's rate to another). Within one clause
# (split at 。；;!?！？, line breaks and sentence-ending periods), when the clause names products, plants or weeks,
# a number that quotes a cited fact must belong to an entity the clause names. Clauses that list several entities
# ("A and B are 81 and 75 respectively") pass when each number's entity is among them. Derived numbers, question
# numbers and facts without that entity type are not checked.
_CLAUSE_BREAK = re.compile(r"[。；;!?！？\n]|\.(?=\s|$)")
_PRODUCT_ALIAS = re.compile(r"(?<![A-Za-z0-9_-])PRD-[1-9][0-9]*(?![A-Za-z0-9_])")
_PLANT_ALIAS = re.compile(r"(?<![A-Za-z0-9_-])PLT-[1-9][0-9]*(?![A-Za-z0-9_])")
_DATE = re.compile(r"(?<![0-9])[0-9]{4}-[0-9]{2}-[0-9]{2}(?![0-9])")
_RESPECTIVELY = re.compile(r"respectively|分別|依序|各為", re.IGNORECASE)


def _record_entities(executions: tuple[LocalToolExecution, ...]) -> tuple[dict, dict[str, str]]:
    """(tool_name, source_ref) -> {product, plant, week} of the record, and product name -> code."""
    entities: dict[tuple[str, str], dict[str, str]] = {}
    names: dict[str, str] = {}
    for execution in executions:
        for record in execution.result.get("records", ()):
            values = record.get("values", {})
            found = {}
            if isinstance(values.get("Product Card Id"), str):
                found["product"] = values["Product Card Id"]
                if isinstance(values.get("Product_Name"), str):
                    names[values["Product_Name"].strip().casefold()] = values["Product Card Id"]
            if isinstance(values.get("Plant_ID"), str):
                found["plant"] = values["Plant_ID"]
            if isinstance(values.get("Order_Date"), str) and values.get("Aggregation_Level") != "Scenario":
                found["week"] = values["Order_Date"]
            entities[(execution.tool_name, record.get("source_ref"))] = found
    return entities, names


def _clause_mentions(clause: str, names: dict[str, str]) -> dict[str, set[str]]:
    lowered = clause.casefold()
    products = set(_PRODUCT_ALIAS.findall(clause))
    products |= {code for name, code in names.items() if len(name) >= 3 and name in lowered}
    return {"product": products, "plant": set(_PLANT_ALIAS.findall(clause)), "week": set(_DATE.findall(clause))}


def _ordered_products(clause: str, names: dict[str, str]) -> list[str]:
    """Product codes in the order the clause names them (first mention of each)."""
    lowered, hits = clause.casefold(), []
    hits += [(m.start(), m.group()) for m in _PRODUCT_ALIAS.finditer(clause)]
    for name, code in names.items():
        start = lowered.find(name) if len(name) >= 3 else -1
        if start >= 0:
            hits.append((start, code))
    ordered: list[str] = []
    for _, code in sorted(hits):
        if code not in ordered:
            ordered.append(code)
    return ordered


# Unit words written right after a number (2026-12-11, eval finding RB06.1: EqWU workload written as 件).
# 產能單位 / capacity units added 2026-12-14 with the plain capacity terms (planner/buyer SCOPE WP-10).
_UNIT_AFTER_NUMBER = re.compile(
    r"(?<![A-Za-z0-9.])([0-9][0-9,]*(?:\.[0-9]+)?)\s*(EqWU|工作量單位|產能單位|capacity units?\b|件|個|units?\b|pcs\b|pieces\b)", re.IGNORECASE)
_QUANTITY_WORDS = frozenset({"件", "個", "unit", "units", "pcs", "pieces"})


def unit_mismatch_reasons(text: str, cited_facts: list[dict], names: dict[str, str]) -> list[str]:
    """``["NUMBER_UNIT_MISMATCH"]`` when a cited workload (EqWU) number is written as pieces or units, or a cited
    quantity (EA) as EqWU. Only numbers that equal cited facts of a single unit are checked."""
    masked = _DATE.sub(" ", text.replace("\uff05", "%"))
    for name in sorted(names, key=len, reverse=True):
        if len(name) >= 3:
            masked = re.sub(re.escape(name), " ", masked, flags=re.IGNORECASE)
    for match in _UNIT_AFTER_NUMBER.finditer(masked):
        number = match[1].replace(",", "")
        shown = float(number)
        decimals = len(number.split(".")[1]) if "." in number else 0
        units = {METRICS[fact["field"]].unit for fact in cited_facts
                 if fact.get("field") in METRICS and _num(fact.get("value")) is not None and any(
                     _matches(shown, decimals, False, candidate)
                     for candidate in _quote_candidates(fact["field"], _num(fact["value"]), ""))}
        word = match[2].casefold()
        if units == {"EqWU"} and word in _QUANTITY_WORDS:
            return ["NUMBER_UNIT_MISMATCH"]
        if units == {"EA"} and word in ("eqwu", "工作量單位", "產能單位", "capacity unit", "capacity units"):
            return ["NUMBER_UNIT_MISMATCH"]
    return []


# Negation against a cited shortfall (Owner decision 2026-12-12, eval finding RB05.1: "none of these items runs out"
# while the segment cited Sports Cap's in-week shortfall of 9.6). Fields whose value above zero is a shortfall.
SHORTFALL_FIELDS = frozenset({
    "Current_Unfulfilled_Qty", "Current_Demand_Unfulfilled_Qty", "Baseline_Current_Demand_Unfulfilled_Qty",
    "First_Shortfall_Qty", "Shortfall_Weeks", "Baseline_Shortfall_Weeks",
    "Ending_Backlog", "Ending_Horizon_Backlog", "Ending_Opening_Backlog", "Baseline_Ending_Backlog",
    "WhatIf_Ending_Backlog", "Lost_Sales_Qty", "Unmet_Workload", "Baseline_Unmet_Workload",
    "Plant_Week_Unmet_Workload", "Product_Unmet_Workload",
})
# A "none / no / never / 沒有" claim. Not a claim: "no inventory" / "沒有庫存" (that states a stock-out) and
# "沒有在當週交貨" / "沒有交貨" / "沒有被滿足" (that describes undelivered demand).
_NOT_STOCK = r"(?!\s*(?:remaining\s+|ending\s+|剩餘|期末)?(?:inventory|stock|庫存|存貨))"
_NEGATION_CLAIM = re.compile(
    r"(?:\b(?:no|none|never|nothing|not\s+any)\b" + _NOT_STOCK
    + r"|\b(?:does|do|did|will|would|wo)\s*n(?:o|')t\s+(?:run|go|fall|be)\s+(?:out|short)"
    + r"|(?:沒有|並無|均無|皆無|都無|毫無|從無|無任何)(?!在|於|及時|準時|按時|如期|交|出貨|滿足|被|完全|全部|足夠)" + _NOT_STOCK
    + r"|不會(?:缺貨|斷貨|短缺|缺料|有缺口)|不缺|未(?:曾)?(?:出現|發生)(?:缺|短|積壓|未交))",
    re.IGNORECASE)


# "no lost sales" is the plan's own rule under CARRY_FORWARD (undelivered demand stays as backlog): a negation whose
# object is lost sales is checked against lost sales only.
_LOST_SALES_OBJECT = re.compile(r"\s*(?:任何|any\s+)?(?:\w+\s+){0,2}?(?:lost\s+sales|流失(?:的)?銷售|銷售損失)", re.IGNORECASE)
_LOST_SALES_FIELDS = frozenset({"Lost_Sales_Qty"})


def negation_contradiction_reasons(text: str, cited_facts: list[dict]) -> list[str]:
    """``["NEGATION_CONTRADICTS_FACT"]`` when a segment makes a none/no/沒有 claim while it cites a shortfall value
    above zero (undelivered, backlog, unmet, lost sales) that it does not write; else []. A claim about lost sales
    ("no lost sales") is checked against lost sales only."""
    claims = list(_NEGATION_CLAIM.finditer(text))
    if not claims:
        return []
    fields: set[str] = set()
    for claim in claims:
        fields |= (_LOST_SALES_FIELDS if _LOST_SALES_OBJECT.match(text, claim.end()) else SHORTFALL_FIELDS)
    shown = []
    for token in _number_tokens(strip_list_markers(_DATE.sub(" ", text.replace("\uff05", "%")))):
        match = _NUMERIC_TOKEN.fullmatch(token.replace(",", ""))
        if match is not None and not match[2]:
            shown.append((float(match[1]), len(match[1].split(".")[1]) if "." in match[1] else 0))
    for fact in cited_facts:
        value = _num(fact.get("value"))
        if fact.get("field") not in fields or value is None or value <= 1e-9:
            continue
        if not any(_matches(number, decimals, False, candidate) for number, decimals in shown
                   for candidate in _quote_candidates(fact["field"], value, "")):
            return ["NEGATION_CONTRADICTS_FACT"]
    return []


def entity_binding_reasons(text: str, cited_facts: list[dict], entities: dict,
                           names: dict[str, str]) -> list[str]:
    """Entity binding (NUMBER_ENTITY_MISMATCH), then unit binding (NUMBER_UNIT_MISMATCH), then a negation that
    contradicts a cited shortfall (NEGATION_CONTRADICTS_FACT); [] when all hold."""
    return (_entity_reasons(text, cited_facts, entities, names) or unit_mismatch_reasons(text, cited_facts, names)
            or negation_contradiction_reasons(text, cited_facts))


_BRACKET = re.compile(r"[(（]([^()（）]*[;；][^()（）]*)[)）]")


def _bracket_clauses(text: str, names: dict[str, str]) -> str:
    """"A (rank 1; backlog 81), then B (rank 2; ...)" with each bracket as a clause of its own about the product just
    before it. Split at the semicolon, 81 was read as B's value (regression run 2, C04.3). Brackets without a
    semicolon, or without a product before them, stay as they are."""
    moved: list[str] = []

    def move(match: re.Match) -> str:
        before = _CLAUSE_BREAK.split(_BRACKET.sub(" ", text[:match.start()]))[-1]
        lowered = before.casefold()
        found = [(m.start(), m.group()) for m in _PRODUCT_ALIAS.finditer(before)]
        found += [(lowered.rfind(name), code) for name, code in names.items() if len(name) >= 3 and name in lowered]
        if not found:
            return match[0]
        moved.append(f"{max(found)[1]} {re.sub('[;；]', ',', match[1])}")
        return " "
    kept = _BRACKET.sub(move, text)
    return "\n".join([kept, *moved])


def _entity_reasons(text: str, cited_facts: list[dict], entities: dict,
                    names: dict[str, str]) -> list[str]:
    """``["NUMBER_ENTITY_MISMATCH"]`` when a clause attaches a cited number to another entity, else []."""
    text = _bracket_clauses(text, names)
    bounds = [0] + [m.end() for m in _CLAUSE_BREAK.finditer(text)] + [len(text)]
    previous_list: list[str] = []
    for start, end in zip(bounds, bounds[1:]):
        clause = strip_list_markers(text[start:end].replace("\uff05", "%"))
        mentions = _clause_mentions(clause, names)
        product_order = _ordered_products(clause, names)
        if not any(mentions.values()):
            # "A and B ... . Their values are x and y respectively": the list is in an earlier clause.
            if len(previous_list) >= 2 and _RESPECTIVELY.search(clause):
                product_order = previous_list
                mentions = {"product": set(previous_list), "plant": set(), "week": set()}
            else:
                continue
        elif len(product_order) >= 2:
            previous_list = product_order
        masked = _GROUP_LEVEL.sub(" ", _PRIORITY_SCALE.sub(" ", clause)) if _PRIORITY_TOPIC.search(clause) else clause
        masked = _DATE.sub(" ", _PLANT_ALIAS.sub(" ", _PRODUCT_ALIAS.sub(" ", masked)))
        for name in sorted(names, key=len, reverse=True):  # "Daypack 20L" is a name, not the number 20
            if len(name) >= 3:
                masked = re.sub(re.escape(name), " ", masked, flags=re.IGNORECASE)
        bound: list[set[str]] = []  # products each entity-bound number may belong to, in text order
        tokens = [token.strip(".-/") for token in _NUMBER_TOKEN.findall(masked)]  # text order, repeats kept
        for token in tokens:
            match = _NUMERIC_TOKEN.fullmatch(token)
            if match is None:
                continue
            shown = float(match[1])
            decimals = len(match[1].split(".")[1]) if "." in match[1] else 0
            percent = (match[2] or "").lower() in ("%", "pp")
            owners = [entities.get((fact.get("tool_name"), fact.get("source_ref")), {}) for fact in cited_facts
                      if _num(fact.get("value")) is not None and any(
                          _matches(shown, decimals, percent, candidate)
                          for candidate in _quote_candidates(fact["field"], _num(fact["value"]), ""))]
            if not owners:
                continue  # Derived, question or simulation-input number: not an entity value.
            def consistent(owner: dict[str, str]) -> bool:
                return all(owner[kind] in mentions[kind] for kind in ("product", "plant", "week")
                           if kind in owner and mentions[kind])
            if not any(consistent(owner) for owner in owners):
                return ["NUMBER_ENTITY_MISMATCH"]
            products = {owner["product"] for owner in owners if "product" in owner}
            if products:
                bound.append(products)
        # "A, B and C are x, y and z respectively": when a clause names as many products as it has
        # product-bound numbers, the i-th number must belong to the i-th product (RB05.1 swapped two values).
        if len(product_order) >= 2 and len(bound) == len(product_order) and not all(
                code in owners for code, owners in zip(product_order, bound)):
            return ["NUMBER_ENTITY_MISMATCH"]
    return []


# List markers ("1. ", "2) ", "（3）", "#4 ") at the start of a line or after a list separator only number the
# items; they are not values (RB03.1 "top 10 lowest fill rate products" failed closed on them). A marker is at
# most two digits and is never followed by another digit, so "1.5" or "12.3%" stays a number.
_LIST_MARKER = re.compile(r"(?:(?<=^)|(?<=[\n；;：:]))(\s*)(?:#|[(（])?[1-9][0-9]?[.)）、](?![0-9])")


def strip_list_markers(text: str) -> str:
    """``text`` with item-numbering markers replaced by a space (see _LIST_MARKER)."""
    return _LIST_MARKER.sub(lambda m: m.group(1) + " ", text)


# Numbers that belong to a plan rule, not to a result (metric_catalog._RULES): the priority scale, the 100% and zero
# limits of the risk categories. Only these fixed phrases are exempt; "priority 2" next to a product is still checked.
_PRIORITY_TOPIC = re.compile(r"priorit|優先", re.IGNORECASE)
_PRIORITY_SCALE = re.compile(
    r"(?<![0-9.])1\s*(?:to|through|-|–|~|～|至|到)\s*3(?![0-9.%])"
    r"|(?<![0-9.])1\s*(?:is|being|=|是|為|（|\()?\s*(?:the\s+)?(?:highest|最高)"
    r"|(?<![0-9.])3\s*(?:is|being|=|是|為|（|\()?\s*(?:the\s+)?(?:lowest|最低)"
    # "before the priority 1 products": a level of the scale, not the level of a named product.
    r"|(?<!are\s)(?<!is\s)(?<!as\s)(?<!\bare\sthe\s)(?<!\bis\sthe\s)(?<!\bas\sthe\s)priority\s+[123]\s+(?:products|items|group|tier|level)\b(?!\s*[:：(（]?\s*(?-i:[A-Z]))"
    # "Priority 1 is served first, then priority 2, then priority 3": the order itself (regression run 2, S45.1).
    r"|priority\s+1\s+(?:is|goes|comes)\s+(?:served\s+|planned\s+|allocated\s+)?first"
    r"(?:,?\s+(?:and\s+)?then\s+(?:priority\s+)?2)?(?:,?\s+(?:and\s+)?then\s+(?:priority\s+)?3)?(?![0-9.%])",
    re.IGNORECASE)
# A level of a group, not of the product that the clause also names: "priority is 2 or 3", "the priority-2 products,
# such as Hiking Boot" (second check 2026-12-30, S38.1 and S45.1).
_GROUP_LEVEL = re.compile(
    r"(?:Planning_Priority|priority|優先級)\s*(?:為|是|is|are|of)?\s*[123]\s*(?:或|or)\s*[123](?![0-9.%])"
    r"|(?:those|these|the|before|and)\s+priority-[123]\s+(?:products|items)\b(?!\s*[:：(（]?\s*(?-i:[A-Z]))", re.IGNORECASE)
_LIMIT_PHRASE = re.compile(
    r"(?:below|under|less than|低於|未達|不到|小於|<)\s*100\s*%"
    r"|(?:above|greater than|more than|大於|高於|超過|>)\s*(?:0|zero|零)(?![0-9.])", re.IGNORECASE)


def _mask_rule_numbers(text: str) -> str:
    if _PRIORITY_TOPIC.search(text):
        text = _PRIORITY_SCALE.sub(" ", text)
    return _LIMIT_PHRASE.sub(" ", text)


def _segment_number_reasons(text: str, cited: list[tuple[str, str, float]],
                            implicit: list[tuple[str, str, float]],
                            question_values: list[float], identifiers: set[str],
                            allow_derived: bool,
                            group: list[_Candidate] | None = None,
                            offending: list[str] | None = None) -> tuple[list[str], list[str]]:
    """(reasons, derivation notes) for one segment's numbers; ``offending`` collects the failing tokens."""
    reasons: list[str] = []
    offending = [] if offending is None else offending
    notes: list[str] = []
    if any(char.isdigit() and char not in "0123456789" for char in text):
        offending.append("non-ASCII digit")
        return ["DERIVED_NUMBER_UNVERIFIED"], notes
    text = _mask_rule_numbers(strip_list_markers(text.replace("\uff05", "%")))
    if any("Zero_" in field for _, field, _ in cited):
        text = _ZERO_STOCK.sub(" ", text)
    quotes = [c for ref, field, value in cited + implicit for c in _quote_candidates(field, value, ref)]
    derived = _derived_candidates(cited) + list(group or ())
    for token in _number_tokens(text):
        match = _NUMERIC_TOKEN.fullmatch(token)
        if match is None:
            if token not in identifiers:
                reasons.append("UNVERIFIED_IDENTIFIER")
                offending.append(token)
            continue
        shown = float(match[1])
        decimals = len(match[1].split(".")[1]) if "." in match[1] else 0
        percent = (match[2] or "").lower() in ("%", "pp")
        if any(abs(shown - q) <= 1e-9 for q in question_values):
            continue
        quote = next((c for c in quotes if _matches(shown, decimals, percent, c)), None)
        if quote is not None:
            if quote.note:
                notes.append(quote.note)
            continue
        hit = next((c for c in derived if _matches(shown, decimals, percent, c)), None)
        if hit is not None and allow_derived:
            notes.append(hit.note)
            continue
        reasons.append("DERIVED_NUMBER_IN_RECOMMENDATION" if hit is not None
                       else "DERIVED_NUMBER_UNVERIFIED")
        offending.append(token)
    exact = [abs(c.value) for c in quotes if not c.percent] + question_values
    for value in _spelled_numbers(text):
        if any(abs(value - known) <= 1e-9 for known in exact):
            continue
        hit = next((c for c in derived if not c.percent
                    and abs(value - abs(c.value)) <= 1e-6 * max(1.0, abs(c.value))), None)
        if hit is not None and allow_derived:
            notes.append(hit.note)
            continue
        reasons.append("DERIVED_NUMBER_IN_RECOMMENDATION" if hit is not None
                       else "DERIVED_NUMBER_UNVERIFIED")
        offending.append(f"spelled number {value:g}")
    return reasons, notes


_SHORT_PLANT = re.compile(r"(?<![A-Za-z0-9_-])P([1-9][0-9]*)(?![A-Za-z0-9_-])")


def _full_plant_names(text: str, executions: tuple[LocalToolExecution, ...]) -> str:
    """``P3``, the name shown to the user, as ``PLT-3`` for the checks, if the results contain that plant."""
    known = {record["values"].get("Plant_ID") for e in executions for record in e.result["records"]}
    return _SHORT_PLANT.sub(lambda m: f"PLT-{m[1]}" if f"PLT-{m[1]}" in known else m[0], text)


# "#1-ranked" and "84.48-unit" are the numbers 1 and 84.48, not identifiers (regression 2026-12-27, C16.2).
_HYPHENATED_NUMBER = re.compile(
    r"(?<![A-Za-z0-9._/-])([0-9]+(?:\.[0-9]+)?)-(?=(?:ranked|rank|units?|pieces?|weeks?|products?|plants?|points?|"
    r"percentage)\b)", re.IGNORECASE)
_HYPHENATED_LEVEL = re.compile(r"(?<![A-Za-z0-9_-])(priority|rank|tier)-([0-9]{1,2})(?![A-Za-z0-9.%-])", re.IGNORECASE)


_MONTHS = {name: i for i, name in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_WRITTEN_DATE = re.compile(
    r"\b(?P<m>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?P<d>[0-9]{1,2})(?:st|nd|rd|th)?"
    r"(?:,?\s+(?P<y>[0-9]{4}))?(?![0-9A-Za-z%]|\.[0-9])"
    r"|(?:(?P<zy>[0-9]{4})\s*年\s*)?(?<![0-9])(?P<zm>[0-9]{1,2})\s*月\s*(?P<zd>[0-9]{1,2})\s*[日號号]", re.IGNORECASE)


def _plan_dates(text: str, executions: tuple[LocalToolExecution, ...]) -> str:
    """"Jan 8" and 「1月8日」 as the plan date they name (targeted check 2026-12-27, C08.1), so the check also binds the
    value next to it to that week. A day that no result contains stays as written and is refused as before."""
    if not _WRITTEN_DATE.search(text):
        return text
    known: dict[tuple[int, int], set[str]] = {}
    for execution in executions:
        for day in _DATE.findall(canonical_bytes(execution.result).decode("utf-8")):
            known.setdefault((int(day[5:7]), int(day[8:])), set()).add(day)

    def iso(match: re.Match) -> str:
        month = _MONTHS[match["m"][:3].lower()] if match["m"] else int(match["zm"])
        year = match["y"] or match["zy"]
        days = {d for d in known.get((month, int(match["d"] or match["zd"])), ()) if not year or d.startswith(year)}
        return f" {days.pop()} " if len(days) == 1 else match[0]
    return _WRITTEN_DATE.sub(iso, text)


def _checked_text(text: str, executions: tuple[LocalToolExecution, ...]) -> str:
    """The segment text as the number and entity checks read it."""
    text = _HYPHENATED_LEVEL.sub(r"\1 \2", _HYPHENATED_NUMBER.sub(r"\1 ", _plan_dates(text, executions)))
    return _full_plant_names(text, executions)


# Planning_Priority: 1 is the highest (Owner decision 2026-12-28). "Raise it from 2 to 3" advises the opposite of what it
# says. Run 2 had this error with the old scale (C11.3).
_RAISE = re.compile(r"\b(?:rais|increas|bump|elevat|upgrad|promot|boost)(?:e|es|ed|ing)?\b|調高|提高|提升|上調|調升|拉高|升到|升至",
                    re.IGNORECASE)
_LOWER = re.compile(r"\b(?:lower|decreas|reduc|downgrad|demot|cut)(?:e|es|s|ed|ing)?\b|調低|降低|下調|調降|降到|降至",
                    re.IGNORECASE)
_FROM_TO = re.compile(
    r"(?:\bfrom\s+(?:priority\s+)?|從|由)\s*([123])(?![0-9.%])[^0-9。；;]{0,14}?(?:\bto\b|至|到|為|成)\s*(?:priority\s+)?"
    r"([123])(?![0-9.%])|(?<![0-9.])([123])\s*(?:→|->)\s*([123])(?![0-9.%])", re.IGNORECASE)
# The new level alone, in the same phrase as the verb: "Risk_Rank is 1" later in the sentence is no priority level.
_TO_LEVEL = re.compile(r"[^,，:：（(]{0,60}?\bto\s+(?:priority\s+|level\s+)?([123])(?![0-9.%])"
                       r"|(?:至|到|為|成)?\s*([123])(?![0-9.%])", re.IGNORECASE)


# The allocation rule told the wrong way round (targeted check 2026-12-30). C15.1: "when capacity is short, low-priority
# products are scheduled first". S45.1: "defer the one with the larger net requirement first"; the larger one is served first.
_LOW_SERVED_FIRST = re.compile(
    r"先\s*(?:排產|排入|排(?!除|到|在|序)|分配|生產|安排|供應|滿足|處理)[^。；;，,]{0,4}(?:低優先|較低優先|優先級(?:較|最)?低)"
    r"|\b(?:serv|schedul|allocat|plan|produc)\w*\s+(?:the\s+)?low(?:er|est)?[- ]priority\s+(?:products?|items?|ones)\s+first\b"
    r"|\blow(?:er|est)?[- ]priority\s+(?:products?|items?)\s+(?:are|is|get)\s+(?:served|scheduled|allocated|planned|produced)\s+first\b",
    re.IGNORECASE)
_LARGE_DEFERRED_FIRST = re.compile(
    r"\b(?:defer|postpone|push\s+out|push\s+back|delay)\b[^.;]{0,40}\b(?:larger|largest|bigger|biggest)\s+net\s+(?:requirements?|demand)"
    r"[^.;,]{0,12}\bfirst\b|(?:先|優先)(?:延後|延遲|往後)[^。；;，,]{0,12}淨需求(?:量)?(?:較|最)?大", re.IGNORECASE)


def priority_direction_reasons(text: str) -> list[str]:
    """``["PRIORITY_DIRECTION"]`` when a clause raises a priority to a larger number, or lowers it to a smaller one, or tells
    the allocation rule the wrong way round."""
    if _LOW_SERVED_FIRST.search(text) or _LARGE_DEFERRED_FIRST.search(text):
        return ["PRIORITY_DIRECTION"]
    for clause in _CLAUSE_BREAK.split(text):
        if not _PRIORITY_TOPIC.search(clause):
            continue
        up, down = _RAISE.search(clause), _LOWER.search(clause)
        if bool(up) == bool(down):
            continue  # No direction, or both: not decidable.
        for match in _FROM_TO.finditer(clause):
            old, new = (int(match[i] or match[i + 2]) for i in (1, 2))
            if old != new and (new < old) != bool(up):
                return ["PRIORITY_DIRECTION"]
        end = _TO_LEVEL.match(clause, (up or down).end())
        if end and int(end[1] or end[2]) == (3 if up else 1) and not _FROM_TO.search(clause):
            return ["PRIORITY_DIRECTION"]
    return []


# "A, B and C have priority 3": one value for a list. The number check reads only the number, and "3 (lowest)" passed as the
# scale of the rule, so two products got the wrong priority (targeted check 2026-12-30, S38.1, critical).
_PRODUCT_LIST = (r"PRD-[0-9]+(?:\s*[(（][^()（）]*[)）])?(?:(?:\s*(?:[、,，/&]|與|和|及|以及|\band\b|\bor\b)\s*)+"
                 r"PRD-[0-9]+(?:\s*[(（][^()（）]*[)）])?)*")
_LIST_PRIORITY = re.compile(
    r"(?P<products>" + _PRODUCT_LIST + r")\s*(?:的|'s|’s)?\s*(?:also\s+)?(?:are|is|have|has|皆為|均為|都是|同為)?\s*(?:all|both|at)?\s*"
    r"(?:Planning_Priority|priority|優先級|優先順序)\s*(?:值)?\s*(?:皆|均|都|同)?\s*(?:為|是|=|:|：|are|is|of)?\s*(?:all|both)?\s*"
    r"(?P<level>[123])(?![0-9.%])", re.IGNORECASE)
_LIST_THEN_LEVEL = re.compile(r"(?P<products>" + _PRODUCT_LIST + r")\s*(?:則|皆|均|都)?\s*(?:為|是|are|is)\s*(?P<level>[123])(?![0-9.%])",
                              re.IGNORECASE)
# "these seven are all priority 2": the products are the seven named last before it (second check 2026-12-30, S38.1).
_COUNTED_PRIORITY = re.compile(
    r"(?:(?:這|那|此|上述|前述|以上)\s*(?P<zh>[二兩三四五六七八九十0-9]+)\s*(?:項|個|款|種)|\b(?:all|these)\s+(?P<en>two|three|four|five|six|seven|eight|nine|ten|[0-9]+)\b)"
    r"[^。.;；0-9]{0,40}?(?:PLT-[0-9]+[^。.;；0-9]{0,40}?)?(?:Planning_Priority|priority|優先級)\s*(?:值)?\s*(?:皆|均|都|同)?\s*(?:為|是|=|of)?\s*(?P<level>[123])(?![0-9.%])", re.IGNORECASE)
_COUNT_WORDS = {word: n for n, words in enumerate((("二", "兩", "two"), ("三", "three"), ("四", "four"), ("五", "five"), ("六", "six"),
                                                   ("七", "seven"), ("八", "eight"), ("九", "nine"), ("十", "ten")), 2) for word in words}
# "the lowest-priority products are A, B and C": one level, so A, B and C must share it (C15.1).
_LOWEST_ARE = re.compile(
    r"(?:最低優先級(?:的)?(?:產品|品項)?|優先級最低的(?:產品|品項)?|lowest[- ]priority\s+(?:products?|items?))\s*(?:是|為|有|包括|are|include)\s*[:：]?"
    r"(?P<products>(?:(?!其次|再來|接著|然後|而|若|\bthen\b|\bfollowed\b|\bnext\b|\bwhile\b|\bwhereas\b|\bahead\b|\bbefore\b)[^。.;；])*)", re.IGNORECASE)
_BASELINE_VALUE = re.compile(
    r"(?:Baseline(?:'s|’s)?|基準(?:情境)?)\s*(?:的|為|是|is|was|has|had|at|of|:|：)?\s*(?P<a>[0-9][0-9,]*(?:\.[0-9]+)?%?)(?![0-9])"
    r"|(?<![0-9.,A-Za-z-])(?P<b>[0-9][0-9,]*(?:\.[0-9]+)?%?)\s+in\s+(?:the\s+)?Baseline\b", re.IGNORECASE)
_NEWLY_SHORT = re.compile(r"newly\s+short|新增(?:的)?短缺|新出現(?:的)?短缺|新短缺", re.IGNORECASE)
_ALREADY_SHORT = re.compile(r"already|existing|原本|原先|已(?:經|有|在)|not\s+newly|並非新|不是新", re.IGNORECASE)


def plan_statement_reasons(text: str, cited_facts: list[dict], executions: tuple[LocalToolExecution, ...]) -> list[str]:
    """``["NUMBER_ENTITY_MISMATCH"]`` when ``text`` gives a product a priority it does not have, calls a what-if value
    Baseline's although Baseline's differs, or calls a product newly short that was short before (S38.1, S44.1)."""
    _, names = _record_entities(executions)
    for name in sorted(names, key=len, reverse=True):
        if len(name) >= 3:
            text = re.sub(re.escape(name) + r"(?:\s*[(（]" + names[name] + r"[)）])?", names[name], text, flags=re.IGNORECASE)
    priorities: dict[str, float] = {}
    newly_short: dict[str, bool] = {}
    values_of: dict[tuple[str, str], dict] = {}
    for execution in executions:
        for record in execution.result["records"]:
            values = record["values"]
            values_of[(execution.tool_name, record["source_ref"])] = values
            if _num(values.get("Planning_Priority")) is not None:
                priorities[values.get("Product Card Id")] = _num(values["Planning_Priority"])
            if type(values.get("Newly_Short")) is bool:
                newly_short[values.get("Product Card Id")] = values["Newly_Short"]
    for match in _COUNTED_PRIORITY.finditer(text):
        word = (match["zh"] or match["en"]).lower()
        count = int(word) if word.isdigit() else _COUNT_WORDS.get(word, 0)
        named_before = list(dict.fromkeys(reversed(_PRODUCT_ALIAS.findall(text[:match.start()]))))
        if 0 < count <= len(named_before):
            for product in named_before[:count]:
                if priorities.get(product, int(match["level"])) != int(match["level"]):
                    return ["NUMBER_ENTITY_MISMATCH"]
    for match in _LOWEST_ARE.finditer(text):
        levels = {priorities[product] for product in _PRODUCT_ALIAS.findall(match["products"]) if product in priorities}
        if len(levels) > 1:
            return ["NUMBER_ENTITY_MISMATCH"]
    for clause in _CLAUSE_BREAK.split(text):
        # Priorities of the products named directly before the number.
        found = list(_LIST_PRIORITY.finditer(clause))
        if found:
            found += _LIST_THEN_LEVEL.finditer(clause, found[0].end())
        for match in found:
            for product in _PRODUCT_ALIAS.findall(match["products"]):
                if priorities.get(product, int(match["level"])) != int(match["level"]):
                    return ["NUMBER_ENTITY_MISMATCH"]
        # Products called newly short.
        if _NEWLY_SHORT.search(clause) and not _ALREADY_SHORT.search(clause):
            if any(newly_short.get(product) is False for product in _PRODUCT_ALIAS.findall(clause)):
                return ["NUMBER_ENTITY_MISMATCH"]
        # A number called Baseline's: some cited fact must hold it for Baseline.
        for match in _BASELINE_VALUE.finditer(clause):
            token = match["a"] or match["b"]
            number = token.rstrip("%").replace(",", "")
            decimals = len(number.split(".")[1]) if "." in number else 0
            wrong = right = False
            for fact in cited_facts:
                if _num(fact["value"]) is None or not any(_matches(float(number), decimals, token.endswith("%"), candidate)
                                                          for candidate in _quote_candidates(fact["field"], _num(fact["value"]), "")):
                    continue
                values = values_of.get((fact["tool_name"], fact["source_ref"]), {})
                baseline = _num(values.get("Baseline_" + fact["field"]))
                if baseline is not None and abs(baseline - _num(fact["value"])) > 1e-9:
                    wrong = True
                else:
                    right = True
            if wrong and not right:
                return ["NUMBER_ENTITY_MISMATCH"]
    return []


_ASKS_PRODUCTS = re.compile(
    r"(?:哪|那)(?:一|幾|些|個|几|个|項|项|種|种)*[^？?。]{0,8}(?:產品|品項|商品|料號)|(?:產品|品項|商品)[^？?。]{0,12}(?:哪|什麼)"
    r"|\b(?:which|what)\b[^?.]{0,40}\b(?:products?|items?|skus?)\b", re.IGNORECASE)
_OTHER_PLANT = re.compile(r"其他|其它|別的|另一|另外|各廠|支援|other|another|else|elsewhere|across", re.IGNORECASE)


def asked_plant(question: object) -> str | None:
    """The plant whose products the question asks for, when it names exactly one plant and no other plants."""
    if not isinstance(question, str) or not _ASKS_PRODUCTS.search(question) or _OTHER_PLANT.search(question):
        return None
    text = re.sub(r"(?<![A-Za-z0-9_-])(?:plant\s+)?P(?:LT-)?([1-9][0-9]*)(?![A-Za-z0-9_-])", r" PLT-\1 ", question,
                  flags=re.IGNORECASE)
    plants = set(_PLANT_ALIAS.findall(text))
    return plants.pop() if len(plants) == 1 else None


_AGREES = re.compile(r"\b(?:supports?|confirms?|also|as well|likewise|consistent|agrees?|same conclusion|same direction)\b"
                     r"|同樣|也(?:支持|顯示|是|比)|一致|相同結論|佐證", re.IGNORECASE)
_CONTRASTS = re.compile(r"\b(?:but|however|although|though|while|whereas|yet|despite|in contrast|opposite|differs?|"
                        r"disagrees?)\b|但|然而|雖然|不過|相反|反而|不一致|不同", re.IGNORECASE)
_SPARE = re.compile(r"\b(?:remaining|spare|unused|left)\b|剩餘|閒置", re.IGNORECASE)


def measure_agreement_reasons(text: str, executions: tuple[LocalToolExecution, ...]) -> list[str]:
    """``["MEASURES_DISAGREE"]`` when ``text`` says that utilization and remaining capacity point to the same one of two
    plants, but in the results they do not (regression run 2, S27.1, critical). ``text`` as from ``_checked_text``."""
    plants = sorted(set(_PLANT_ALIAS.findall(text)))
    if len(plants) != 2 or not _SPARE.search(text) or not _AGREES.search(text) or _CONTRASTS.search(text):
        return []
    fields = ("Capacity_Utilization", "Remaining_Workload_Capacity")
    for execution in executions:
        rows = {}
        for record in execution.result["records"]:
            values = record["values"]
            if (values.get("Plant_ID") in plants and values.get("Order_Date") is None
                    and all(_num(values.get(f)) is not None for f in fields)):
                rows.setdefault(values.get("Scenario"), {})[values["Plant_ID"]] = [_num(values[f]) for f in fields]
        for pair in rows.values():
            if len(pair) == 2:
                (use_a, left_a), (use_b, left_b) = pair.values()
                if (use_a - use_b) * (left_a - left_b) > 0:  # The less used plant also has less capacity left.
                    return ["MEASURES_DISAGREE"]
    return []


def product_scope_reasons(text: str, question: object, entities: dict, names: dict[str, str]) -> list[str]:
    """``["PRODUCT_SCOPE_MISMATCH"]`` when the question asks for one plant's products and ``text`` names a product
    made at another plant (regression 2026-12-27, C15.1: P3's product was named for a question about P1)."""
    plant = asked_plant(question)
    if plant is None:
        return []
    made_at: dict[str, set[str]] = {}
    for entity in entities.values():
        if "product" in entity and "plant" in entity:
            made_at.setdefault(entity["product"], set()).add(entity["plant"])
    products = _clause_mentions(text, names)["product"]
    return ["PRODUCT_SCOPE_MISMATCH"] if any(made_at.get(p) and plant not in made_at[p] for p in products) else []


def _record_grains(executions: tuple[LocalToolExecution, ...]) -> dict[tuple[str, str], set[str]]:
    grains: dict[tuple[str, str], set[str]] = {}
    for execution in executions:
        for record in execution.result["records"]:
            values = record["values"]
            found = set()
            if "Plant_ID" in values:
                found.add("PLANT")
            if "Product Card Id" in values:
                found.add("PRODUCT")
            if values.get("Order_Date") is not None and values.get("Aggregation_Level") != "Scenario":
                found.add("WEEK")
            grains[(execution.tool_name, record["source_ref"])] = found
    return grains


def _names_field(text: str, fields: frozenset[str]) -> bool:
    lowered = text.casefold()
    return any(field.casefold() in lowered or METRICS[field].en.casefold() in lowered
               or METRICS[field].zh in text for field in fields if field in METRICS)


# Service rate metrics, and the unit fields that show which product or plant lowers them.
_SERVICE_METRICS = frozenset({"SERVICE_LEVEL", "FILL_RATE"})
_SERVICE_DRIVERS = frozenset({"Current_Demand_Unfulfilled_Qty", "Unfulfilled_Change_From_Baseline"})
_DRIVER_QUESTION = re.compile(
    r"拖累|拉低|(?:哪|那)(?:幾|些|個|几|个)*[^？?。]{0,12}(?:造成|導致|影響)"
    r"|\bwhich\b[^?.]{0,60}\b(?:drag|driv|caus|responsible|behind|contribut)", re.IGNORECASE)


def driver_question(question: object) -> bool:
    """True when the question asks which items lower a rate, not for the rate itself."""
    return isinstance(question, str) and _DRIVER_QUESTION.search(question) is not None


def structured_answer_check(executions: tuple[LocalToolExecution, ...], proposed: object, *,
                            question: str | None, depth: str,
                            reply_language: str | None = None,
                            content_depth: str | None = None,
                            semantic_status: str | None = None) -> tuple[tuple[str, ...], LocalToolAnswer | None]:
    """Validate a v2 structured answer; return (reasons in priority order, answer or None).

    No rule of the v1 validator is relaxed: facts are exact copies, every number is bound
    to the facts its segment cites, and the WP1 guard runs as a backstop.
    """
    if (type(executions) is not tuple or not executions
            or any(type(x) is not LocalToolExecution for x in executions) or depth not in DEPTHS):
        return ("SHAPE_INVALID",), None
    if (type(proposed) is not dict or set(proposed) != {"answer_status", "segments", "facts"}
            or proposed["answer_status"] not in ANSWER_STATUSES
            or type(proposed["segments"]) is not list or type(proposed["facts"]) is not list):
        return ("SHAPE_INVALID",), None
    reasons: set[str] = set()
    status = proposed["answer_status"]
    # The safety checks use the model's own status; a status lowered by code repair cannot hide them.
    claimed = semantic_status if semantic_status in ANSWER_STATUSES else status
    # Facts: exact copies of verified tool records, each with a unique positive id.
    source = {}
    for execution in executions:
        result = execution.result
        for record in result["records"]:
            for field, value in record["values"].items():
                source[(execution.tool_name, result["scenario_id"], record["source_ref"], field)] = value
    facts: dict[int, dict] = {}
    seen = set()
    # Owner decision 2026-12-06 (item D): up to 64 facts, the per-result record cap (was 20), so a complete list fits.
    if not 1 <= len(proposed["facts"]) <= MAX_V2_FACTS:
        reasons.add("FACT_COUNT_INVALID")
    for fact in proposed["facts"]:
        if (type(fact) is not dict or set(fact) != {"id", "tool_name", "scenario_id", "source_ref",
                                                    "field", "value"}
                or type(fact["id"]) is not int or not 1 <= fact["id"] <= 99 or fact["id"] in facts):
            reasons.add("FACT_SHAPE_INVALID")
            continue
        body = {key: fact[key] for key in ("tool_name", "scenario_id", "source_ref", "field", "value")}
        try:
            identity = canonical_bytes(body)
        except (TypeError, ValueError):
            reasons.add("FACT_SHAPE_INVALID")
            continue
        if identity in seen:
            reasons.add("FACT_DUPLICATE")
        seen.add(identity)
        key = (fact["tool_name"], fact["scenario_id"], fact["source_ref"], fact["field"])
        if key not in source:
            reasons.add("FACT_SOURCE_NOT_FOUND")
        elif canonical_bytes({"v": fact["value"]}) != canonical_bytes({"v": source[key]}):
            numeric = (int, float)
            same = (type(fact["value"]) in numeric and type(source[key]) in numeric
                    and float(fact["value"]) == float(source[key]))
            if not same:
                reasons.add("FACT_VALUE_MISMATCH")
            else:
                # Owner decision 2026-12-06 (item E): 1 and 1.0 are the same number; keep the source value.
                fact = {**fact, "value": source[key]}
        facts[fact["id"]] = fact
    # Segments.
    segments = proposed["segments"]
    if not 1 <= len(segments) <= MAX_SEGMENTS or any(
            type(seg) is not dict or set(seg) != {"type", "text", "fact_ids"}
            or seg["type"] not in SEGMENT_TYPES or type(seg["text"]) is not str
            or not 1 <= len(seg["text"].strip()) <= MAX_SEGMENT_CHARS
            or type(seg["fact_ids"]) is not list
            or any(type(i) is not int for i in seg["fact_ids"])
            or len(set(seg["fact_ids"])) != len(seg["fact_ids"]) for seg in segments):
        reasons.add("SEGMENT_SHAPE_INVALID")
        return _ordered(reasons), None
    if reasons:
        return _ordered(reasons), None
    counts = {kind: sum(seg["type"] == kind for seg in segments) for kind in SEGMENT_TYPES}
    if sum(len(seg["text"].strip()) for seg in segments) > DEPTH_BUDGETS[depth]:
        reasons.add("BUDGET_EXCEEDED")
    if counts["RECOMMENDATION"] > MAX_RECOMMENDATIONS:
        reasons.add("SEGMENT_SHAPE_INVALID")
    # ``depth`` sets the length allowance; ``content_depth`` (default: the same) sets the required
    # INSIGHT/RECOMMENDATION content (Owner decision 2026-12-06, item H).
    required = content_depth if content_depth in DEPTHS else depth
    if status != "UNAVAILABLE":
        if counts["FACT"] < 1 or (required != "DIRECT" and counts["INSIGHT"] < 1) or (
                required == "DECISION" and counts["RECOMMENDATION"] < 1):
            reasons.add("DEPTH_CONTENT_MISSING")
    if depth == "DIRECT" and counts["RECOMMENDATION"]:
        reasons.add("RECOMMENDATION_OUT_OF_TIER")
    # Numbers: bound per segment.
    identifiers = verifiable_number_tokens(executions, question)
    question_values = _numeric_values((), question) if isinstance(question, str) else []
    implicit = []
    for execution in executions:
        inputs = execution.result.get("simulation_inputs")
        if isinstance(inputs, dict):
            implicit += [("[inputs]", key, float(value)) for key, value in inputs.items()
                         if _num(value) is not None]
    derivations: list[str] = []
    cited_fact_fields: list[tuple[str, dict]] = []
    cited_metrics: set[str] = set()
    for seg in segments:
        unknown = [i for i in seg["fact_ids"] if i not in facts]
        if unknown:
            reasons.add("FACT_ID_UNKNOWN")
            continue
        if seg["type"] == "FACT" and not seg["fact_ids"]:
            reasons.add("FACT_SEGMENT_UNCITED")
        cited = [(f"[{i}]", facts[i]["field"], _num(facts[i]["value"])) for i in seg["fact_ids"]
                 if _num(facts[i]["value"]) is not None]
        checked = _checked_text(seg["text"], executions)
        found, notes = _segment_number_reasons(
            checked, cited, implicit, question_values, identifiers,
            allow_derived=seg["type"] != "RECOMMENDATION",
            group=_group_candidates([(f"[{i}]", facts[i]) for i in seg["fact_ids"]], _record_entities(executions)[0]))
        reasons.update(found)
        records = _record_entities(executions)
        reasons.update(entity_binding_reasons(checked, [facts[i] for i in seg["fact_ids"]], *records))
        reasons.update(product_scope_reasons(checked, question, *records))
        reasons.update(priority_direction_reasons(checked))
        reasons.update(measure_agreement_reasons(checked, executions))
        reasons.update(plan_statement_reasons(checked, [facts[i] for i in seg["fact_ids"]], executions))
        derivations += notes
        if seg["type"] == "FACT":
            cited_fact_fields += [(seg["text"], facts[i]) for i in seg["fact_ids"]]
        if seg["type"] != "RECOMMENDATION":  # An INSIGHT may carry the asked metric (regression run 2, S38.1).
            cited_metrics |= {facts[i]["field"] for i in seg["fact_ids"]}
    # Semantic checks against the code's reading of the question (C4).
    text = " ".join(seg["text"].strip() for seg in segments)
    frame = parse_requested_frame(question or "")
    if frame["period"] == "FUTURE" and claimed == "ANSWERED":
        reasons.add("PERIOD_MISMATCH")
    if frame["metric"] == "UNAVAILABLE" and claimed == "ANSWERED":
        reasons.add("STATUS_INCONSISTENT")
    returned = {e.result.get("scenario_id") for e in executions
                if e.tool_name != "simulate_synthetic_what_if"}
    wanted = requested_scenarios(question or "")
    if returned and wanted and not wanted <= returned:
        named = all(re.search(re.escape(s).replace("_", "[ _]"), text, re.IGNORECASE) for s in returned)
        if claimed == "ANSWERED" or not named:
            reasons.add("SCENARIO_MISMATCH")
    group = metric_group(frame["metric"])
    if group is not None and claimed != "UNAVAILABLE":
        kind, fields = group
        if frame["metric"] in _SERVICE_METRICS and driver_question(question):
            fields = fields | _SERVICE_DRIVERS  # "Which products drag the rate down?" is answered in units.
        cites_metric = bool(cited_metrics & fields)
        if (kind == "EQUIVALENT" and claimed == "ANSWERED" and not cites_metric
                and not definition_question(question)):
            reasons.add("METRIC_SUBSTITUTION")
        if kind == "RELATED" and (claimed == "ANSWERED" or not _names_field(text, fields)):
            reasons.add("METRIC_SUBSTITUTION")
    if frame["aggregation"] != "UNSPECIFIED" and claimed == "ANSWERED":
        grains = _record_grains(executions)
        if not any(frame["aggregation"] in grains.get((fact["tool_name"], fact["source_ref"]), set())
                   for _, fact in cited_fact_fields):
            reasons.add("AGGREGATION_UNDISCLOSED")
    if real_data_claim(text):
        reasons.add("REAL_DATA_CLAIM")  # Q2a: every status, every segment type.
    if claimed == "ANSWERED":
        reasons.update(semantic_consistency_reasons(text, executions, question))
    if reasons:
        return _ordered(reasons), None
    warnings = ()
    if reply_language == "zh-TW":
        chars = simplified_characters(text)
        warnings = ("SIMPLIFIED_CHINESE",) if chars else ()
    ordered_facts = tuple(facts[i] for i in sorted(facts))
    cleaned = tuple({"type": seg["type"], "text": seg["text"].strip(), "fact_ids": list(seg["fact_ids"])}
                    for seg in segments)
    answer = LocalToolAnswer(text, executions, ordered_facts, cleaned, status, depth,
                             tuple(dict.fromkeys(derivations)), warnings)
    return (), answer


def _ordered(reasons: set[str]) -> tuple[str, ...]:
    order = {name: index for index, name in enumerate(STRUCTURED_REJECTION_REASONS)}
    return tuple(sorted(reasons, key=lambda name: (order.get(name, len(order)), name)))


def validate_structured_explanation(executions: tuple[LocalToolExecution, ...], proposed: object, *,
                                    question: str | None, depth: str,
                                    reply_language: str | None = None) -> LocalToolAnswer:
    """Accept a v2 structured answer or raise ``LocalToolRejected('EXPLANATION_INVALID')``."""
    reasons, answer = structured_answer_check(executions, proposed, question=question, depth=depth,
                                              reply_language=reply_language)
    if reasons or answer is None:
        raise LocalToolRejected("EXPLANATION_INVALID")
    return answer



# --- Coverage redesign P1 (Owner decisions Q2, Q5, Q9, 2026-12-08) ----------------------------
# Q5: the model cites {id, source_ref, field}; code copies tool, scenario and value from the verified result.
# Q2: shape problems are repaired by code; other failures get one retry (cloud_ai_service).
# Q9: after the retry, only segments that cannot be verified are dropped (answer shown as PARTIAL);
#     safety violations still refuse the whole question. Number matching is unchanged.
SAFETY_REASONS = frozenset({
    "PERIOD_MISMATCH", "STATUS_INCONSISTENT", "SCENARIO_MISMATCH", "METRIC_SUBSTITUTION",
    "AGGREGATION_UNDISCLOSED", "QUANTITY_FOR_UNSUPPORTED_PERIOD", "QUANTITY_FOR_UNAVAILABLE_METRIC",
    "SCENARIO_MISMATCH_UNDISCLOSED", "REAL_DATA_CLAIM",
})
# Failures that make the answer unusable as a whole (nothing to salvage).
UNSALVAGEABLE_REASONS = SAFETY_REASONS | {"JSON_INVALID", "SHAPE_INVALID"}
REPAIR_CODES = ("FACTS_MERGED", "FACTS_DROPPED", "SEGMENTS_SPLIT", "SEGMENTS_MERGED",
                "RECOMMENDATIONS_DROPPED", "ANSWER_SHORTENED", "INSIGHT_MISSING",
                "RECOMMENDATION_MISSING", "SEGMENTS_DROPPED", "FACTS_LINKED")
_SLIM_KEYS = frozenset({"id", "source_ref", "field"})
_FULL_KEYS = frozenset({"id", "tool_name", "scenario_id", "source_ref", "field", "value"})
_SENTENCE_BREAK = re.compile(r"(?<=[.!?\u3002\uff01\uff1f\uff1b;])\s*")


@dataclass(frozen=True)
class StructuredEvaluation:
    """Result of repair + validation of one v2 answer (no prompt or raw response kept)."""

    answer: LocalToolAnswer | None
    reasons: tuple[str, ...]
    proposed: object             # The repaired proposal, used for salvage.
    claimed_status: str | None   # The model's own answer_status (safety checks use it).
    repairs: tuple[str, ...]

    @property
    def salvageable(self) -> bool:
        return (self.answer is None and isinstance(self.proposed, dict)
                and not set(self.reasons) & UNSALVAGEABLE_REASONS)


def _source_facts(executions: tuple[LocalToolExecution, ...]) -> dict[tuple[str, str], list[dict]]:
    index: dict[tuple[str, str], list[dict]] = {}
    for execution in executions:
        result = execution.result
        for record in result["records"]:
            for field, value in record["values"].items():
                index.setdefault((record["source_ref"], field), []).append(
                    {"tool_name": execution.tool_name, "scenario_id": result["scenario_id"],
                     "source_ref": record["source_ref"], "field": field, "value": value})
    return index


def resolve_slim_facts(executions: tuple[LocalToolExecution, ...], facts: list) -> tuple[list, int]:
    """Fill tool_name, scenario_id and value of slim facts from the verified result (Q5).

    Returns (facts, number dropped). A full-form fact passes through unchanged and is checked
    strictly later. A slim fact whose (source_ref, field) is absent or ambiguous is dropped, so
    any number that relied on it fails the segment check.
    """
    index = _source_facts(executions)
    out, dropped = [], 0
    for fact in facts:
        if type(fact) is dict and set(fact) == _SLIM_KEYS:
            if (type(fact["id"]) is not int or type(fact["source_ref"]) is not str
                    or type(fact["field"]) is not str):
                dropped += 1
                continue
            # "s535 Risk_Rank" names the field twice; the record is s535 (targeted check 2026-12-30, S49.1).
            found = index.get((fact["source_ref"].removesuffix(fact["field"]).strip(), fact["field"]), [])
            bodies = {canonical_bytes(item) for item in found}
            if len(bodies) != 1:
                dropped += 1
                continue
            out.append({"id": fact["id"], **found[0]})
        else:
            out.append(fact)
    return out, dropped


def _split_text(text: str, limit: int) -> list[str]:
    """Split at sentence ends into chunks of at most ``limit``; never inside a number or word."""
    chunks: list[str] = []
    current = ""
    for sentence in (part for part in _SENTENCE_BREAK.split(text) if part):
        while len(sentence) > limit:
            cut = limit
            while cut > limit // 2 and (sentence[cut - 1].isascii() and sentence[cut - 1].isalnum()
                                        or sentence[cut].isascii() and sentence[cut].isalnum()):
                cut -= 1
            head, sentence = sentence[:cut].strip(), sentence[cut:].strip()
            if current:
                chunks.append(current)
                current = ""
            chunks.append(head)
        joined = (current + " " + sentence).strip() if current else sentence
        if len(joined) <= limit:
            current = joined
        else:
            chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return [chunk for chunk in chunks if chunk.strip()]


def _merge(a: dict, b: dict) -> dict:
    return {"type": a["type"], "text": a["text"] + " " + b["text"],
            "fact_ids": list(dict.fromkeys(a["fact_ids"] + b["fact_ids"]))}


_SOURCE_MARK = re.compile(r"\s*\[[0-9]{1,2}(?:\s*[,，、–—-]\s*[0-9]{1,2})*\]")


def repair_structured_answer(executions: tuple[LocalToolExecution, ...], proposed: object, *,
                             depth: str, content_depth: str | None = None
                             ) -> tuple[object, tuple[str, ...], str]:
    """Code repair of shape problems (Q2b). Returns (proposal, repair codes, content depth to enforce).

    Never adds a number or a fact: facts are merged or dropped, segments split, merged or dropped,
    and a missing INSIGHT/RECOMMENDATION lowers the status to PARTIAL instead of rejecting.
    Malformed top-level shapes are returned unchanged for the strict check to reject.
    """
    required = content_depth if content_depth in DEPTHS else depth
    if (type(proposed) is not dict or set(proposed) != {"answer_status", "segments", "facts"}
            or proposed["answer_status"] not in ANSWER_STATUSES
            or type(proposed["segments"]) is not list or type(proposed["facts"]) is not list
            or depth not in DEPTHS):
        return proposed, (), required
    repairs: list[str] = []
    status = proposed["answer_status"]
    facts, dropped = resolve_slim_facts(executions, proposed["facts"])
    if dropped:
        repairs.append("FACTS_DROPPED")
    # Merge duplicate facts (same source value) under the first id.
    remap: dict[int, int] = {}
    first_by_body: dict[bytes, int] = {}
    kept: list = []
    for fact in facts:
        if type(fact) is dict and set(fact) == _FULL_KEYS and type(fact["id"]) is int:
            try:
                body = canonical_bytes({key: fact[key] for key in _FULL_KEYS - {"id"}})
            except (TypeError, ValueError):
                kept.append(fact)
                continue
            if body in first_by_body:
                remap[fact["id"]] = first_by_body[body]
                continue
            first_by_body[body] = fact["id"]
        kept.append(fact)
    if remap:
        repairs.append("FACTS_MERGED")
    known = {fact["id"] for fact in kept if type(fact) is dict and type(fact.get("id")) is int}
    segments: list[dict] = []
    for seg in proposed["segments"]:
        if (type(seg) is not dict or set(seg) != {"type", "text", "fact_ids"}
                or seg["type"] not in SEGMENT_TYPES or type(seg["text"]) is not str
                or type(seg["fact_ids"]) is not list or any(type(i) is not int for i in seg["fact_ids"])):
            return proposed, (), required  # Strict check reports SEGMENT_SHAPE_INVALID.
        # "[7-10]" and "[1, 2]" are the model's own source marks, not values (second check 2026-12-30, S34.1).
        text = _SOURCE_MARK.sub(lambda mark: "" if {int(n) for n in re.findall(r"[0-9]+", mark[0])} <= known else mark[0],
                                seg["text"]).strip()
        if not text:
            continue
        ids = list(dict.fromkeys(remap.get(i, i) for i in seg["fact_ids"]))
        ids = [i for i in ids if i in known] if dropped else ids
        segments.append({"type": seg["type"], "text": text, "fact_ids": ids})
    if depth == "DIRECT" and any(seg["type"] == "RECOMMENDATION" for seg in segments):
        segments = [seg for seg in segments if seg["type"] != "RECOMMENDATION"]
        repairs.append("RECOMMENDATIONS_DROPPED")
    split: list[dict] = []
    for seg in segments:
        if len(seg["text"]) > MAX_SEGMENT_CHARS:
            split += [{**seg, "text": part, "fact_ids": list(seg["fact_ids"])}
                      for part in _split_text(seg["text"], MAX_SEGMENT_CHARS)]
            repairs.append("SEGMENTS_SPLIT")
        else:
            split.append(seg)
    segments = split
    recs = [index for index, seg in enumerate(segments) if seg["type"] == "RECOMMENDATION"]
    if len(recs) > MAX_RECOMMENDATIONS:
        target = recs[MAX_RECOMMENDATIONS - 1]
        for index in recs[MAX_RECOMMENDATIONS:]:
            segments[target] = _merge(segments[target], segments[index])
        segments = [seg for index, seg in enumerate(segments) if index not in recs[MAX_RECOMMENDATIONS:]]
        repairs.append("SEGMENTS_MERGED")
    while len(segments) > MAX_SEGMENTS:
        pairs = [(len(a["text"]) + len(b["text"]), i) for i, (a, b) in enumerate(zip(segments, segments[1:]))
                 if a["type"] == b["type"]]
        if not pairs:
            segments = segments[:MAX_SEGMENTS]
            repairs.append("ANSWER_SHORTENED")
            break
        _, i = min(pairs)
        segments[i:i + 2] = [_merge(segments[i], segments[i + 1])]
        repairs.append("SEGMENTS_MERGED")
    if len(kept) > MAX_V2_FACTS:
        cited = {i for seg in segments for i in seg["fact_ids"]}
        kept = [fact for fact in kept if type(fact) is dict and fact.get("id") in cited]
        # A long list cites name, risk and quantity of every product. The names go first: every record already says
        # which product it is about. An id that is cut must leave the segments too (second check 2026-12-30, S44.1).
        kept.sort(key=lambda fact: fact.get("field") == "Product_Name")
        kept = kept[:MAX_V2_FACTS]
        left = {fact["id"] for fact in kept}
        segments = [{**seg, "fact_ids": [i for i in seg["fact_ids"] if i in left]} for seg in segments]
        repairs.append("FACTS_DROPPED")
    budget = DEPTH_BUDGETS[depth]
    while len(segments) > 1 and sum(len(seg["text"]) for seg in segments) > budget:
        segments.pop()
        if "ANSWER_SHORTENED" not in repairs:
            repairs.append("ANSWER_SHORTENED")
    if "ANSWER_SHORTENED" in repairs and status == "ANSWERED":
        status = "PARTIAL"
    if status != "UNAVAILABLE":
        kinds = {seg["type"] for seg in segments}
        if required != "DIRECT" and "INSIGHT" not in kinds:
            repairs.append("INSIGHT_MISSING")
        if required == "DECISION" and "RECOMMENDATION" not in kinds:
            repairs.append("RECOMMENDATION_MISSING")
        if {"INSIGHT_MISSING", "RECOMMENDATION_MISSING"} & set(repairs):
            required = "DIRECT"
            if status == "ANSWERED":
                status = "PARTIAL"
    repaired = {"answer_status": status, "segments": segments, "facts": kept}
    return repaired, tuple(dict.fromkeys(repairs)), required


_BASELINE_WORD = re.compile(r"baseline|基準", re.IGNORECASE)
_WEEKS_AFTER = re.compile(r"\s*(?:個)?\s*(?:capacity\s+)?(?:bottleneck\s+|shortfall\s+|short\s+)?(?:weeks?\b|(?:產能)?(?:瓶頸|短缺|缺口)?週)", re.IGNORECASE)


def _plant_totals(text: str, token: str, executions: tuple[LocalToolExecution, ...], shows) -> list[dict]:
    """The plan totals that ``token`` states about the plant and the scenario named last before it; [] unless every place
    where the token stands has exactly one source."""
    number = token.rstrip("%")
    plain = text.replace(",", "") if "," not in number else text
    scenarios = {execution.result["scenario_id"] for execution in executions}
    out: list[dict] = []
    for place in re.finditer(r"(?<![0-9.,A-Za-z-])" + re.escape(number) + r"(?![0-9]|\.[0-9])", plain):
        before = plain[:place.start()]
        plants = _PLANT_ALIAS.findall(before)
        # "13 bottleneck weeks, versus PLT-2 with 3": the unit of the second number stands before it.
        weeks = "." not in number and (_WEEKS_AFTER.match(plain, place.end()) is not None
                                       or re.search(r"week|週", _CLAUSE_BREAK.split(before)[-1], re.IGNORECASE) is not None)
        named = [(match.start(), scenario) for scenario in scenarios
                 for match in re.finditer(re.escape(scenario).replace("_", "[ _]"), before, re.IGNORECASE)]
        if not plants or not named or not (weeks or "." in number):
            return []
        scenario = max(named)[1]
        found = [{"tool_name": execution.tool_name, "scenario_id": execution.result["scenario_id"],
                  "source_ref": record["source_ref"], "field": field, "value": value}
                 for execution in executions if execution.result["scenario_id"] == scenario
                 for record in execution.result["records"]
                 if record["values"].get("Plant_ID") == plants[-1] and record["values"].get("Order_Date") is None
                 and "Product Card Id" not in record["values"]
                 for field, value in record["values"].items()
                 if field in METRICS and (METRICS[field].unit == "WEEKS") == weeks]
        found = [item for item in found if shows(item)]
        if len({(item["field"], item["value"]) for item in found}) != 1:
            return []
        if found[0] not in out:
            out.append(found[0])
    return out


def link_missing_citations(executions: tuple[LocalToolExecution, ...], proposed: object) -> tuple[object, bool]:
    """Add the citation of a right number whose source is certain (regression 2026-12-27, S39.1).

    The text is never changed. Only three sources count: (a) the segment mentions Baseline and cites field X of a record
    whose ``Baseline_X`` is the number, or the reverse; (b) the number has decimals, and the answer already cites it in another
    segment for a product that this segment names; (c) the number is a plan total of the plant and the scenario named last
    before it, and it has decimals or is a number of weeks (targeted check 2026-12-30, S34.1).
    Every number still passes the strict check afterwards.
    """
    if type(proposed) is not dict or type(proposed.get("facts")) is not list or type(proposed.get("segments")) is not list:
        return proposed, False
    facts = {f["id"]: f for f in proposed["facts"] if type(f) is dict and set(f) == _FULL_KEYS and type(f["id"]) is int}
    index, (entities, names) = _source_facts(executions), _record_entities(executions)
    segments, extra = [], []
    for seg in proposed["segments"]:
        if type(seg) is not dict or type(seg.get("text")) is not str or any(i not in facts for i in seg["fact_ids"]):
            segments.append(seg)
            continue
        text, ids = _checked_text(seg["text"], executions), list(seg["fact_ids"])
        cited = [facts[i] for i in ids]
        offending: list[str] = []
        _segment_number_reasons(text, [("", f["field"], _num(f["value"])) for f in cited if _num(f["value"]) is not None],
                                [], [], set(), allow_derived=True, offending=offending)
        products = _clause_mentions(text, names)["product"]
        for token in dict.fromkeys(offending):
            match = _NUMERIC_TOKEN.fullmatch(token)
            if match is None:
                continue
            decimals = len(match[1].split(".")[1]) if "." in match[1] else 0

            def shows(fact: dict) -> bool:
                value = _num(fact["value"])
                return value is not None and any(
                    _matches(float(match[1]), decimals, (match[2] or "").lower() in ("%", "pp"), candidate)
                    for candidate in _quote_candidates(fact["field"], value, ""))
            siblings = [item for f in cited if _BASELINE_WORD.search(text)
                        for name in ("Baseline_" + f["field"], f["field"].removeprefix("Baseline_"))
                        if name != f["field"] for item in index.get((f["source_ref"], name), ())
                        if item["tool_name"] == f["tool_name"] and shows(item)]
            known = [f for f in facts.values() if decimals and shows(f) and products
                     and entities.get((f["tool_name"], f["source_ref"]), {}).get("product") in products]
            totals = _plant_totals(text, token, executions, shows)
            for item in (siblings or known)[:1] or totals:
                same = next((i for i, f in facts.items() if {k: f[k] for k in item if k != "id"}
                             == {k: v for k, v in item.items() if k != "id"}), None)
                if same is None:
                    same = max(facts) + 1
                    if same > 99 or len(proposed["facts"]) + len(extra) >= MAX_V2_FACTS:
                        continue
                    facts[same] = {"id": same, **item}
                    extra.append(facts[same])
                if same not in ids:
                    ids.append(same)
        segments.append({**seg, "fact_ids": ids})
    if segments == proposed["segments"]:
        return proposed, False
    return {**proposed, "segments": segments, "facts": proposed["facts"] + extra}, True


def evaluate_structured_answer(executions: tuple[LocalToolExecution, ...], proposed: object, *,
                               question: str | None, depth: str, content_depth: str | None = None,
                               reply_language: str | None = None) -> StructuredEvaluation:
    """Repair (Q2b), then validate with the unchanged strict rules."""
    claimed = proposed.get("answer_status") if type(proposed) is dict else None
    repaired, repairs, required = repair_structured_answer(executions, proposed, depth=depth,
                                                           content_depth=content_depth)
    repaired, linked = link_missing_citations(executions, repaired)
    if linked:
        repairs += ("FACTS_LINKED",)
    reasons, answer = structured_answer_check(executions, repaired, question=question, depth=depth,
                                              content_depth=required, reply_language=reply_language,
                                              semantic_status=claimed)
    if answer is not None:
        answer = replace(answer, repairs=repairs)
    return StructuredEvaluation(answer, reasons, repaired, claimed, repairs)


def _segment_failures(executions: tuple[LocalToolExecution, ...], proposed: dict,
                      question: str | None) -> tuple[list[int], dict[int, dict]]:
    """Indexes of segments whose numbers or citations cannot be verified, and the valid facts."""
    index = _source_facts(executions)
    facts: dict[int, dict] = {}
    for fact in proposed["facts"]:
        if type(fact) is not dict or set(fact) != _FULL_KEYS or type(fact["id"]) is not int:
            continue
        found = index.get((fact["source_ref"], fact["field"]), [])
        match = next((item for item in found if item["tool_name"] == fact["tool_name"]
                      and item["scenario_id"] == fact["scenario_id"]
                      and _num(item["value"]) is not None and _num(fact["value"]) == _num(item["value"])
                      or item == {k: fact[k] for k in _FULL_KEYS - {"id"}}), None)
        if match is not None and fact["id"] not in facts:
            facts[fact["id"]] = {"id": fact["id"], **match}
    identifiers = verifiable_number_tokens(executions, question)
    question_values = _numeric_values((), question) if isinstance(question, str) else []
    implicit = []
    for execution in executions:
        inputs = execution.result.get("simulation_inputs")
        if isinstance(inputs, dict):
            implicit += [("[inputs]", key, float(value)) for key, value in inputs.items()
                         if _num(value) is not None]
    failing = []
    for position, seg in enumerate(proposed["segments"]):
        ids = [i for i in seg["fact_ids"] if i in facts]
        if seg["type"] == "FACT" and not ids:
            failing.append(position)
            continue
        cited = [(f"[{i}]", facts[i]["field"], _num(facts[i]["value"])) for i in ids
                 if _num(facts[i]["value"]) is not None]
        checked, records = _checked_text(seg["text"], executions), _record_entities(executions)
        found, _ = _segment_number_reasons(
            checked, cited, implicit, question_values, identifiers,
            allow_derived=seg["type"] != "RECOMMENDATION",
            group=_group_candidates([(f"[{i}]", facts[i]) for i in ids], records[0]))
        found += entity_binding_reasons(checked, [facts[i] for i in ids], *records)
        found += product_scope_reasons(checked, question, *records) + priority_direction_reasons(checked)
        found += measure_agreement_reasons(checked, executions)
        found += plan_statement_reasons(checked, [facts[i] for i in ids], executions)
        if found:
            failing.append(position)
    return failing, facts


MAX_DIAGNOSTIC_TEXT = 600


def rejection_diagnostics(executions: tuple[LocalToolExecution, ...], evaluation: "StructuredEvaluation",
                          question: str | None) -> dict:
    """Why a draft answer was rejected, for local diagnosis only (Owner request 2026-12-11).

    The draft is never shown as an answer: the UI shows this only in a debug view (AI unlocked and the
    ``copilot_debug=1`` URL parameter). Per segment: type, text (truncated), cited fields and the tokens that
    failed the number or entity checks. Returns the overall reasons even when the draft had no segments.
    """
    proposed = evaluation.proposed
    out = {"reasons": list(evaluation.reasons), "claimed_status": evaluation.claimed_status, "segments": []}
    if not isinstance(proposed, dict) or not isinstance(proposed.get("segments"), list):
        return out
    index = _source_facts(executions)
    facts: dict[int, dict] = {}
    for fact in proposed.get("facts") or []:
        if type(fact) is dict and set(fact) >= {"id", "source_ref", "field"} and type(fact["id"]) is int:
            found = index.get((fact["source_ref"], fact["field"]), [])
            facts[fact["id"]] = ({"id": fact["id"], **found[0]} if found else {**fact, "_unknown_source": True})
    identifiers = verifiable_number_tokens(executions, question)
    question_values = _numeric_values((), question) if isinstance(question, str) else []
    implicit = [("[inputs]", key, float(value)) for execution in executions
                for key, value in (execution.result.get("simulation_inputs") or {}).items()
                if _num(value) is not None]
    entities = _record_entities(executions)
    for seg in proposed["segments"]:
        if type(seg) is not dict or type(seg.get("text")) is not str:
            continue
        ids = [i for i in seg.get("fact_ids") or [] if i in facts]
        cited = [(f"[{i}]", facts[i]["field"], _num(facts[i].get("value"))) for i in ids
                 if _num(facts[i].get("value")) is not None and not facts[i].get("_unknown_source")]
        offending: list[str] = []
        checked = _checked_text(seg["text"], executions)
        found, _ = _segment_number_reasons(
            checked, cited, implicit, question_values, identifiers,
            allow_derived=seg.get("type") != "RECOMMENDATION",
            group=_group_candidates([(f"[{i}]", facts[i]) for i in ids if not facts[i].get("_unknown_source")], entities[0]),
            offending=offending)
        found += entity_binding_reasons(checked, [facts[i] for i in ids], *entities)
        found += product_scope_reasons(checked, question, *entities) + priority_direction_reasons(checked)
        found += measure_agreement_reasons(checked, executions)
        found += plan_statement_reasons(checked, [facts[i] for i in ids if not facts[i].get("_unknown_source")], executions)
        out["segments"].append({
            "type": seg.get("type"), "text": seg["text"][:MAX_DIAGNOSTIC_TEXT],
            "cited": [f"{facts[i].get('source_ref')}·{facts[i].get('field')}={facts[i].get('value')}"
                      + (" (unknown source)" if facts[i].get("_unknown_source") else "") for i in ids],
            "unknown_fact_ids": [i for i in seg.get("fact_ids") or [] if i not in facts],
            "reasons": sorted(set(found)), "offending": offending})
    return out


MAX_REFUSAL_FACTS = 12


def verified_cited_facts(executions: tuple[LocalToolExecution, ...],
                         evaluations: "tuple[StructuredEvaluation, ...]") -> tuple[dict, ...]:
    """Plan numbers a refused draft cited, copied by code from the tool results (Owner decision 2026-12-15, B).

    Only the citation (source_ref, field and, when given, tool and scenario) is taken from the draft; the value
    always comes from the verified result, so a wrong value in the draft is never shown. The draft's prose is
    not used. Facts are deduplicated, renumbered from 1 and capped at ``MAX_REFUSAL_FACTS``.
    """
    index = _source_facts(executions)
    out: list[dict] = []
    seen: set[tuple] = set()
    for evaluation in evaluations:
        proposed = evaluation.proposed
        if not isinstance(proposed, dict) or not isinstance(proposed.get("facts"), list):
            continue
        for fact in proposed["facts"]:
            if type(fact) is not dict or not isinstance(fact.get("source_ref"), str) \
                    or not isinstance(fact.get("field"), str):
                continue
            found = index.get((fact["source_ref"], fact["field"]), [])
            match = next((item for item in found
                          if item["tool_name"] == fact.get("tool_name", item["tool_name"])
                          and item["scenario_id"] == fact.get("scenario_id", item["scenario_id"])), None)
            if match is None:
                continue
            identity = (match["tool_name"], match["scenario_id"], match["source_ref"], match["field"])
            if identity in seen:
                continue
            seen.add(identity)
            out.append({"id": len(out) + 1, **match})
            if len(out) >= MAX_REFUSAL_FACTS:
                return tuple(out)
    return tuple(out)


def _uncited_unavailable(executions: tuple[LocalToolExecution, ...], evaluation: StructuredEvaluation,
                         question: str | None, depth: str) -> LocalToolAnswer | None:
    """ "The plan does not hold this" after the retry, without a cited fact (regression 2026-12-27, S55.1).

    There is nothing to cite for missing data. Accepted only without any number that is not in the question, without a
    "no shortfall" claim and without a recommendation, so nothing about the plan's results is stated uncited.
    """
    proposed = evaluation.proposed
    segments = [seg for seg in proposed["segments"] if type(seg) is dict and type(seg.get("text")) is str]
    if (evaluation.claimed_status != "UNAVAILABLE" or proposed["answer_status"] != "UNAVAILABLE" or proposed["facts"]
            or not 1 <= len(segments) == len(proposed["segments"]) or depth not in DEPTHS
            or set(evaluation.reasons) - {"FACT_COUNT_INVALID", "FACT_SEGMENT_UNCITED"}):
        return None
    allowed = _numeric_values((), question) if isinstance(question, str) else []
    text = " ".join(seg["text"].strip() for seg in segments)
    numbers, _ = _segment_number_reasons(_checked_text(text, executions), [], [], allowed,
                                         verifiable_number_tokens(executions, question), allow_derived=False)
    if (numbers or _NEGATION_CLAIM.search(text) or real_data_claim(text) or len(text) > DEPTH_BUDGETS[depth]
            or any(seg.get("type") == "RECOMMENDATION" or seg.get("type") not in SEGMENT_TYPES for seg in segments)):
        return None
    cleaned = tuple({"type": seg["type"], "text": seg["text"].strip(), "fact_ids": []} for seg in segments)
    return LocalToolAnswer(text, executions, (), cleaned, "UNAVAILABLE", depth, (), ())


def salvage_structured_answer(executions: tuple[LocalToolExecution, ...], evaluation: StructuredEvaluation, *,
                              question: str | None, depth: str,
                              reply_language: str | None = None) -> LocalToolAnswer | None:
    """Q9: drop only the segments that cannot be verified and show the rest as PARTIAL.

    Returns None when nothing verifiable is left or a safety rule fails. The safety checks run
    with the model's own claimed status, so lowering the status cannot hide a violation.
    """
    if not evaluation.salvageable:
        return None
    proposed = evaluation.proposed
    unavailable = _uncited_unavailable(executions, evaluation, question, depth)
    if unavailable is not None:
        return unavailable
    failing, facts = _segment_failures(executions, proposed, question)
    segments = [{**seg, "fact_ids": [i for i in seg["fact_ids"] if i in facts]}
                for position, seg in enumerate(proposed["segments"]) if position not in failing]
    if not segments or not facts or (proposed["answer_status"] != "UNAVAILABLE"
                                     and not any(seg["type"] == "FACT" for seg in segments)):
        return None
    status = "PARTIAL" if proposed["answer_status"] == "ANSWERED" else proposed["answer_status"]
    cited = {i for seg in segments for i in seg["fact_ids"]}
    kept = [fact for fact_id, fact in sorted(facts.items()) if fact_id in cited] or list(facts.values())[:1]
    salvage = {"answer_status": status, "segments": segments, "facts": kept[:MAX_V2_FACTS]}
    reasons, answer = structured_answer_check(executions, salvage, question=question, depth=depth,
                                              content_depth="DIRECT", reply_language=reply_language,
                                              semantic_status=evaluation.claimed_status)
    if reasons or answer is None:
        return None
    repairs = evaluation.repairs + (("SEGMENTS_DROPPED",) if failing or len(segments) < len(proposed["segments"]) else ())
    return replace(answer, repairs=tuple(dict.fromkeys(repairs)))


_TOPIC_TERMS = (
    ("planning_summary", ("demand", "forecast", "需求", "預測")),
    ("inventory_analysis", ("inventory", "shortage", "replenish", "庫存", "短缺", "補貨")),
    ("capacity_analysis", ("capacity", "bottleneck", "產能", "瓶頸")),
    ("service_analysis", ("service", "backlog", "unmet", "服務", "積壓", "未滿足")),
    ("risk_analysis", ("risk", "風險")),
    # Coverage redesign Q4/Q11 (2026-12-08): the offline preview also reads the new sections.
    ("root_cause_evidence", ("root cause", "根因")),
    ("scenario_comparison", ("scenario comparison", "情境比較")),
    ("data_quality", ("data quality", "validation", "資料品質", "資料檢查")),
    ("system_limitations", ("limitation", "限制")),
)
_OFFLINE_FILTERS = (("product_id", re.compile(r"\bPRD-[1-9][0-9]*\b")),
                    ("plant_id", re.compile(r"\bPLT-[1-9][0-9]*\b")),
                    ("week", re.compile(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b")))


def _offline_filters(question: str) -> dict:
    """Q4/Q11: one product code, plant code or week named in the question becomes a backend filter."""
    found = {}
    for field, pattern in _OFFLINE_FILTERS:
        matches = set(pattern.findall(question))
        if len(matches) == 1:
            found[field] = matches.pop()
    return found


def select_offline_tool_calls(question: str, *, role: str, scenario: str) -> tuple[dict, ...]:
    """Deterministic, closed intent preview; this is not model tool selection."""
    if (type(question) is not str or not 1 <= len(question.strip()) <= 500
            or role not in ("PLANNER", "BUYER") or scenario not in SCENARIOS):
        raise LocalToolRejected("QUESTION_INVALID")
    lowered = question.casefold()
    sections = [section for section, words in _TOPIC_TERMS
                if any(word in lowered for word in words)]
    if len(sections) > 2:
        raise LocalToolRejected("QUESTION_UNSUPPORTED")
    if sections == ["scenario_comparison"]:
        names_and_args = [("read_planning_section", {"section": "scenario_comparison"})]
    elif "scenario" in lowered or "情境" in lowered:  # Q12: both roles may inspect another scenario.
        if len(sections) > 1:
            raise LocalToolRejected("QUESTION_UNSUPPORTED")
        sections = sections or ["service_analysis"]
        names_and_args = [("inspect_synthetic_scenario",
                           {"scenario": scenario, "section": sections[0]})]
    else:
        names_and_args = [("read_planning_section", {"section": section})
                          for section in sections]
    filters = _offline_filters(question)
    calls = []
    for index, (name, arguments) in enumerate(names_and_args, start=1):
        encoded = json.dumps({**arguments, **filters}, sort_keys=True)
        validate_local_tool_call(name, encoded, role=role, copilot=True)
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
    gateway = LocalPlanningToolGateway(review, role=role, harness=harness, copilot=True)
    return LocalToolOrchestrator(
        gateway, ScriptedOfflineFunctionProvider(calls)).run(question)


# --- Coverage redesign P2 (Owner decision Q7, 2026-12-08): several results per question ---------------
# Results of different scenarios (or different what-if inputs) reuse the same source_ref numbers. Q5 slim
# facts cite only {source_ref, field}, so each further source gets a letter suffix (s14 -> s14b) before the
# model sees it. The relabeled result is what the model reads and what the validator checks.
_GROUP_SUFFIXES = "abcdefghijklmnopqrstuvwxyz"


def namespace_execution(execution: LocalToolExecution,
                        groups: list) -> tuple[LocalToolExecution, list]:
    """Relabel source_refs so every (tool, scenario, simulation inputs) source has its own refs.

    ``groups`` is the list of source keys seen so far in this question (first source keeps plain refs).
    Returns the (possibly relabeled) execution and the updated list. Values are never changed.
    """
    if type(execution) is not LocalToolExecution or type(groups) is not list:
        raise LocalToolRejected("RESULT_INVALID")
    result = execution.result
    key = canonical_bytes({"tool": execution.tool_name, "scenario": result.get("scenario_id"),
                           "inputs": result.get("simulation_inputs")})
    groups = groups if key in groups else groups + [key]
    index = groups.index(key)
    if index >= len(_GROUP_SUFFIXES):
        raise LocalToolRejected("RESULT_INVALID")
    if index == 0:
        return execution, groups
    suffix = _GROUP_SUFFIXES[index]
    relabeled = {**result, "records": [{**record, "source_ref": record["source_ref"] + suffix}
                                       for record in result["records"]]}
    relabeled = json.loads(canonical_bytes(relabeled))
    return (LocalToolExecution(execution.call_id, execution.tool_name, execution.request_sha256,
                               hashlib.sha256(canonical_bytes(relabeled)).hexdigest(), relabeled), groups)
