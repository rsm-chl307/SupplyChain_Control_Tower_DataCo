"""In-app user guide (web SCOPE W3): the Streamlit guide's nine chapters, read-only.

Copied parsing of ``dashboard/user_guide/guide_content.py`` and the navigation titles of
``guide_navigation.py`` (option A: not imported). The Markdown files under
``dashboard/user_guide/locales`` are read, never written; the client renders the Markdown as text.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from api.settings import REPO_ROOT

SECTIONS = (
    ("system_overview", "System Overview", "系統介紹"),
    ("dashboard", "Dashboard", "營運總覽"),
    ("planning", "Planning", "規劃作業"),
    ("wp1", "Operational Risk Investigation", "根因與營運風險分析"),
    ("wp2", "Scenario Comparison", "情境比較與決策分析"),
    ("ai_copilot", "AI Decision Copilot", "AI 決策輔助（Copilot）"),
    ("data_reports", "Data Management and Reports", "資料與報表"),
    ("kpi_glossary", "KPI and Terminology Glossary", "KPI 與專業詞彙"),
    ("troubleshooting", "Troubleshooting and FAQ", "常見問題與排除方式"),
)
SECTION_IDS = tuple(s[0] for s in SECTIONS)
LOCALE_FILES = {"en": "en.md", "zh-TW": "zh-TW.md"}
CONTENT_DIR = REPO_ROOT / "dashboard" / "user_guide" / "locales"
_SECTION_MARKER = re.compile(r"^<!-- section:([a-z0-9_]+) -->\s*$", re.MULTILINE)
_HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
_SUBHEADING = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)


class GuideError(ValueError):
    """The guide for a locale is missing or does not match the navigation."""


def _parse_section(section_id: str, source: str, expected_title: str) -> dict[str, Any]:
    headings = list(_HEADING.finditer(source))
    if len(headings) != 1 or headings[0].group(1).strip() != expected_title:
        raise GuideError(f"{section_id}: heading does not match navigation title")
    body = source[headings[0].end():].strip()
    subheads = list(_SUBHEADING.finditer(body))
    if not subheads:
        raise GuideError(f"{section_id}: no subsections were provided")
    introduction = body[:subheads[0].start()].strip()
    if not introduction:
        raise GuideError(f"{section_id}: introduction is empty")
    subsections = []
    for index, subhead in enumerate(subheads):
        end = subheads[index + 1].start() if index + 1 < len(subheads) else len(body)
        content = body[subhead.end():end].strip()
        if not content:
            raise GuideError(f"{section_id}: subsection {subhead.group(1)!r} is empty")
        subsections.append({"title": subhead.group(1).strip(), "markdown": content})
    return {"id": section_id, "title": expected_title, "introduction": introduction, "subsections": subsections}


@lru_cache(maxsize=4)
def load_sections(locale: str) -> tuple[dict[str, Any], ...]:
    """Complete sections for ``en`` or ``zh-TW``; never a silent fallback (guide_content.load_sections)."""
    if locale not in LOCALE_FILES:
        raise GuideError(f"Unsupported guide locale: {locale}")
    path = CONTENT_DIR / LOCALE_FILES[locale]
    if not path.is_file():
        raise GuideError(f"Missing guide translation file: {LOCALE_FILES[locale]}")
    text = path.read_text(encoding="utf-8")
    markers = list(_SECTION_MARKER.finditer(text))
    if tuple(m.group(1) for m in markers) != SECTION_IDS:
        raise GuideError("Guide section mismatch")
    titles = {sid: (zh if locale == "zh-TW" else en) for sid, en, zh in SECTIONS}
    sections = []
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        sections.append(_parse_section(marker.group(1), text[marker.end():end], titles[marker.group(1)]))
    return tuple(sections)
