"""Clarifying ambiguous planning terms before a Copilot question is sent (Owner decision 2026-12-11, item A).

Some everyday words map to more than one plan measure: "out of stock" can mean demand not delivered in its week
or no inventory at the end of the plan; "fill rate" can mean the in-week fill rate or the demand fulfillment
rate that also counts later backlog deliveries. When a question uses such a word without saying which measure
it means, the Copilot shows fixed options first. The check is deterministic code (no AI call), and every option
names a measure the plan actually has. The chosen meaning is sent with the question in plain words, so the
answer can explain the definition to the user.

Pure logic: no Streamlit, no I/O.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ClarifyOption:
    option_id: str
    label_en: str
    label_zh: str
    meaning_en: str   # Sent to the AI with the question.
    meaning_zh: str


@dataclass(frozen=True)
class AmbiguousTerm:
    term_id: str
    pattern: re.Pattern[str]      # The ambiguous word.
    specific: re.Pattern[str]     # Words that already say which measure is meant.
    prompt_en: str
    prompt_zh: str
    options: tuple[ClarifyOption, ...]  # The last option is the default ("both").


_STOCKOUT = AmbiguousTerm(
    "STOCKOUT",
    re.compile(r"缺貨|斷貨|run(?:s|ning)? out|stock[- ]?outs?|out of stock", re.IGNORECASE),
    re.compile(r"期末|當週|当周|ending|end of (?:the )?(?:plan|horizon)|in[- ]week|in (?:the|its|their) week"
               r"|未交|unfulfilled|not delivered", re.IGNORECASE),
    "\"Out of stock\" can mean two things in this plan. Which one do you mean?",
    "「缺貨」在本計畫中有兩種意思，您指的是哪一種？",
    (
        ClarifyOption("IN_WEEK", "Demand not delivered in its week", "某週交不出貨（當週未交量）",
                      "out of stock means demand not delivered in the week it arose (Current_Demand_Unfulfilled_Qty "
                      "> 0 in a week)",
                      "缺貨指某週的需求沒有在當週交付（當週未交量大於 0）"),
        ClarifyOption("ENDING", "No inventory at the end of the plan", "期末沒有庫存",
                      "out of stock means Ending_Inventory is 0 at the end of the plan",
                      "缺貨指規劃期末庫存為 0"),
        ClarifyOption("BOTH", "Both (default)", "兩者都要（預設）",
                      "out of stock covers both: demand not delivered in its week, and no inventory at the end of "
                      "the plan; report each separately",
                      "缺貨包含兩種情況：某週需求沒有在當週交付，以及規劃期末沒有庫存；請分別說明"),
    ),
)

_FILL_RATE = AmbiguousTerm(
    "FILL_RATE",
    re.compile(r"fill rate|填充率|訂單滿足率|(?<!需求)(?<!即時)滿足率", re.IGNORECASE),
    re.compile(r"in[- ]week|即時|當週|需求滿足率|demand fulfil?lment", re.IGNORECASE),
    "\"Fill rate\" can mean two measures in this plan. Which one do you mean?",
    "「滿足率／fill rate」在本計畫中有兩種算法，您指的是哪一種？",
    (
        ClarifyOption("IN_WEEK", "In-week fill rate", "當週即時滿足率",
                      "fill rate means the in-week fill rate (In_Week_Fill_Rate: delivered in the same week ÷ demand)",
                      "滿足率指當週即時滿足率（當週即交付量 ÷ 需求）"),
        ClarifyOption("HORIZON", "Demand fulfillment rate (counts later deliveries)", "需求滿足率（含之後補交）",
                      "fill rate means the demand fulfillment rate (Demand_Fulfillment_Rate, which also counts "
                      "demand delivered later from backlog within the plan)",
                      "滿足率指需求滿足率（也計入規劃期內之後補交的需求）"),
        ClarifyOption("BOTH", "Both (default)", "兩者都要（預設）",
                      "fill rate: give both the in-week fill rate and the demand fulfillment rate, and explain the "
                      "difference",
                      "滿足率：請同時列出當週即時滿足率與需求滿足率，並說明差異"),
    ),
)

AMBIGUOUS_TERMS = (_STOCKOUT, _FILL_RATE)
_BY_ID = {term.term_id: term for term in AMBIGUOUS_TERMS}


def ambiguous_term(question: str, resolved: frozenset[str] = frozenset()) -> AmbiguousTerm | None:
    """The first ambiguous term the question uses without saying which measure it means, else None.

    Terms already resolved earlier in the conversation (``resolved``) are not asked again.
    """
    text = question if isinstance(question, str) else ""
    for term in AMBIGUOUS_TERMS:
        if term.term_id in resolved:
            continue
        if term.pattern.search(text) and not term.specific.search(text):
            return term
    return None


def term(term_id: str) -> AmbiguousTerm:
    return _BY_ID[term_id]


def option(term_id: str, option_id: str) -> ClarifyOption:
    return next(o for o in _BY_ID[term_id].options if o.option_id == option_id)


def clarified_question(question: str, choices: dict[str, str], zh: bool) -> str:
    """The question with the user's chosen meanings appended in plain words (sent to the AI)."""
    meanings = [option(term_id, option_id) for term_id, option_id in choices.items()
                if term_id in _BY_ID and any(o.option_id == option_id for o in _BY_ID[term_id].options)]
    if not meanings:
        return question
    if zh:
        return question.rstrip() + "\n（使用者選擇的定義：" + "；".join(m.meaning_zh for m in meanings) + "）"
    return question.rstrip() + "\n(Meaning chosen by the user: " + "; ".join(m.meaning_en for m in meanings) + ")"
