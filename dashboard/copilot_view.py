"""Local synthetic Decision Copilot view. Fake Provider only; no paid dispatch."""
from __future__ import annotations

import json
import re
import os
from pathlib import Path
from threading import Timer
import time
from types import SimpleNamespace
import streamlit as st

from dashboard import ui_shell
from dashboard.i18n import current_locale
from src.synthetic_context import SyntheticHarness
from src.ai_brief.workflow import prepare_brief
from src.ai_brief.builder import alias_display_labels
from src.ai_copilot.provider_base import build_request, FakeProvider, ProviderResult, ProviderBlocked
from src.ai_copilot.cloud_access import (
    AccessConfigurationError, ai_access_authorized, authenticate_ai_access,
)
from src.ai_copilot.cloud_ai_service import CloudAIRejected, CloudAIService
from src.ai_copilot.clarification import ambiguous_term, clarified_question, term as clarify_term
from src.ai_copilot.cloud_question import CloudOpenAIProvider
from src.ai_copilot.credential_provider import credential_provider
from src.ai_copilot.local_tool_contracts import LocalToolRejected, WHATIF_CAPACITY_BOUNDS, WHATIF_DEMAND_BOUNDS
from src.ai_copilot.local_tool_orchestrator import run_offline_product_question
from src.ai_copilot.metric_catalog import METRICS


LABELS = {
    'title': ('Decision Copilot',
        '決策輔助'),
    'details': ('Data and verification (advanced)',
        '資料來源與驗證（進階）'),
    'suggested': ('Suggested questions',
        '建議問題'),
    'ai_question_hint': ('Ask about this plan, or pick a suggestion above.',
        '詢問此計畫，或選擇上方的建議問題。'),
    'role_planner': ('Planner',
        '規劃員'),
    'role_buyer': ('Buyer',
        '採購'),
    'whatif_plant': ('plant',
        '工廠'),
    'whatif_demand': ('demand',
        '需求'),
    'whatif_capacity': ('capacity',
        '產能'),
    'question_prefix': ('Question: ',
        '問題：'),
    'ai_sources': ('Sources',
        '來源'),
    # Owner-approved wording 2026-12-05 (Copilot item 9c).
    'scope': ('This is a portfolio demo. The Copilot reads the plan results on screen (built-in demo data or data you uploaded) and sends a summary to an external AI service. The AI never takes actions on its own, and every number in an answer is checked against the plan results.',
        '這是作品集展示版。Copilot 會讀取目前畫面上的規劃結果（內建示範資料或你上傳的資料），並把摘要傳送給外部 AI 服務。AI 不會自行執行任何動作，回答中的數字都會和規劃結果核對。'),
    'start': ('Load demo data for the AI',
        '載入 AI 使用的示範資料'),
    'scenario': ('Scenario (demo data)',
        '情境（示範資料）'),
    'close': ("Remove the AI's demo data",
        '移除 AI 使用的示範資料'),
    'prepare': ('Rebuild the analysis summary',
        '重新整理分析摘要'),
    'review': ('Full summary the AI can see',
        'AI 可看到的完整摘要'),
    'request': ('Request fingerprint',
        '送出請求的指紋碼'),
    'owner': ('Owner approval (this computer)',
        '擁有者核准（本機）'),
    'password': ('Owner password',
        '擁有者密碼'),
    'approve': ('Approve this request',
        '核准這筆請求'),
    'fake': ('Test with a simulated AI answer (free)',
        '用模擬 AI 回答測試（不計費）'),
    'status': ('Approval status',
        '核准狀態'),
    'ledger': ('Usage record status',
        '使用紀錄狀態'),
    'unavailable': ('Owner settings are not set up on this computer; preview only.',
        '這台電腦沒有擁有者設定；只能預覽。'),
    'blocked': ('The data check failed. Load the demo data again under "Data and verification".',
        '資料檢查未通過。請在「資料來源與驗證」重新載入示範資料。'),
    'validated': ('Checked suggestion preview (no numbers)',
        '已檢查的建議預覽（不含數字）'),
    'invalid': ('The simulated answer did not pass the checks, so it is not shown.',
        '模擬回答未通過檢查，因此不顯示。'),
    'ai_chat_count': ('Conversation: {n} of {max} questions. Earlier answers stay below for reference.',
        '本段對話：第 {n} / {max} 題。先前的問答保留在下方供參考。'),
    'ai_chat_new': ('New conversation', '開新對話'),
    'ai_chat_full': ('This conversation has reached {n} questions (Demo limit). Start a new conversation to ask more.',
        '本段對話已達 {n} 題（示範版上限），請按「開新對話」後再提問。'),
    'ai_rejected_drafts': ('Rejected drafts (diagnostics, not an answer)', '未通過檢查的草稿（診斷用，不是答案）'),
    'ai_rejected_drafts_note': ('Debug view only. These drafts failed the checks; their numbers are not verified.',
        '僅供除錯檢視。這些草稿未通過檢查，其中的數字未經核對。'),
    'ai_password': ('AI Access Password',
        'AI 存取密碼'),
    'ai_unlock': ('Unlock AI preview',
        '解鎖 AI 預覽'),
    'ai_denied': ('AI access denied.',
        'AI 存取遭拒。'),
    'ai_locked': ('Too many attempts; AI access is locked for a while.',
        '嘗試次數過多；AI 存取暫時鎖定。'),
    'ai_unconfigured': ('AI access is not set up; planning is still available.',
        'AI 存取尚未設定；規劃功能仍可使用。'),
    'ai_question': ('Supply chain question',
        '供應鏈問題'),
    'ai_ask': ('Ask (simulated AI)',
        '詢問（模擬 AI）'),
    'ai_ask_live': ('Ask AI',
        '詢問 AI'),
    'ai_usage': ('AI usage',
        'AI 用量'),
    'ai_estimate': ('Estimated cost set aside (USD, not the final bill)',
        '預估保留費用（美元，非實際帳單）'),
    'ai_query_invalid': ('The question or the data is not valid.',
        '問題或資料無效。'),
    'ai_input_limit': ('The question and data are too long; shorten the question.',
        '問題和資料太長；請縮短問題。'),
    'ai_output_limit': ('The AI answer was too long, so it was not used.',
        'AI 回答太長，因此未採用。'),
    'ai_config_error': ('AI is not set up; planning is still available.',
        'AI 尚未設定；規劃功能仍可使用。'),
    'ai_rate_limited': ('AI request limit reached. Please wait before trying again.',
        '已達 AI 請求限制，請稍後再試。'),
    'ai_budget_limited': ('This session has reached its AI usage limit.',
        '這次使用已達 AI 用量上限。'),
    'ai_provider_failed': ('The AI did not answer or the result was unclear; it was not retried.',
        'AI 沒有回應或結果不明確；系統未自動重試。'),
    'review_required': ('The answer has numbers that could not be checked automatically, so it is not shown.',
        '回答中有無法自動核對的數字，因此不顯示。'),
    # Q12 option A (Owner, 2026-12-10): both roles have the same data and tools; the choice only
    # changes the suggested questions.
    'tool_role': ('Viewpoint (changes the suggested questions)',
        '觀點（切換建議問題）'),
    'tool_preview': ('Look up the data directly (without AI)',
        '不經 AI，直接查詢規劃資料'),
    'tool_verified': ('Verified Planning results',
        '經驗證的規劃結果'),
    'tool_summary': ('Direct lookup summary (not written by AI)',
        '直接查詢的摘要（非 AI 撰寫）'),
    'tool_none': ('No direct lookup matches this question.',
        '這個問題沒有對應的直接查詢。'),
    'tool_unavailable': ('Direct lookup is not available for this question.',
        '這個問題無法直接查詢。'),
    'ai_real_scope': ('The AI (gpt-6-luna) reads the plan on screen through approved lookups; every number shown is checked against the plan results.',
        'AI（gpt-6-luna）透過核准的查詢讀取畫面上的計畫；畫面上每個數字都已與規劃結果核對。'),
    # Owner request 2026-12-02: always tell users that the AI can be wrong.
    'ai_may_err': ('AI can make mistakes. Numbers are checked against the Planning results, but interpretations and suggestions may be wrong or incomplete. Confirm important decisions in the Planning dashboards.',
        'AI 可能會犯錯。數字已與規劃結果核對，但解讀與建議可能有誤或不完整。重要決策請以規劃儀表板的資料確認。'),
    # Owner request 2026-12-05 (item 7): no "(numbers checked)" suffix on the heading.
    'ai_tool_answer': ('AI answer',
        'AI 回答'),
    # Coverage redesign Q6 (Owner decision 2026-12-08, P3): no inline [n] markers; sources sit in a collapsed panel.
    'ai_legend': ("Sentences marked (Interpretation) are the AI's reading, not checked facts. Open Sources to see where each number comes from.",
        '標示（解讀）的句子是 AI 的看法，不是已核對的事實。展開「來源」可查看每個數字的出處。'),
    'ai_all_checked': ('✓ All numbers checked against the planning results (calculations recomputed by code)',
        '✓ 所有數字已與規劃結果核對（計算由程式重新驗算）'),
    'ai_source_details': ('Technical details',
        '技術細節'),
    'sec_data_quality': ('Data quality', '資料品質'),
    'sec_planning_summary': ('Planning summary', '規劃摘要'),
    'sec_capacity_analysis': ('Capacity', '產能'),
    'sec_service_analysis': ('Service level', '服務水準'),
    'sec_inventory_analysis': ('Inventory and backlog', '庫存與欠單'),
    'sec_risk_analysis': ('Risk', '風險'),
    'sec_root_cause_evidence': ('Root cause evidence', '根因證據'),
    'sec_scenario_comparison': ('Scenario comparison', '情境比較'),
    'sec_system_limitations': ('System limitations', '系統限制'),
    'sec_simulation': ('What-if simulation', 'What-if 模擬'),
    # Owner request 2026-12-02: interpretation is marked with a text label, not italics.
    'ai_interpretation_tag': ('(Interpretation)',
        '（解讀）'),
    'ai_recommendations': ('Suggested next steps (not verified results)',
        '建議（非已驗證結果）'),
    'ai_checked_calcs': ('Checked calculations',
        '已驗算的計算'),
    'ai_status_partial': ('Partial answer: the exact metric, level or scenario asked for is not in the results; the closest available data is shown.',
        '部分回答：結果中沒有您詢問的確切指標、層級或情境；以下為最接近的可用資料。'),
    # Coverage redesign Q9 (Owner decision 2026-12-08): notes for answers repaired by code.
    'ai_repair_dropped': ('Part of this answer could not be checked against the plan and was removed; the rest is verified.',
        '此回答有部分內容無法與規劃結果核對，已移除；其餘內容皆已核對。'),
    'ai_repair_shortened': ('This answer was shortened to fit the length limit and may be incomplete.',
        '此回答因超過長度上限而被縮短，內容可能不完整。'),
    # Eval RB06.2/RB06.3 (fixed 2026-12-12): the note names what is actually missing.
    'ai_repair_depth': ('This answer has no interpretation and no recommendation section, so it is shown as a partial answer.',
        '此回答缺少解讀與建議段落，因此標示為部分回答。'),
    'ai_repair_no_insight': ('This answer has no interpretation section, so it is shown as a partial answer.',
        '此回答缺少解讀段落，因此標示為部分回答。'),
    'ai_repair_no_recommendation': ('This answer has no recommendation section, so it is shown as a partial answer.',
        '此回答缺少建議段落，因此標示為部分回答。'),
    # Coverage redesign Q7 (2026-12-08): a per-question ceiling stopped further data reads.
    'ai_repair_tool_limit': ('This question needed more data than one question may read, so the answer may be incomplete.',
        '這個問題需要讀取的資料超過單題上限，回答可能不完整。'),
    'ai_history_note': ('Follow-up questions use your last {n} question(s) on this page only to understand references; every number is read again.',
        '追問時會參考你在此頁的前 {n} 個問題，只用來理解指代（例如「那項產品」）；所有數字都會重新讀取。'),
    'ai_status_unavailable': ('Requested information is not available in this plan.',
        '此計畫沒有您詢問的資訊。'),
    'ai_whatif_inputs': ('What-if inputs used',
        '模擬使用的參數'),
    'ai_tool_facts': ('Plan numbers used',
        '使用的計畫數字'),
    'ai_tool_no_data': ('No plan data was used for this answer.',
        '這個回答沒有使用計畫資料。'),
    'ai_tool_labels': ('AI explanation of demo planning results; not a business decision.',
        'AI 對示範規劃結果的說明；並非業務決策。'),
    # Refusal feedback phase 1 (Owner decision 2026-12-15): no false "nothing was retried"; the code is a caption.
    'ai_rephrase': ('Could not give an answer with checked sources.',
        '無法產生來源已核對的回答。'),
    'ai_check_failed': ("The AI's explanation contained a number or calculation that could not be checked against "
                        "the plan, so the explanation is not shown, to avoid showing a wrong number.",
        'AI 的說明中有數字或計算無法與計畫結果核對，為避免顯示錯誤數字，未顯示說明。'),
    'ai_retried': ('One automatic retry was already made.', '系統已自動重試一次。'),
    'ai_try_tips': ('You can try', '可以試試'),
    'ai_refusal_facts': ('Plan numbers the AI read (copied and checked by code; the AI explanation is not shown)',
        'AI 讀到的計畫數字（由程式抄錄並核對；AI 的說明未顯示）'),
    'ai_refusal_suggest': ('Ask instead (click to put the question in the box, then press Ask):',
        '可以改問（點選後放入提問框，再按「詢問」）：'),
    'ai_error_code': ('Error code (for support): {ref}', '錯誤代碼（供支援用）：{ref}'),
    'ai_period': ('Planning period of this plan: {start} to {end}.', '本計畫的規劃期間：{start}～{end}。'),
    'ai_active_scenario': ('Active scenario: {scenario}.', '目前使用中的情境：{scenario}。'),
    'ai_monthly_budget': ('The monthly AI budget has been reached; AI is unavailable until next month. Planning remains available.',
        '本月 AI 額度已用完；下個月前無法使用 AI。規劃功能仍可使用。'),
}


def label(key: str) -> str:
    return LABELS[key][1 if current_locale() == 'zh-TW' else 0]


def label_for(key: str, locale: str) -> str:
    """Label in an explicit locale (for widget format functions bound at render time)."""
    return LABELS[key][1 if locale == 'zh-TW' else 0]


# UI/UX U3: suggested questions per role (EN, zh-TW). Each is answerable by an approved
# Planning tool in its role; the answer still goes through the full validation path.
_SUGGESTIONS = {
    'PLANNER': (("Which products are at risk in this scenario?",
                 "What is the demand fulfillment rate?",
                 "Which plant-weeks are capacity bottlenecks?",
                 "Simulate P1 with demand 1.1 and capacity 0.9."),
                ("此情境中哪些產品有風險？",
                 "需求滿足率是多少？",
                 "哪些工廠週是產能瓶頸？",
                 "模擬 P1：需求 1.1、產能 0.9。")),
    'BUYER': (("Which products have ending backlog?",
               "What is the ending inventory by product?",
               "Which products have lost sales?"),
              ("哪些產品有期末欠單？",
               "各產品的期末庫存是多少？",
               "哪些產品有流失銷售？")),
}


def _bounds_text(bounds: tuple[float, float]) -> str:
    return "–".join(f"{value:.1f}" for value in bounds)


_WHATIF_DEMAND = _bounds_text(WHATIF_DEMAND_BOUNDS)
_WHATIF_CAPACITY = _bounds_text(WHATIF_CAPACITY_BOUNDS)


# C5 (Stage 8, 2026-12-02): fixed, code-written explanations per rejection rule. The
# phase prefix (SEL_/NT_/TL_/EX_) is removed before lookup; no AI text is shown.
_REASON_GROUPS = {
    "future": ({"PERIOD_MISMATCH", "QUANTITY_FOR_UNSUPPORTED_PERIOD"},
               ("This plan has no forecast for future periods; ask about the current planning horizon.",
                "此計畫沒有未來期間的預測；請改問目前規劃期間的狀況。")),
    "unavailable": ({"STATUS_INCONSISTENT", "QUANTITY_FOR_UNAVAILABLE_METRIC"},
                    ("This plan does not contain that information (for example cost, price, lead time "
                     "or supplier data).",
                     "此計畫不含該資訊（例如成本、價格、前置時間或供應商資料）。")),
    "scenario": ({"SCENARIO_MISMATCH", "SCENARIO_MISMATCH_UNDISCLOSED"},
                 ("The answer did not clearly use the scenario you asked about; ask about the active "
                  "scenario or name the scenario explicitly.",
                  "回答未明確使用您詢問的情境；請改問目前使用中的情境，或明確指出情境名稱。")),
    "real_data": ({"REAL_DATA_CLAIM"},
                  ("The answer described this synthetic plan as real data, so it was withheld.",
                   "回答把此合成計畫描述成真實資料，因此不予顯示。")),
    "metric": ({"METRIC_SUBSTITUTION"},
               ("The answer did not use the metric you asked for, so it was withheld.",
                "回答未使用您詢問的指標，因此不予顯示。")),
    "level": ({"AGGREGATION_UNDISCLOSED"},
              ("The answer did not match the level you asked for (plant, product or week).",
               "回答與您詢問的層級（工廠、產品或週）不符。")),
    "number": ({"DERIVED_NUMBER_UNVERIFIED", "SUMMARY_UNVERIFIED_NUMBER", "NUMBER_ENTITY_MISMATCH",
                "NUMBER_UNIT_MISMATCH",
                "DERIVED_NUMBER_IN_RECOMMENDATION", "UNVERIFIED_IDENTIFIER"},
               ("A number in the answer could not be verified against the Planning results, so the "
                "answer was withheld.",
                "回答中有數字無法與規劃結果核對，因此不予顯示。")),
    # Owner decision 2026-12-12 (eval RB05.1): a "none / no" claim against a cited shortfall.
    "contradiction": ({"NEGATION_CONTRADICTS_FACT"},
                      ("The answer said there was no shortfall while the Planning results it cited show one, so "
                       "it was withheld.",
                       "回答說沒有缺口，但它引用的規劃結果顯示有缺口，因此不予顯示。")),
    "role": ({"ROLE_FORBIDDEN"},
             ("That data or tool is not available for this question.",
              "這個問題無法使用該資料或工具。")),
    # Refusal feedback phase 1 (2026-12-15): a filter that matched nothing (question-side).
    "no_records": ({"NO_MATCHING_RECORDS", "SOURCE_EMPTY_OR_OVERSIZED", "SCENARIO_SOURCE_UNAVAILABLE",
                    "SORT_FIELD_UNAVAILABLE"},
                   ("No plan records matched the product, plant, week or scenario in the question.",
                    "計畫中找不到符合問題中產品、工廠、週或情境的資料。")),
    # P3 (2026-12-10): the Copilot what-if range and filters, from the contract bounds (was the Stage 6 P1 range).
    "range": ({"ARGUMENTS_SCHEMA_INVALID", "ARGUMENTS_INVALID", "SCENARIO_ARGUMENTS_INVALID"},
              ("The request is outside the approved range: a what-if needs a plant of this plan, demand "
               f"×{_WHATIF_DEMAND}, capacity ×{_WHATIF_CAPACITY}; product, plant and week filters must use "
               "this plan's codes.",
               f"請求超出核准範圍：What-if 模擬須指定本計畫的工廠，需求 ×{_WHATIF_DEMAND}、產能 ×{_WHATIF_CAPACITY}；"
               "產品、工廠與週的篩選須使用本計畫的代碼。")),
}


def _reason_code(ref: str) -> str:
    return ref.split('_', 1)[1] if ref.split('_', 1)[0] in {'SEL', 'NT', 'TL', 'EX'} else ref


def _reason_group(ref: str | None) -> str | None:
    if not ref:
        return None
    reason = _reason_code(ref)
    return next((key for key, (codes, _) in _REASON_GROUPS.items() if reason in codes), None)


def _reason_explanation(ref: str | None) -> str | None:
    group = _reason_group(ref)
    return _REASON_GROUPS[group][1][1 if current_locale() == 'zh-TW' else 0] if group else None


# Refusal feedback phase 1 (Owner decision 2026-12-15, option A): what the user can change, per cause class.
# "ai_check" is the AI's own number check (the question is usually fine); the others are question-side or safety.
_REFUSAL_TIPS = {
    'ai_check': (("Ask for one number at a time.", "Name the product, plant or week.",
                  "To compare or add numbers, first ask for each number separately."),
                 ("一次只問一個數字。", "指定產品、工廠或週。", "需要比較或加總時，先分別問每個數字。")),
    'future': (("Ask about a week inside the planning period.",),
               ("改問規劃期間內的週。",)),
    'unavailable': (("The Copilot can read demand, capacity, backlog, inventory and service by product, plant "
                     "and week.",
                     "Production line and material results cannot be read by the Copilot yet; see the "
                     "Materials and This week pages."),
                    ("Copilot 可以讀取各產品、工廠、週的需求、產能、欠單、庫存與服務水準。",
                     "產線與物料結果 Copilot 目前讀不到，請看「物料」與「本週待辦」頁。")),
    'scenario': (("Name the scenario in the question, for example Baseline or Demand_Surge.",
                  "Or ask about the active scenario."),
                 ("在問題中寫出情境名稱，例如 Baseline 或 Demand_Surge。", "或改問目前使用中的情境。")),
    'metric': (("Use a metric name shown on the pages, for example demand fulfillment rate, ending backlog or "
                "capacity shortfall.",),
               ("使用頁面上的指標名稱，例如需求滿足率、期末欠單或產能缺口。",)),
    'level': (("Say which level you want: the whole plan, one plant, one product or one week.",),
              ("說明要的層級：整個計畫、某個工廠、某個產品或某一週。",)),
    'real_data': (("This is a synthetic demo plan; ask about the plan results, not about real market data.",),
                  ("這是合成的示範計畫；請問計畫結果，不要詢問真實市場資料。",)),
    'role': (("Switch the viewpoint (Planner or Buyer) above, or ask about data this viewpoint can read.",),
             ("切換上方的觀點（規劃員或採購），或改問此觀點可讀取的資料。",)),
    'no_records': (("Check the product, plant or week name.", "Remove one filter and ask again."),
                   ("檢查產品、工廠或週的名稱是否正確。", "拿掉一個篩選條件再問。")),
    'range': ((), ()),
    'generic': (("Ask for one number at a time.", "Name the product, plant or week."),
                ("一次只問一個數字。", "指定產品、工廠或週。")),
}
_REPHRASE_CODES = frozenset({'TOOL_SELECTION_REJECTED', 'TOOL_REJECTED', 'ANSWER_REJECTED'})


def refusal_kind(code: str, ref: str | None) -> str | None:
    """Cause class of a refused question, or None when the failure is not a refusal (budget, access, ...)."""
    if code not in _REPHRASE_CODES:
        return None
    group = _reason_group(ref)
    if group in ('number', 'contradiction'):
        return 'ai_check'
    if group is not None:
        return group
    # An unknown rule in the AI's own output (format, citation) is the AI's check, not the question.
    return 'ai_check' if ref and ref.split('_', 1)[0] in {'EX', 'NT', 'SEL'} else 'generic'


def _planning_period(review) -> tuple[str, str] | None:
    try:
        horizon = json.loads(review.canonical_json)['data_scope']['Planning_Horizon']
        return (str(horizon[0]), str(horizon[1])) if len(horizon) == 2 else None
    except Exception:  # noqa: BLE001
        return None


def refusal_suggestions(executions, facts, labels: dict, *, zh: bool, role: str, question: str,
                        limit: int = 3) -> list[str]:
    """Option C: up to ``limit`` narrower questions built by code (no AI call). First one question per cited
    plan number (its product, plant or week and its metric name), then the role's standard questions."""
    records = {}
    for execution in executions:
        for record in execution.result.get('records', ()):
            records[(execution.tool_name, record['source_ref'])] = record['values']
    out: list[str] = []
    for fact in facts:
        metric = METRICS.get(fact.get('field'))
        # Live check 2026-12-15: helper fields (ratio parts) and settings make poor questions.
        if metric is None or metric.period == 'CONFIG' or fact['field'].endswith(('_Numerator', '_Denominator')):
            continue
        values = records.get((fact.get('tool_name'), fact.get('source_ref')), {})
        entity = ' '.join(_resolve_aliases(str(values[key]), labels) for key in ('Product_Name', 'Product Card Id',
                                                                                  'Plant_ID', 'Order_Date')
                          if values.get(key) not in (None, '')
                          and not (key == 'Product Card Id' and values.get('Product_Name')))
        name = metric.zh if zh else metric.en
        if zh:
            text = f"{entity} 的{name}是多少？" if entity else f"{name}是多少？"
        else:
            text = f"What is the {name} for {entity}?" if entity else f"What is the {name}?"
        if text not in out and text.strip() != question.strip():
            out.append(text)
        if len(out) >= 2:
            break
    for text in _SUGGESTIONS.get(role, ((), ()))[1 if zh else 0]:
        if len(out) >= limit:
            break
        if text not in out and text.strip() != question.strip():
            out.append(text)
    return out[:limit]


def refusal_details(exc, *, review=None, role: str = 'PLANNER', question: str = '',
                    labels: dict | None = None, scenario: str | None = None) -> dict | None:
    """Options A+B+C for one refused question, as plain data kept in the chat log (no Streamlit calls).

    ``fact_groups`` holds only plan numbers copied by code from the tool results (``exc.verified_facts``); the
    refused AI text is never included.
    """
    kind = refusal_kind(exc.code, getattr(exc, 'ref', None))
    if kind is None:
        return None
    zh = current_locale() == 'zh-TW'
    labels = labels or {}
    context = []
    if kind == 'future' and review is not None:
        period = _planning_period(review)
        if period:
            context.append(label('ai_period').format(start=period[0], end=period[1]))
    if kind == 'scenario' and scenario:
        context.append(label('ai_active_scenario').format(scenario=scenario))
    # Live check 2026-12-15: only plan metrics are listed; row descriptors (level, policy, date fields) are noise.
    facts = tuple(fact for fact in getattr(exc, 'verified_facts', ()) or () if fact.get('field') in METRICS)
    executions = tuple(getattr(exc, 'executions', ()) or ())
    def field_name(field):  # Live check 2026-12-15: plain metric names instead of raw field names.
        metric = METRICS.get(field)
        return (metric.zh if zh else metric.en) if metric else field
    groups = (source_groups(SimpleNamespace(executions=executions, facts=facts), labels, field_name)
              if facts else [])
    return {'kind': kind, 'tips': list(_REFUSAL_TIPS[kind][1 if zh else 0]), 'context': context,
            'ref': getattr(exc, 'ref', None), 'fact_groups': groups,
            'suggestions': refusal_suggestions(executions, facts, labels, zh=zh, role=role, question=question)}


def _debug_view() -> bool:
    """Rejected-draft diagnostics are shown only with the ``copilot_debug=1`` URL parameter (Owner request
    2026-12-11, for evaluation runs); the caller is already behind the AI unlock."""
    try:
        return st.query_params.get('copilot_debug') == '1'
    except Exception:  # noqa: BLE001
        return False


def rejection_diagnostic_lines(diagnostics) -> list[str]:
    """Plain text lines for the debug view: per attempt the reasons, then per segment the failing tokens."""
    lines = []
    for attempt, item in enumerate(diagnostics, 1):
        lines.append(f"Attempt {attempt}: reasons {', '.join(item.get('reasons') or []) or '-'}"
                     f" · claimed {item.get('claimed_status')}")
        for number, seg in enumerate(item.get('segments') or [], 1):
            verdict = ', '.join(seg['reasons']) or 'ok'
            lines.append(f"  [{number}] {seg['type']} · {verdict}"
                         + (f" · failing: {', '.join(seg['offending'])}" if seg['offending'] else '')
                         + (f" · unknown fact ids: {seg['unknown_fact_ids']}" if seg['unknown_fact_ids'] else ''))
            lines.append(f"      text: {seg['text']}")
            if seg['cited']:
                lines.append(f"      cited: {'; '.join(seg['cited'])}")
    return lines


def _render_rejection_diagnostics(exc: CloudAIRejected) -> None:
    diagnostics = getattr(exc, 'diagnostics', ())
    if not diagnostics or not _debug_view():
        return
    with st.expander(label('ai_rejected_drafts')):
        st.caption(label('ai_rejected_drafts_note'))
        st.code('\n'.join(rejection_diagnostic_lines(diagnostics)), language=None, wrap_lines=True)


def _ai_failure_message(exc: CloudAIRejected) -> str:
    """User-facing failure text (never content). Refusal feedback phase 1 (Owner decision 2026-12-15): the cause
    sentence by class, and the retry only when one was made; the rule code is shown separately as a caption."""
    kind = refusal_kind(exc.code, getattr(exc, 'ref', None))
    if kind is None:
        return _ai_failure_label(exc.code)
    if kind == 'ai_check':
        message = label('ai_check_failed')
    else:
        message = _reason_explanation(getattr(exc, 'ref', None)) or label('ai_rephrase')
    if getattr(exc, 'retried', False):
        message += ' ' + label('ai_retried')
    return message


def _set_question(text: str) -> None:
    st.session_state['copilot_question'] = text


def _render_refusal(details: dict | None, *, key: str, latest: bool) -> None:
    """Options A+B+C under a refused question: what to change, the checked plan numbers, narrower questions."""
    if not details:
        return
    for line in details.get('context') or ():
        st.caption(line)
    if details.get('tips'):
        st.markdown('**' + _md(label('ai_try_tips')) + '**\n' + '\n'.join('- ' + _md(tip) for tip in details['tips']))
    if details.get('fact_groups'):
        st.caption(label('ai_refusal_facts'))
        for section, lines in details['fact_groups']:
            name = 'sec_' + section
            st.markdown('**' + _md(label(name) if name in LABELS else section or label('ai_tool_facts')) + '**')
            st.text('\n'.join(lines))
    if latest and details.get('suggestions'):
        st.caption(label('ai_refusal_suggest'))
        for number, text in enumerate(details['suggestions']):
            st.button(text, key=f'{key}_suggest_{number}', on_click=_set_question, args=(text,),
                      icon=':material/subdirectory_arrow_right:')
    if details.get('ref'):
        st.caption(label('ai_error_code').format(ref=details['ref']))


def _ai_failure_label(code: str) -> str:
    if code in {'DUPLICATE_OR_TOO_FAST', 'RATE_LIMIT_EXCEEDED', 'PROVIDER_RATE_LIMIT'}:
        return label('ai_rate_limited')
    if code == 'USAGE_BUDGET_EXCEEDED':
        return label('ai_budget_limited')
    if code == 'ACCESS_DENIED':
        return label('ai_denied')
    if code == 'MONTHLY_BUDGET_REACHED':
        return label('ai_monthly_budget')
    if code in {'TOOL_SELECTION_REJECTED', 'TOOL_REJECTED', 'ANSWER_REJECTED'}:
        return label('ai_rephrase')
    if code == 'INPUT_LIMIT_EXCEEDED':
        return label('ai_input_limit')
    if code == 'OUTPUT_LIMIT_EXCEEDED':
        return label('ai_output_limit')
    if code in {'CONFIGURATION_UNAVAILABLE', 'MISSING_API_KEY', 'INVALID_CONFIGURATION',
                'AUTHENTICATION_FAILURE'}:
        return label('ai_config_error')
    if code == 'CONTEXT_INVALID':
        return label('ai_query_invalid')
    return label('ai_provider_failed')


def ai_settings():
    """Resolve Cloud configuration only after a user submits the password."""
    return st.secrets


@st.cache_resource
def cloud_ai_service() -> CloudAIService:
    """Share only process-local limits; no credential or business data is cached."""
    return CloudAIService()


def cloud_question_execute(review, settings):
    """Select the backend provider explicitly; the default remains Fake."""
    if settings.get('AI_REAL_PROVIDER_ENABLED', False) is True:
        return CloudOpenAIProvider(
            credential_provider('streamlit_cloud', secrets=settings), review,
            enabled=True).execute
    return lambda bound: FakeProvider(fake_result(review, bound.question)).execute(
        bound.provider_request)


def _submit_ai_access() -> None:
    """Verify during the callback, then remove the password before rendering."""
    password = st.session_state.get('copilot_ai_password', '')
    now = time.time()
    st.session_state.pop('_ai_access_feedback', None)
    try:
        settings = ai_settings()
        allowed = authenticate_ai_access(password, settings, st.session_state, now=now)
    except AccessConfigurationError:
        st.session_state['_ai_access_feedback'] = 'ai_unconfigured'
        allowed = False
    finally:
        st.session_state.pop('copilot_ai_password', None)
    if allowed:
        st.session_state.pop('_ai_access_feedback', None)
    elif st.session_state.get('_ai_access_feedback') != 'ai_unconfigured':
        st.session_state['_ai_access_feedback'] = (
            'ai_locked' if st.session_state.get('_ai_access_locked_until', 0) > now else 'ai_denied'
        )


def _clear_expired_ai_context() -> None:
    """Remove prior advisory state when authentication is no longer valid."""
    timer = st.session_state.pop('copilot_cleanup_timer', None)
    if timer is not None:
        timer.cancel()
    harness = st.session_state.pop('copilot_harness', None)
    if harness is not None:
        try:
            harness.close()
        except (OSError, ValueError):
            pass
    for key in ('copilot_context', 'copilot_outcome', 'copilot_request',
                'copilot_approval_ref', 'copilot_result', 'copilot_chat', 'copilot_last_usage',
                'copilot_tool_result', 'copilot_tool_context_id', 'copilot_tool_question',
                '_copilot_tool_role', 'copilot_ai_tool_answer', 'copilot_ai_tool_key', 'copilot_ai_tool_history',
                'copilot_brief_context_signature', 'copilot_chat_log', 'copilot_clarify_choices',
                'copilot_clarify_pending'):
        st.session_state.pop(key, None)


def _clear_tool_state() -> None:
    # The Q8 history ('copilot_ai_tool_history') is keyed by Context and role, so it is kept here.
    st.session_state.pop('copilot_tool_result', None)
    st.session_state.pop('copilot_tool_context_id', None)
    st.session_state.pop('copilot_tool_question', None)
    st.session_state.pop('copilot_ai_tool_answer', None)
    st.session_state.pop('copilot_ai_tool_key', None)


_HISTORY_ANSWER_CHARS = 400  # Matches stage6_local_validation.MAX_HISTORY_ANSWER_CHARS.


def _history_summary(answer) -> str:
    """Q8: a short answer text for the next question's history (FACT and INSIGHT text only, no facts)."""
    if answer.segments:
        text = ' '.join(s['text'] for s in answer.segments if s['type'] in ('FACT', 'INSIGHT'))
    else:
        text = answer.summary
    text = ' '.join(text.split())
    # Owner decision 2026-12-10: a what-if answer records its verified parameters first, so a follow-up
    # ("and P1 at -10% at the same time") can build on them instead of starting from ×1.0.
    inputs = [e.result['simulation_inputs'] for e in getattr(answer, 'executions', ())
              if isinstance(e.result.get('simulation_inputs'), dict)]
    if inputs:
        prefix = ' '.join(f"[What-if run: plant_id {i['plant_id']}, demand_multiplier {i['demand_multiplier']}, "
                          f"capacity_multiplier {i['capacity_multiplier']}]" for i in inputs[-2:])
        text = prefix + ' ' + text
    return text if len(text) <= _HISTORY_ANSWER_CHARS else text[:_HISTORY_ANSWER_CHARS - 1].rstrip() + '…'


def _tool_history(context, role: str) -> tuple[tuple[str, str], ...]:
    """The last three answered questions for this Context and role (Owner decision Q8)."""
    entries = st.session_state.get('copilot_ai_tool_history', [])
    return tuple((item['question'], item['summary']) for item in entries
                 if item['key'] == (context.signature, role))[-3:]


# Refusals before any AI request (pacing, limits, access, configuration): shown once, not kept as chat turns.
_NOT_SENT_CODES = frozenset({'DUPLICATE_OR_TOO_FAST', 'RATE_LIMIT_EXCEEDED', 'PROVIDER_RATE_LIMIT',
                             'USAGE_BUDGET_EXCEEDED', 'MONTHLY_BUDGET_REACHED', 'ACCESS_DENIED', 'CONTEXT_INVALID',
                             'CONFIGURATION_UNAVAILABLE', 'MISSING_API_KEY', 'INVALID_CONFIGURATION',
                             'AUTHENTICATION_FAILURE'})
MAX_CHAT_TURNS = 10  # Owner decision 2026-12-11: Demo conversations hold 10 questions to save tokens.


def _chat_key(context, role: str):
    return (context.signature, role)


def _chat_log(context, role: str) -> list[dict]:
    """The questions and answers of this conversation (plan and role), oldest first; this session only."""
    return st.session_state.get('copilot_chat_log', {}).get(_chat_key(context, role), [])


def _append_chat(context, role: str, entry: dict) -> None:
    logs = st.session_state.setdefault('copilot_chat_log', {})
    logs[_chat_key(context, role)] = (logs.get(_chat_key(context, role), []) + [entry])[-MAX_CHAT_TURNS:]


def _new_conversation(context, role: str) -> None:
    """Start over: clears this conversation's log, the AI history and the chosen term meanings."""
    key = _chat_key(context, role)
    st.session_state.get('copilot_chat_log', {}).pop(key, None)
    st.session_state.get('copilot_clarify_choices', {}).pop(key, None)
    st.session_state['copilot_ai_tool_history'] = [item for item in st.session_state.get('copilot_ai_tool_history', [])
                                                   if item['key'] != key]
    st.session_state.pop('copilot_clarify_pending', None)
    st.session_state.pop('copilot_ai_tool_answer', None)
    st.session_state.pop('copilot_ai_tool_key', None)


def render_chat_log(context, review, role: str) -> None:
    """Chat room (Owner decision 2026-12-11): every earlier question and answer stays visible, so a follow-up
    can refer to them. Showing them makes no AI call; only the last three short summaries go to the AI."""
    log = _chat_log(context, role)
    if not log:
        return
    head, button = st.columns([4, 1])
    head.caption(label('ai_chat_count').format(n=len(log), max=MAX_CHAT_TURNS))
    if button.button(label('ai_chat_new'), key='copilot_chat_new', icon=':material/refresh:'):
        _new_conversation(context, role)
        st.rerun()
    for number, entry in enumerate(log):
        with st.chat_message('user'):
            st.markdown(_md(entry['question']))
        with st.chat_message('assistant'):
            if entry.get('answer') is not None:
                _render_tool_answer(entry['answer'], review)
            else:
                st.error(entry['error'])
                _render_refusal(entry.get('refusal'), key=f'copilot_refusal_{number}', latest=number == len(log) - 1)
                _render_rejection_diagnostics(SimpleNamespace(diagnostics=entry.get('diagnostics', ())))


def _clarified_for_sending(context, role: str, key, question: str, asked: bool) -> str | None:
    """Item A (Owner decision 2026-12-11): ask which meaning an ambiguous term has before the AI is called.

    Returns the question to send (with the chosen meanings in plain words), or None when nothing is sent in
    this run. The options are fixed in src/ai_copilot/clarification.py; no AI call is made to ask. A term
    answered once is not asked again for the same plan and role; pressing Ask again chooses the default (both).
    """
    zh = current_locale() == 'zh-TW'
    store = st.session_state.setdefault('copilot_clarify_choices', {})
    choices = store.setdefault((context.signature, role), {})
    pending = st.session_state.get('copilot_clarify_pending')
    if pending is not None and pending['key'] != key:
        st.session_state.pop('copilot_clarify_pending', None)
        pending = None
    chosen = None
    if pending is not None:
        item = clarify_term(pending['term'])
        st.info(item.prompt_zh if zh else item.prompt_en, icon=':material/help:')
        columns = st.columns(len(item.options))
        for column, choice in zip(columns, item.options):
            if column.button(choice.label_zh if zh else choice.label_en,
                             key=f'copilot_clarify_{item.term_id}_{choice.option_id}'):
                chosen = choice.option_id
        if asked and chosen is None:
            chosen = item.options[-1].option_id  # Ask again: the default, both meanings.
        if chosen is None:
            return None
        choices[item.term_id] = chosen
        st.session_state.pop('copilot_clarify_pending', None)
        asked = True
    if not asked:
        return None
    unclear = ambiguous_term(question, frozenset(choices))
    if unclear is not None:
        st.session_state['copilot_clarify_pending'] = {'key': key, 'term': unclear.term_id}
        st.rerun()
    used = {term_id: option_id for term_id, option_id in choices.items()
            if clarify_term(term_id).pattern.search(question)}
    return clarified_question(question.strip(), used, zh)


def _real_tool_section(harness, context, review, role: str, question: str) -> None:
    """Real-model tool loop (Stage 7 WP7.2/7.5); only shown when the real provider is enabled."""
    st.caption(label('ai_real_scope'))
    key = (context.signature, role, question.strip())
    history = _tool_history(context, role)
    if history:
        st.caption(label('ai_history_note').format(n=len(history)))
    full = len(_chat_log(context, role)) >= MAX_CHAT_TURNS
    if full:
        st.warning(label('ai_chat_full').format(n=MAX_CHAT_TURNS))
    asked = st.button(label('ai_ask_live'), key='copilot_ask_live', type='primary', icon=':material/send:',
                      disabled=full)
    sent = _clarified_for_sending(context, role, key, question, asked)
    if sent is not None:
        st.session_state.pop('copilot_ai_tool_answer', None)
        st.session_state.pop('copilot_ai_tool_key', None)
        try:
            with st.spinner(label('ai_ask_live')):
                answer = cloud_ai_service().ask_with_tools(
                    st.session_state, ai_settings(), review, harness, role, sent,
                    prior_turns=history)
            st.session_state['copilot_ai_tool_answer'] = answer
            st.session_state['copilot_ai_tool_key'] = key
            _append_chat(context, role, {'question': question.strip()[:500], 'answer': answer})
            summary = _history_summary(answer.answer)
            if summary:
                entries = [item for item in st.session_state.get('copilot_ai_tool_history', [])
                           if item['key'] == (context.signature, role)]
                st.session_state['copilot_ai_tool_history'] = entries[-2:] + [
                    {'key': (context.signature, role), 'question': question.strip()[:500], 'summary': summary}]
        except CloudAIRejected as exc:
            if exc.code in _NOT_SENT_CODES:
                st.error(_ai_failure_message(exc))  # Nothing reached the AI: not a chat turn.
                return
            try:
                details = refusal_details(exc, review=review, role=role, question=question.strip(),
                                          labels=_alias_labels(review), scenario=context.scenario)
            except Exception:  # noqa: BLE001  The plain message is still shown.
                details = None
            _append_chat(context, role, {'question': question.strip()[:500], 'error': _ai_failure_message(exc),
                                         'refusal': details, 'diagnostics': getattr(exc, 'diagnostics', ())})
        st.rerun()  # The chat log above the question box shows the new turn.


def _render_tool_answer(answer, review) -> None:
    """One verified AI answer inside an assistant chat message."""
    st.subheader(label('ai_tool_answer'))
    labels = _alias_labels(review)
    if answer.answer.segments:
        _render_structured_answer(answer.answer, labels)
    else:
        st.text(_resolve_aliases(answer.answer.summary, labels))
    if answer.answer.executions:
        for execution in answer.answer.executions:
            inputs = execution.result.get('simulation_inputs')
            if isinstance(inputs, dict):
                # Show the exact verified parameters so a substituted value is visible.
                st.caption(f"{label('ai_whatif_inputs')}: {label('whatif_plant')} {_resolve_aliases(str(inputs['plant_id']), labels)}"
                           f" · {label('whatif_demand')} ×{inputs['demand_multiplier']}"
                           f" · {label('whatif_capacity')} ×{inputs['capacity_multiplier']}")
        _render_sources(answer.answer, labels)
    else:
        st.info(label('ai_tool_no_data'))
    st.caption(label('ai_tool_labels'))
    st.caption(label('ai_may_err'))
    # Owner request 2026-12-05 (item 8): token usage and cost estimate are no longer shown.


_MARKDOWN_SPECIAL = set('\\`*_{}[]()#+-.!|$<>~')


def _md(text: str) -> str:
    """Escape model text so it renders literally (no markdown, links or LaTeX)."""
    return ''.join('\\' + char if char in _MARKDOWN_SPECIAL else char for char in text)


# ASCII boundaries: \b fails next to CJK text ("PLT-1有…"), found in the live evaluation 2026-12-10.
_ALIAS_TOKEN = re.compile(r'(?<![A-Za-z0-9_-])(?:PRD|PLT)-[1-9][0-9]*(?![A-Za-z0-9_])')


def _alias_labels(review) -> dict:
    """Display names for Copilot-profile aliases (Owner item B, 2026-12-05); empty for the compact profile."""
    try:
        return alias_display_labels(review._draft._bundle, review._draft.profile)
    except Exception:
        return {}


def _resolve_aliases(text: str, labels: dict) -> str:
    return _ALIAS_TOKEN.sub(lambda match: labels.get(match.group(0), match.group(0)), text) if labels else text


# Owner request 2026-12-10: answer text shows at most two decimals. A bare decimal number with more decimals
# (not part of a date, identifier or version) is rounded for display; validation already passed on the full value.
_LONG_DECIMAL = re.compile(r"(?<![\w.\-/])(-?[0-9]+\.[0-9]{3,})(?![\w\-/]|\.[0-9A-Za-z])")


def _two_decimals(text: str) -> str:
    """Round bare numbers with three or more decimals to two decimals, keeping the rest of the text."""
    return _LONG_DECIMAL.sub(lambda m: f"{float(m.group(1)):.2f}", text)


_ROW_KEYS = ('Product Card Id', 'Product_Name', 'Plant_ID', 'Order_Date', 'Check_ID', 'Metric_ID', 'Cohort_ID')


def _fact_value(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    return f"{value:.2f}".rstrip('0').rstrip('.') if isinstance(value, float) else str(value)


def source_groups(answer, labels: dict | None = None, field_name=None) -> list[tuple[str, list[str]]]:
    """Q6 (P3): cited numbers grouped by Brief section, in answer order, each as one readable line.

    Pure (no Streamlit) so it can be tested. A line reads "[n] row · field: value"; the row names the
    product, plant, week or check of the cited record, and the scenario when the answer used several.
    """
    labels = labels or {}
    records: dict[tuple[str, str], tuple[str, dict, str]] = {}
    for execution in answer.executions:
        result = execution.result
        section = 'simulation' if result.get('simulation_inputs') is not None else result.get('section', '')
        for record in result.get('records', ()):
            records[(execution.tool_name, record['source_ref'])] = (section, record['values'], result['scenario_id'])
    scenarios = {result_scenario for _, _, result_scenario in records.values()}
    groups: dict[str, list[str]] = {}
    for fact in answer.facts:
        section, values, scenario = records.get((fact.get('tool_name'), fact.get('source_ref')), ('', {}, ''))
        row = [_resolve_aliases(str(values[key]), labels) for key in _ROW_KEYS
               if values.get(key) not in (None, '') and not (key == 'Product_Name' and 'Product Card Id' in values)]
        if len(scenarios) > 1 and scenario:
            row.insert(0, scenario)
        line = (f"[{fact.get('id')}] " + (' · '.join(row) + ' · ' if row else '')
                + f"{field_name(fact.get('field')) if field_name else fact.get('field')}: "
                + _fact_value(fact.get('value')))
        groups.setdefault(section, []).append(line)
    return list(groups.items())


def _render_sources(answer, labels: dict) -> None:
    """Q6 (P3): the "✓ all numbers checked" note and a collapsed Sources panel grouped by section."""
    if answer.facts:
        st.caption(label('ai_all_checked'))
    with st.expander(f"{label('ai_sources')} ({len(answer.facts)})", expanded=False, icon=':material/source:'):
        for section, lines in source_groups(answer, labels):
            key = 'sec_' + section
            st.markdown('**' + _md(label(key) if key in LABELS else section or label('ai_tool_facts')) + '**')
            st.text('\n'.join(lines))
        if answer.derivations:
            st.caption(label('ai_checked_calcs'))
            st.text('\n'.join(answer.derivations))
        # Technical provenance (lookup, Run, Context) is kept for audit, not in the answer.
        st.caption(label('ai_source_details') + ': ' + ' | '.join(
            execution.tool_name + ' · Run ' + execution.result['run_id'] + ' · Scenario '
            + execution.result['scenario_id'] + ' · Context ' + execution.result['context_id']
            + ' · section ' + execution.result['section'] for execution in answer.executions))


def _repair_note_keys(repairs: set) -> list[str]:
    """Label keys of the notes for code repairs, in display order. The depth note names what is actually missing
    (eval RB06.2/RB06.3, fixed 2026-12-12: it said the interpretation was missing when only the recommendation
    was)."""
    missing = frozenset(repairs & {'INSIGHT_MISSING', 'RECOMMENDATION_MISSING'})
    depth_key = {frozenset({'INSIGHT_MISSING'}): 'ai_repair_no_insight',
                 frozenset({'RECOMMENDATION_MISSING'}): 'ai_repair_no_recommendation'}.get(missing, 'ai_repair_depth')
    return [key for key, codes in (
        ('ai_repair_dropped', {'SEGMENTS_DROPPED'}),
        ('ai_repair_shortened', {'ANSWER_SHORTENED'}),
        (depth_key, {'INSIGHT_MISSING', 'RECOMMENDATION_MISSING'}),
        ('ai_repair_tool_limit', {'TOOL_LIMIT_REACHED'})) if repairs & codes]


def _render_structured_answer(answer, labels: dict | None = None) -> None:
    """Prose answer (Stage 8 v2): facts plain, interpretation prefixed with a text label
    (no italics, Owner request 2026-12-02), [n] fact markers,
    recommendations listed separately as not verified. Aliases are shown as product/plant names."""
    labels = labels or {}
    repairs = set(getattr(answer, 'repairs', ()) or ())
    notes = [label(key) for key in _repair_note_keys(repairs)]
    for note in notes:
        st.caption(note)
    if answer.answer_status == 'PARTIAL' and not notes:
        st.caption(label('ai_status_partial'))
    elif answer.answer_status == 'UNAVAILABLE':
        st.caption(label('ai_status_unavailable'))
    parts = []
    recommendations = []
    for segment in answer.segments:
        # Q6 (P3): no inline [n] markers; the Sources panel below lists every cited number.
        text = _md(_resolve_aliases(_two_decimals(segment['text']), labels))
        if segment['type'] == 'RECOMMENDATION':
            recommendations.append(text)
        elif segment['type'] == 'INSIGHT':
            parts.append(_md(label('ai_interpretation_tag')) + ' ' + text)
        else:
            parts.append(text)
    if parts:
        st.markdown(' '.join(parts))
    if recommendations:
        st.markdown('**' + _md(label('ai_recommendations')) + ':** ' + ' · '.join(recommendations))
    st.caption(label('ai_legend'))


def _ai_access() -> bool:
    now = time.time()
    # Secrets are read only once this session holds an unlock grant (ai_settings: "only after a user submits the
    # password"). Without a grant the check is False anyway; skipping the read keeps the planning pages, which
    # show the Copilot panel since the UI redesign, from touching Cloud Secrets (test_stage8_local_runtime).
    if '_ai_access_grant' in st.session_state and ai_access_authorized(st.session_state, ai_settings(), now=now):
        return True
    if any(key in st.session_state for key in ('copilot_harness', 'copilot_chat', 'copilot_result')):
        _clear_expired_ai_context()
    st.session_state.pop('_ai_access_until', None)
    st.session_state.pop('_ai_access_grant', None)
    st.session_state.pop('_ai_access_nonce', None)
    if st.session_state.get('_ai_access_locked_until', 0) > now:
        st.warning(label('ai_locked'))
        return False
    feedback = st.session_state.pop('_ai_access_feedback', None)
    if feedback in {'ai_denied', 'ai_unconfigured'}:
        st.warning(label(feedback))
    with st.form('copilot_ai_access', clear_on_submit=True):
        st.text_input(label('ai_password'), type='password', key='copilot_ai_password')
        st.form_submit_button(label('ai_unlock'), on_click=_submit_ai_access)
    return False


def local_owner_gate() -> object | None:
    """Default-deny local preview gate; environment flags are not identity."""
    if (os.environ.get('COPILOT_LOCAL_OWNER_MODE') != '1'
            or os.environ.get('STREAMLIT_SHARING_MODE')
            or st.get_option('server.address') not in {'127.0.0.1', 'localhost', '::1'}):
        return None
    path = os.environ.get('COPILOT_LEDGER_PATH')
    if not path or not Path(path).is_absolute():
        return None
    try:
        from dashboard.copilot_local_gate import create_local_gate
    except ModuleNotFoundError:
        return None
    return create_local_gate(path)


def fake_result(review, question: str | None = None) -> ProviderResult:
    """Fixed advisory text with a copied evidence slot; no calculation or tool."""
    brief = review.verify()
    ref = brief['run_context']['source_ref']
    capacity = brief['capacity_analysis']['records'][0]
    capacity_source = next(source for source in brief['source_manifest']
                           if source['source_ref_id'] == capacity['source_ref'])
    capacity_slot = {'source_ref_id': capacity['source_ref'], 'field_name': 'Capacity_Utilization',
                     'value': capacity['values']['Capacity_Utilization'], 'unit': 'ratio',
                     'grain': capacity_source['native_grain']}
    topic = None
    if question is not None:
        lowered = question.lower()
        if any(word in lowered for word in ('capacity', 'bottleneck', '產能', '瓶頸')):
            topic = 'capacity_analysis'
        elif any(word in lowered for word in ('service', '服務')):
            topic = 'service_analysis'
        elif any(word in lowered for word in ('inventory', 'replenish', '庫存', '補貨')):
            topic = 'inventory_analysis'
        elif any(word in lowered for word in ('demand', '需求')):
            topic = 'risk_analysis'
        elif any(word in lowered for word in ('root cause', '根因')):
            topic = 'root_cause_evidence'
        elif any(word in lowered for word in ('scenario', '情境')):
            topic = 'scenario_comparison'
    data = {
        'response_version': '1.0', 'brief_digest': review.content_digest,
        'executive_assessment': {'summary': 'Review the bounded synthetic evidence.',
                                 'principal_concern': 'Evidence requires human interpretation.',
                                 'evidence_refs': [ref]},
        'key_findings': [{'finding_id': 'F1', 'description': 'Capacity deserves review.',
                          'evidence_refs': [capacity['source_ref']],
                          'numerical_evidence': [capacity_slot],
                          'potential_operational_impact': 'Potential service pressure.',
                          'severity': 'Medium',
                          'severity_rationale': 'Published capacity evidence.'}],
        'root_cause_interpretation': {key: [] for key in
                                      ('observed_facts', 'system_identified_drivers',
                                       'ai_interpretations', 'unverified_hypotheses', 'missing_evidence')},
        'recommendations': [], 'decision_trade_offs': [], 'further_investigation': [],
        'limitations_and_confidence': {'data_completeness': 'Bounded synthetic evidence.',
                                       'evidence_quality': 'Validated published fixture.',
                                       'directly_supported_conclusions': [], 'inferences': [],
                                       'unsupported_questions': [], 'confidence': 'Limited',
                                       'confidence_rationale': 'Offline fixture only.'}}
    if question is not None:
        section = brief.get(topic, {}) if topic else {}
        records = section.get('records', []) if isinstance(section, dict) else []
        if records:
            evidence_ref = records[0]['source_ref']
            data['executive_assessment'] = {
                'summary': 'The requested topic has bounded synthetic evidence for review.',
                'principal_concern': 'This Fake Provider cannot establish a business conclusion.',
                'evidence_refs': [evidence_ref],
            }
            data['key_findings'] = [{
                'finding_id': 'F1', 'description': 'Inspect the cited analytical record.',
                'evidence_refs': [evidence_ref], 'numerical_evidence': [],
                'potential_operational_impact': 'Further interpretation requires validated analysis.',
                'severity': 'Low', 'severity_rationale': 'Synthetic preview only.',
            }]
        else:
            data['executive_assessment'] = {
                'summary': 'The requested topic lacks sufficient validated evidence.',
                'principal_concern': 'No supported conclusion can be made.',
                'evidence_refs': [ref],
            }
            data['key_findings'] = []
            data['limitations_and_confidence']['unsupported_questions'] = [
                'The requested analysis is unavailable in this validated Brief.'
            ]
    return ProviderResult('SUCCEEDED', json.dumps(data, sort_keys=True).encode())


def create_temporary_context(*, scenario: str = 'Baseline', cleanup_after_seconds: float = 305.0,
                             fixture_id: str = 'v1_1'):
    """Own one pinned fixture Run (or a copy of the uploaded published Run); expire and remove it."""
    if cleanup_after_seconds <= 300:
        raise ValueError('Cleanup must follow Context expiry')
    if fixture_id.startswith('published_run:'):
        harness = SyntheticHarness(fixture_id='published_run', run_dir=Path(fixture_id.split(':', 1)[1]))
    else:
        harness = SyntheticHarness(fixture_id=fixture_id)
    try:
        context = harness.issue(scenario)
        timer = Timer(cleanup_after_seconds, harness.close)
        timer.daemon = True
        timer.start()
        return harness, context, timer
    except BaseException:
        harness.close()
        raise


def render_validated(response: dict) -> None:
    """Render only P1-validated content; numbers come from evidence slots."""
    st.success(label('validated'))
    assessment = response['executive_assessment']
    st.subheader('Assessment / 評估')
    st.text(assessment['summary'])
    st.text(assessment['principal_concern'])
    st.caption('Evidence / 依據: ' + ', '.join(assessment['evidence_refs']))
    for key, title in [('observed_facts', 'Observed facts / 已觀察事實'),
                       ('system_identified_drivers', 'Deterministic findings / 系統判定'),
                       ('ai_interpretations', 'AI interpretations / AI 解讀'),
                       ('unverified_hypotheses', 'Unverified hypotheses / 待驗證假設'),
                       ('missing_evidence', 'Missing evidence / 缺少證據')]:
        st.subheader(title)
        for item in response['root_cause_interpretation'][key]:
            st.text(item['text'])
            st.caption('Evidence / 依據: ' + ', '.join(item['evidence_refs']))
    st.subheader('Advisory findings / 建議性發現')
    for finding in response['key_findings']:
        st.caption('Finding / 發現: ' + finding['finding_id'])
        st.text(finding['description'])
        st.caption('Evidence / 依據: ' + ', '.join(finding['evidence_refs']))
        st.caption('Advisory severity / 建議性嚴重程度: ' + finding['severity'])
        st.text(finding['severity_rationale'])
        st.text(finding['potential_operational_impact'])
        for slot in finding['numerical_evidence']:
            st.json({key: slot[key] for key in ('source_ref_id', 'field_name', 'value', 'unit', 'grain')})
    if response['recommendations']:
        st.subheader('Recommendations for human review / 待人工審核建議')
        for item in response['recommendations']:
            st.caption(item['recommendation_id'] + ' · ' + item['priority'])
            for key in ('proposed_action', 'rationale', 'expected_impact', 'trade_offs',
                        'required_validation'):
                st.text(item[key])
            st.caption('Evidence / 依據: ' + ', '.join(item['evidence_refs']))
    if response['decision_trade_offs']:
        st.subheader('Decision trade-offs / 決策取捨')
        for item in response['decision_trade_offs']:
            st.text(item['description'])
            st.caption(item['comparability'] + ' · Evidence / 依據: ' + ', '.join(item['evidence_refs']))
    if response['further_investigation']:
        st.subheader('Further investigation / 後續查證')
        for item in response['further_investigation']:
            for key in ('question', 'reason', 'missing_evidence'):
                st.text(item[key])
    st.subheader('Limitations / 限制')
    limits = response['limitations_and_confidence']
    for key in ('data_completeness', 'evidence_quality'):
        st.text(limits[key])
    for key, title in [('directly_supported_conclusions', 'Direct support / 直接支持'),
                       ('inferences', 'Inferences / 推論')]:
        if limits[key]:
            st.subheader(title)
        for item in limits[key]:
            st.text(item['text'])
            st.caption('Evidence / 依據: ' + ', '.join(item['evidence_refs']))
    if limits['unsupported_questions']:
        st.subheader('Unsupported questions / 未獲支持問題')
        for item in limits['unsupported_questions']:
            st.text(item)
    st.caption('Confidence / 信心程度: ' + limits['confidence'])
    st.text(limits['confidence_rationale'])


_CONTEXT_KEYS = ('copilot_outcome', 'copilot_request', 'copilot_approval_ref', 'copilot_result',
                 'copilot_chat', 'copilot_last_usage')


def _start_context(scenario: str) -> bool:
    """Create a fresh trusted synthetic Context for ``scenario`` (replaces any previous one)."""
    previous = st.session_state.get('copilot_harness')
    if previous is not None:
        old_timer = st.session_state.get('copilot_cleanup_timer')
        if old_timer is not None:
            old_timer.cancel()
        previous.close()
    try:
        harness, context, timer = create_temporary_context(
            scenario=scenario, fixture_id=st.session_state.get('copilot_dataset', 'v1_1'))
    except (OSError, ValueError, KeyError, TypeError):
        st.error(label('blocked'))
        return False
    st.session_state['copilot_harness'] = harness
    st.session_state['copilot_context'] = context
    st.session_state['copilot_context_dataset'] = st.session_state.get('copilot_dataset', 'v1_1')
    st.session_state['copilot_cleanup_timer'] = timer
    st.session_state.pop('copilot_auto_paused', None)
    for key in _CONTEXT_KEYS:
        st.session_state.pop(key, None)
    st.session_state.pop('copilot_brief_context_signature', None)
    _clear_tool_state()
    return True


def _brief_profile() -> str:
    """Copilot record profile when the real AI answers through tools (Owner decision 2026-12-05).

    The simulated path sends the whole context in one request, so it keeps the compact profile.
    """
    try:
        return 'copilot' if ai_settings().get('AI_REAL_PROVIDER_ENABLED', False) is True else 'compact'
    except Exception:
        return 'compact'


def _prepare_brief(harness, context) -> None:
    st.session_state['copilot_outcome'] = prepare_brief(harness, context, profile=_brief_profile())
    st.session_state['copilot_brief_context_signature'] = context.signature
    for key in _CONTEXT_KEYS[1:]:
        st.session_state.pop(key, None)
    _clear_tool_state()


def _auto_prepare(scenario: str) -> None:
    """Owner decision Q3 (2026-12-03): after unlock, prepare the synthetic Context and Brief
    automatically. Same functions and validation as the manual buttons; no model call."""
    if st.session_state.get('copilot_auto_paused'):
        return
    context = st.session_state.get('copilot_context')
    same_data = st.session_state.get('copilot_context_dataset') == st.session_state.get('copilot_dataset', 'v1_1')
    if (context is not None and context.scenario == scenario and same_data
            and st.session_state.get('copilot_outcome') is not None):
        return
    if context is None or context.scenario != scenario or not same_data:
        if not _start_context(scenario):
            return
    _prepare_brief(st.session_state['copilot_harness'], st.session_state['copilot_context'])


def _choose_role() -> None:
    if st.session_state.get('copilot_tool_role') in ('PLANNER', 'BUYER'):
        st.session_state['copilot_role_choice'] = st.session_state['copilot_tool_role']


def _use_suggestion() -> None:
    choice = st.session_state.get('copilot_suggestion')
    if choice:
        st.session_state['copilot_question'] = choice
    st.session_state['copilot_suggestion'] = None


def render(dataset: str = 'v1_1', run_dir=None) -> None:
    """``dataset``: 'v1_1' / 'extended_v1' (pinned demos) or 'published_run' with the uploaded plan's ``run_dir``."""
    if dataset == 'published_run' and run_dir is not None:
        st.session_state['copilot_dataset'] = 'published_run:' + str(run_dir)
    else:
        st.session_state['copilot_dataset'] = dataset if dataset in ('v1_1', 'extended_v1') else 'v1_1'
    st.subheader(label('title'))
    st.caption(label('scope'))
    st.info(label('ai_may_err'))
    if not _ai_access():
        return
    role_column, scenario_column = st.columns([1, 1], gap="medium")
    # The segmented control stores its translated label; keep the canonical role in
    # 'copilot_role_choice' and re-sync the control each run so a language change keeps it.
    if st.session_state.get('copilot_role_choice') not in ('PLANNER', 'BUYER'):
        st.session_state['copilot_role_choice'] = 'PLANNER'
    st.session_state['copilot_tool_role'] = st.session_state['copilot_role_choice']
    with role_column:
        st.segmented_control(label('tool_role'), ['PLANNER', 'BUYER'], key='copilot_tool_role',
                             on_change=_choose_role,
                             format_func=lambda value, locale=current_locale(): label_for(
                                 'role_' + value.lower(), locale))
    role = st.session_state['copilot_role_choice']
    if st.session_state.get('_copilot_tool_role') != role:
        _clear_tool_state()
        st.session_state['_copilot_tool_role'] = role
    with scenario_column:
        scenario = st.selectbox(label('scenario'),
                                ['Baseline', 'Demand_Surge', 'Capacity_Disruption', 'Combined_Stress'],
                                key='copilot_synthetic_scenario',
                                format_func=lambda v, locale=current_locale(): ui_shell.scenario_label(v, locale))
    _auto_prepare(scenario)
    # Owner request 2026-12-03: the question and answers come first; the rarely used
    # verification details are rendered below them. The main area is created before the
    # details expander so it appears above it, while the code below still runs in order.
    main = st.container()
    details = st.expander(label('details'), icon=':material/fact_check:')
    with main:
        if details.button(label('start'), key='copilot_start'):
            if not _start_context(scenario):
                return
        if st.session_state.get('copilot_harness') is not None and details.button(label('close'), key='copilot_close'):
            timer = st.session_state.pop('copilot_cleanup_timer', None)
            if timer is not None:
                timer.cancel()
            st.session_state['copilot_harness'].close()
            for key in ('copilot_harness', 'copilot_context', *_CONTEXT_KEYS, 'copilot_brief_context_signature'):
                st.session_state.pop(key, None)
            st.session_state['copilot_auto_paused'] = True  # Closed by the user: do not rebuild automatically.
            _clear_tool_state()
            return
        harness = st.session_state.get('copilot_harness')
        context = st.session_state.get('copilot_context')
        if harness is None or context is None:
            return
        if context.scenario != scenario:
            for key in _CONTEXT_KEYS:
                st.session_state.pop(key, None)
            st.session_state.pop('copilot_brief_context_signature', None)
            _clear_tool_state()
            st.info(label('start'))
            return
        try:
            harness.verify(context)
        except (OSError, ValueError, KeyError, TypeError):
            st.session_state.pop('copilot_outcome', None)
            st.session_state.pop('copilot_request', None)
            st.session_state.pop('copilot_approval_ref', None)
            st.session_state.pop('copilot_brief_context_signature', None)
            _clear_tool_state()
            st.error(label('blocked'))
            return
        details.caption('Run ID: ' + context.run_id + ' · Scenario: ' + context.scenario)
        if details.button(label('prepare'), key='copilot_prepare'):
            _prepare_brief(harness, context)
        outcome = st.session_state.get('copilot_outcome')
        if outcome is None:
            return
        if outcome.status != 'VALIDATED' or outcome.review is None:
            st.error(label('blocked'))
            return
        try:
            brief = outcome.review.verify()
        except (ValueError, TypeError):
            _clear_tool_state()
            st.error(label('blocked'))
            return
        if (st.session_state.get('copilot_brief_context_signature') != context.signature
                or brief['run_context']['Scenario'] != context.scenario):
            _clear_tool_state()
            st.error(label('blocked'))
            return
        with details:
            st.subheader(label('review'))
            st.code(outcome.review.canonical_json.decode('utf-8'), language='json')
            st.caption('Brief SHA-256: ' + outcome.review.content_digest)
            st.json({key: {'availability': brief[key]['availability'],
                           'source_refs': [r['source_ref'] for r in brief[key]['records']],
                           'selection': brief[key]['selection']}
                     for key in ('risk_analysis', 'capacity_analysis', 'scenario_comparison')}, expanded=False)
        gate = local_owner_gate()
        # An explicitly configured test snapshot permits offline digest review only.
        model = os.environ.get('COPILOT_OFFLINE_TEST_SNAPSHOT')
        request = None
        if model:
            try:
                request = build_request(outcome.review, model_snapshot=model,
                                        max_output_tokens=500, timeout_seconds=10)
                st.subheader(label('request'))
                st.code(request.request_digest)
                st.caption('Model snapshot: ' + request.model_snapshot + ' · output limit: 500 · timeout: 10 s')
                st.caption('Production cost ceiling and pricing basis: UNSET. Paid reservation blocked.')
            except (ProviderBlocked, ValueError, TypeError):
                request = None
        if gate is None or request is None:
            details.info(label('unavailable'))
        else:
            from dashboard.copilot_local_gate import render_local_owner
            render_local_owner(st, gate, outcome.review, request, label)
        if details.button(label('fake'), key='copilot_fake'):
            st.session_state.pop('copilot_last_usage', None)
            try:
                answer = cloud_ai_service().ask(
                    st.session_state, ai_settings(), outcome.review, 'Review synthetic evidence.',
                    lambda bound: FakeProvider(fake_result(outcome.review)).execute(bound.provider_request))
                st.session_state['copilot_result'] = answer.outcome
            except CloudAIRejected as exc:
                st.session_state.pop('copilot_result', None)
                st.error(_ai_failure_message(exc))
        if ai_settings().get('AI_REAL_PROVIDER_ENABLED', False) is True:
            render_chat_log(context, outcome.review, role)  # Chat room: earlier turns above the question box.
        st.pills(label('suggested'), _SUGGESTIONS[role][1 if current_locale() == 'zh-TW' else 0],
                 key='copilot_suggestion', on_change=_use_suggestion, selection_mode='single')
        question = st.text_area(label('ai_question'), key='copilot_question', max_chars=500,
                                placeholder=label('ai_question_hint'))
        settings = ai_settings()
        if details.button(label('tool_preview'), key='copilot_tool_preview'):
            _clear_tool_state()
            try:
                with st.spinner(label('tool_preview')):
                    tool_answer = run_offline_product_question(
                        harness, context, outcome.review, question, role=role)
                st.session_state['copilot_tool_result'] = tool_answer
                st.session_state['copilot_tool_context_id'] = context.signature
                st.session_state['copilot_tool_question'] = question.strip()
            except LocalToolRejected as exc:
                st.error(label('tool_unavailable') + ' (' + exc.code + ')')
        tool_answer = st.session_state.get('copilot_tool_result')
        if (tool_answer is not None
                and st.session_state.get('copilot_tool_context_id') == context.signature
                and st.session_state.get('copilot_tool_question') == question.strip()):
            if tool_answer.executions:
                st.subheader(label('tool_verified'))
                for execution in tool_answer.executions:
                    result = execution.result
                    st.caption(execution.tool_name + ' · Run ' + result['run_id']
                               + ' · Scenario ' + result['scenario_id']
                               + ' · Context ' + result['context_id']
                               + ' · section ' + result['section'])
                st.json(list(tool_answer.facts))
            else:
                st.info(label('tool_none'))
            st.caption(label('tool_summary'))
            st.text(tool_answer.summary)
        elif tool_answer is not None:
            _clear_tool_state()
        if settings.get('AI_REAL_PROVIDER_ENABLED', False) is True:
            _real_tool_section(harness, context, outcome.review, role, question)
        elif st.button(label('ai_ask'), key='copilot_ask'):
            previous = st.session_state.get('copilot_chat', [])
            turns = tuple((item['question'], item['outcome'].response['executive_assessment']['summary'])
                          for item in previous[-3:] if item['outcome'].status == 'VALIDATED')
            try:
                answer = cloud_ai_service().ask(
                    st.session_state, settings, outcome.review, question,
                    cloud_question_execute(outcome.review, settings), prior_turns=turns)
                st.session_state['copilot_result'] = answer.outcome
                st.session_state['copilot_last_usage'] = {
                    'model_id': answer.model_id,
                    'provider_request_id': answer.provider_request_id,
                    'provider_usage': answer.provider_usage,
                    'estimated_usd_reserved': str(answer.estimated_usd_reserved)
                    if answer.estimated_usd_reserved is not None else None,
                }
                st.session_state['copilot_chat'] = previous[-2:] + [
                    {'question': question.strip(), 'digest': answer.request_digest, 'outcome': answer.outcome}
                ]
            except CloudAIRejected as exc:
                st.session_state.pop('copilot_result', None)
                st.session_state.pop('copilot_last_usage', None)
                st.error(_ai_failure_message(exc))
        for item in st.session_state.get('copilot_chat', []):
            st.caption(label('question_prefix') + item['question'])
            if item['outcome'].status == 'VALIDATED':
                st.text(item['outcome'].response['executive_assessment']['summary'])
        result = st.session_state.get('copilot_result')
        if result is not None:
            if result.status == 'VALIDATED' and result.response is not None:
                render_validated(result.response)
            elif result.status == 'HUMAN_REVIEW_REQUIRED':
                st.warning(label('review_required'))
            else:
                st.error(label('invalid'))
