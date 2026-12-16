"""Clearer refusal explanations for the web Copilot (Owner decision 2026-12-16: options O1, O2, O3, O6, O7).

``docs/web_app/COPILOT_REFUSAL_EXPLANATION_OPTIONS.md``. Display only: the verify-then-withhold rule is unchanged,
no refused AI text is shown, and nothing here calls the AI. The question is read with the engine's own
deterministic parser (``parse_requested_frame``), so the panel shows exactly what the checks compared.

``explain`` adds structured fields to ``view.refusal_details`` (the Streamlit copy stays as it is); the web words
them with ``web.copilot.refusal.*`` keys.
"""
from __future__ import annotations

import re
from typing import Any

from src.ai_copilot import metric_catalog as catalog
from src.ai_copilot.metric_catalog import METRICS, parse_requested_frame

# O1: three cause types, each with its own look in the panel.
CAUSES = {
    'ai_check': 'ai_error', 'metric': 'ai_error', 'level': 'ai_error', 'scenario': 'ai_error',
    'real_data': 'ai_error', 'generic': 'ai_error',
    'unavailable': 'not_in_data', 'future': 'not_in_data', 'no_records': 'not_in_data', 'role': 'not_in_data',
    'range': 'out_of_range',
}
# O3: which part of the system's reading the check found wrong.
MISMATCH = {'metric': 'metric', 'unavailable': 'metric', 'level': 'level', 'scenario': 'scenario', 'future': 'period'}
# O6: words the question parser recognises for each metric (they match ``metric_catalog._SYNONYMS``).
PHRASES = {
    'SERVICE_LEVEL': ('service level', '服務水準'), 'FILL_RATE': ('fill rate', '訂單滿足率'),
    'BACKLOG': ('backlog', '未滿足需求'), 'SHORTAGE': ('shortage', '短缺'),
    'UTILIZATION': ('capacity utilization', '產能利用率'), 'LOST_SALES': ('lost sales', '流失銷售'),
    'ENDING_INVENTORY': ('ending inventory', '期末庫存'), 'PRODUCTION_COVERAGE': ('production coverage', '生產覆蓋率'),
}
LEVELS = {'PLANT': ('plant', '工廠'), 'PRODUCT': ('product', '產品'), 'WEEK': ('week', '週')}


def _match(pattern: str | re.Pattern, text: str) -> str | None:
    found = pattern.search(text) if isinstance(pattern, re.Pattern) else re.search(pattern, text, re.IGNORECASE)
    return found.group(0) if found else None


def highlight(kind: str, frame: dict[str, str], question: str) -> str | None:
    """O7: the words of the question the failed check is about (marked when the question is edited)."""
    if kind == 'unavailable':
        return _match(catalog._UNAVAILABLE, question)
    if kind == 'future':
        return _match(catalog.FUTURE_PERIOD, question)
    if kind == 'metric' and frame['metric'] in PHRASES:
        pattern = next(p for key, p, _, _ in catalog._SYNONYMS if key == frame['metric'])
        return _match(pattern, question)
    if kind == 'level' and frame['aggregation'] != 'UNSPECIFIED':
        return _match(dict(catalog._AGGREGATION)[frame['aggregation']], question)
    if kind == 'scenario' and frame['scenario'] != 'UNSPECIFIED':
        return _match(re.escape(frame['scenario']).replace('_', '[ _]'), question)
    return None


def _cited_fields(details_facts: tuple[dict, ...]) -> list[str]:
    fields: list[str] = []
    for fact in details_facts:
        field = fact.get('field')
        if field in METRICS and not field.endswith(('_Numerator', '_Denominator')) and field not in fields:
            fields.append(field)
    return fields[:3]


def specific(kind: str, frame: dict[str, str], question: str, cited: list[str]) -> dict[str, Any] | None:
    """O2: the facts that make the reason concrete (worded by the web)."""
    if kind == 'metric' and frame['metric'] in PHRASES:
        return {'type': 'metric', 'asked': frame['metric'], 'cited': cited}
    if kind == 'level' and frame['aggregation'] in LEVELS:
        return {'type': 'level', 'asked': frame['aggregation']}
    if kind == 'scenario':
        return {'type': 'scenario', 'asked': None if frame['scenario'] == 'UNSPECIFIED' else frame['scenario']}
    if kind == 'future':
        return {'type': 'future', 'term': highlight(kind, frame, question)}
    if kind == 'unavailable':
        term = highlight(kind, frame, question)
        return {'type': 'unavailable', 'term': term} if term else None
    if kind == 'ai_check' and cited:
        return {'type': 'numbers', 'cited': cited}
    return None


def suggestions(kind: str, frame: dict[str, str], *, zh: bool, question: str, fallback: list[str],
                limit: int = 3) -> list[str]:
    """O6: questions built from the system's reading of the question, then the earlier code-built ones."""
    out: list[str] = []
    phrase = PHRASES.get(frame['metric'], (None, None))[1 if zh else 0]
    level = LEVELS.get(frame['aggregation'], (None, None))[1 if zh else 0]
    if phrase:
        if kind == 'future':
            out.append(f"目前規劃期間的{phrase}是多少？" if zh else f"What is the {phrase} in the current planning period?")
        else:
            if level:
                out.append(f"各{level}的{phrase}是多少？" if zh else f"What is the {phrase} by {level}?")
            out.append(f"整體的{phrase}是多少？" if zh else f"What is the overall {phrase}?")
    for text in fallback:
        out.append(text)
    unique = []
    for text in out:
        if text not in unique and text.strip() != question.strip():
            unique.append(text)
    return unique[:limit]


def explain(details: dict[str, Any] | None, exc, *, question: str, locale: str, scenario: str,
            horizon: tuple[str, str] | None) -> dict[str, Any] | None:
    """Add the cause type, the system's reading, the specifics, the marked words and better questions."""
    if details is None:
        return None
    kind = details['kind']
    frame = parse_requested_frame(question)
    cited = _cited_fields(tuple(getattr(exc, 'verified_facts', ()) or ()))
    return {
        **details,
        'cause': CAUSES.get(kind, 'ai_error'),
        'retried': bool(getattr(exc, 'retried', False)),
        'reading': {'metric': frame['metric'], 'level': frame['aggregation'],
                    'scenario': scenario if frame['scenario'] == 'UNSPECIFIED' else frame['scenario'],
                    'scenario_from_question': frame['scenario'] != 'UNSPECIFIED',
                    'period': 'FUTURE' if frame['period'] == 'FUTURE' else 'HORIZON',
                    'horizon': list(horizon) if horizon else None, 'mismatch': MISMATCH.get(kind)},
        'specific': specific(kind, frame, question, cited),
        'highlight': highlight(kind, frame, question),
        'suggestions': suggestions(kind, frame, zh=locale == 'zh-TW', question=question,
                                   fallback=list(details.get('suggestions', []))),
    }
