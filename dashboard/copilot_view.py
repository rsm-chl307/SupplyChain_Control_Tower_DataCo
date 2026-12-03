"""Local synthetic Decision Copilot view. Fake Provider only; no paid dispatch."""
from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Timer
import time
import streamlit as st

from dashboard.i18n import current_locale
from src.synthetic_context import SyntheticHarness
from src.ai_brief.workflow import prepare_brief
from src.ai_copilot.provider_base import build_request, FakeProvider, ProviderResult, ProviderBlocked
from src.ai_copilot.cloud_access import (
    AccessConfigurationError, ai_access_authorized, authenticate_ai_access,
)
from src.ai_copilot.cloud_ai_service import CloudAIRejected, CloudAIService
from src.ai_copilot.cloud_question import CloudOpenAIProvider
from src.ai_copilot.credential_provider import credential_provider
from src.ai_copilot.local_tool_contracts import LocalToolRejected
from src.ai_copilot.local_tool_orchestrator import run_offline_product_question


LABELS = {
    "title": ("Decision Copilot", "決策輔助"),
    "details": ("Context and verification details", "Context 與驗證細節"),
    "suggested": ("Suggested questions", "建議問題"),
    "ai_question_hint": ("Ask about this plan, or pick a suggestion above.", "詢問此計畫，或選擇上方的建議問題。"),
    "role_planner": ("Planner", "規劃員"),
    "role_buyer": ("Buyer", "採購"),
    "ai_sources": ("Sources", "來源"),
    "overview_title": ("Ask Copilot", "詢問 Copilot"),
    "overview_locked": ("Locked", "已上鎖"),
    "overview_locked_hint": ("Unlock the AI preview with the access password to ask about this plan.",
                             "輸入存取密碼解鎖 AI 預覽後，即可詢問此計畫。"),
    "overview_unlock": ("Unlock AI", "解鎖 AI"),
    "overview_placeholder": ("Ask about this plan…", "詢問此計畫…"),
    "overview_ask": ("Ask in Copilot", "到 Copilot 詢問"),
    "scope": ("Demo note: because this is a portfolio demo, the Copilot is limited to the system's "
              "built-in synthetic dataset. AI advice never executes actions and has no access to "
              "production runs.",
              "Demo 說明：由於這是作品集展示版本，Copilot 僅限使用系統預設的合成資料集。"
              "AI 建議不會自行執行任何動作，也不存取正式 Run。"),
    "start": ("Create trusted synthetic Context", "建立受信任的合成 Context"),
    "scenario": ("Synthetic scenario", "合成情境"),
    "close": ("Close and remove synthetic Context", "關閉並移除合成 Context"),
    "prepare": ("Prepare Brief", "準備分析摘要"),
    "review": ("Exact validated Brief", "經驗證的完整分析摘要"),
    "request": ("Outbound request digest", "對外請求摘要值"),
    "owner": ("Separate local Owner approval", "獨立本機擁有者核准"),
    "password": ("Owner password", "擁有者密碼"),
    "approve": ("Approve exact request", "核准此筆精確請求"),
    "fake": ("Preview Fake Provider response", "預覽模擬供應商回應"),
    "status": ("Approval status", "核准狀態"),
    "ledger": ("Durable ledger status", "持久帳本狀態"),
    "unavailable": ("Local Owner configuration is unavailable; preview only.",
                    "本機擁有者設定不可用；僅能預覽。"),
    "blocked": ("Brief or context validation failed. Create a fresh trusted synthetic Context.",
                "分析摘要或 Context 驗證失敗。請重新建立受信任的合成 Context。"),
    "validated": ("Validated advisory preview — qualitative only", "經驗證的建議預覽 — 僅定性"),
    "invalid": ("Fake response failed validation; no advisory is displayed.",
                "模擬回應未通過驗證；不顯示建議。"),
    "ai_password": ("AI Access Password", "AI 存取密碼"),
    "ai_unlock": ("Unlock AI preview", "解鎖 AI 預覽"),
    "ai_denied": ("AI access denied.", "AI 存取遭拒。"),
    "ai_locked": ("Too many attempts; this session is temporarily locked.", "嘗試次數過多；此工作階段暫時鎖定。"),
    "ai_unconfigured": ("AI access is not configured; planning remains available.", "尚未設定 AI 存取；規劃功能仍可使用。"),
    "ai_question": ("Supply chain question", "供應鏈問題"),
    "ai_ask": ("Ask Fake Provider", "詢問模擬供應商"),
    "ai_ask_live": ("Ask AI", "詢問 AI"),
    "ai_usage": ("Provider-reported usage", "供應商回報用量"),
    "ai_estimate": ("Estimated reservation (USD; not billed charge)", "預估保留成本（美元；非實際帳單）"),
    "ai_query_invalid": ("Question or context is invalid.", "問題或分析內容無效。"),
    "ai_input_limit": ("The AI request is too large; shorten the question or context.",
                       "AI 請求過大；請縮短問題或分析內容。"),
    "ai_output_limit": ("The AI response exceeded its output limit; no answer was accepted.",
                        "AI 回應超出輸出上限；系統未採納答案。"),
    "ai_config_error": ("AI configuration is unavailable; planning remains available.",
                        "AI 設定不可用；規劃功能仍可使用。"),
    "ai_rate_limited": ("AI request limit reached. Please wait before trying again.",
                        "已達 AI 請求限制，請稍後再試。"),
    "ai_budget_limited": ("AI usage limit reached for this session.", "此工作階段已達 AI 使用量上限。"),
    "ai_provider_failed": ("AI response was unavailable or uncertain; it was not retried.",
                           "AI 回應不可用或結果不明；系統未重試。"),
    "review_required": ("Unstructured quantity requires human review; no advisory is displayed.",
                        "未結構化數量主張須由人工審核；不顯示建議。"),
    "tool_role": ("Planning role", "規劃角色"),
    "tool_preview": ("Inspect with offline Planning tools", "使用離線規劃工具查詢"),
    "tool_verified": ("Verified Planning results", "經驗證的規劃結果"),
    "tool_summary": ("Offline summary, not a real AI explanation", "離線摘要，非真實 AI 解讀"),
    "tool_none": ("No supported Planning lookup matched this question.",
                  "此問題未對應目前支援的規劃查詢。"),
    "tool_unavailable": ("Planning tool preview is unavailable for this question or Context.",
                         "此問題或 Context 無法使用規劃工具預覽。"),
    "ai_real_scope": ("Real AI (gpt-6-luna) selects an approved Planning tool; every number shown is "
                      "checked against the verified tool result. Synthetic data only.",
                      "真實 AI（gpt-6-luna）會選擇核准的規劃工具；畫面上的每個數字都已與經驗證的工具結果核對。"
                      "僅使用合成資料。"),
    # Owner request 2026-12-02: always tell users that the AI can be wrong.
    "ai_may_err": ("AI can make mistakes. Numbers are checked against the Planning results, but "
                   "interpretations and suggestions may be wrong or incomplete. Confirm important "
                   "decisions in the Planning dashboards.",
                   "AI 可能會犯錯。數字已與規劃結果核對，但解讀與建議可能有誤或不完整。"
                   "重要決策請以規劃儀表板的資料確認。"),
    "ai_tool_answer": ("AI answer — numbers source-verified", "AI 回答 — 數字已核對來源"),
    # Owner request 2026-12-02: interpretation is marked with a text label, not italics.
    "ai_legend": ("[n]: source of each verified Planning number; calculations are checked by code. "
                  "Sentences marked (Interpretation) are AI interpretation, not verified facts.",
                  "[n]：已核對規劃數字的來源；計算已由程式驗算。標示（解讀）的句子為 AI 的解讀，"
                  "並非已驗證的事實。"),
    "ai_interpretation_tag": ("(Interpretation)", "（解讀）"),
    "ai_recommendations": ("Suggested next steps (not verified results)", "建議（非已驗證結果）"),
    "ai_checked_calcs": ("Checked calculations", "已驗算的計算"),
    "ai_status_partial": ("Partial answer: the exact metric, level or scenario asked for is not in "
                          "the results; the closest available data is shown.",
                          "部分回答：結果中沒有您詢問的確切指標、層級或情境；以下為最接近的可用資料。"),
    "ai_status_unavailable": ("Requested information is not available in this plan.",
                              "此計畫沒有您詢問的資訊。"),
    "ai_whatif_inputs": ("What-if inputs used", "模擬使用的參數"),
    "ai_tool_facts": ("Verified Planning facts used", "採用的已驗證規劃事實"),
    "ai_tool_no_data": ("No Planning data was used for this answer.", "此回答未使用規劃資料。"),
    "ai_tool_labels": ("AI-generated explanation of synthetic Planning results; not a business decision.",
                       "AI 產生的合成規劃結果說明；並非業務決策。"),
    "ai_rephrase": ("Could not produce a source-verified answer. Please rephrase the question; "
                    "nothing was retried.",
                    "無法產生經來源核對的回答。請換個問法；系統未自動重試。"),
    "ai_monthly_budget": ("The monthly AI budget has been reached; AI is unavailable until next month. "
                          "Planning remains available.",
                          "本月 AI 額度已用完；下個月前無法使用 AI。規劃功能仍可使用。"),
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
    "metric": ({"METRIC_SUBSTITUTION"},
               ("The answer did not use the metric you asked for, so it was withheld.",
                "回答未使用您詢問的指標，因此不予顯示。")),
    "level": ({"AGGREGATION_UNDISCLOSED"},
              ("The answer did not match the level you asked for (plant, product or week).",
               "回答與您詢問的層級（工廠、產品或週）不符。")),
    "number": ({"DERIVED_NUMBER_UNVERIFIED", "SUMMARY_UNVERIFIED_NUMBER",
                "DERIVED_NUMBER_IN_RECOMMENDATION", "UNVERIFIED_IDENTIFIER"},
               ("A number in the answer could not be verified against the Planning results, so the "
                "answer was withheld.",
                "回答中有數字無法與規劃結果核對，因此不予顯示。")),
    "role": ({"ROLE_FORBIDDEN"},
             ("This role cannot use that data or tool (for example, the Buyer role cannot run what-if "
              "simulations or compare scenarios).",
              "此角色無法使用該資料或工具（例如採購角色不能執行模擬或比較情境）。")),
    "range": ({"ARGUMENTS_SCHEMA_INVALID", "ARGUMENTS_INVALID"},
              ("The requested what-if is outside the approved range: plant P1, demand ×1.0–1.2, "
               "capacity ×0.8–1.0.",
               "模擬條件超出核准範圍：工廠 P1、需求 ×1.0–1.2、產能 ×0.8–1.0。")),
}


def _reason_explanation(ref: str | None) -> str | None:
    if not ref:
        return None
    reason = ref.split('_', 1)[1] if ref.split('_', 1)[0] in {'SEL', 'NT', 'TL', 'EX'} else ref
    for codes, texts in _REASON_GROUPS.values():
        if reason in codes:
            return texts[1 if current_locale() == 'zh-TW' else 0]
    return None


def _ai_failure_message(exc: CloudAIRejected) -> str:
    """User-facing failure text plus the safe rule identifier (never content)."""
    message = _ai_failure_label(exc.code)
    ref = getattr(exc, 'ref', None)
    if ref and exc.code in {'TOOL_SELECTION_REJECTED', 'TOOL_REJECTED', 'ANSWER_REJECTED'}:
        explanation = _reason_explanation(ref)
        if explanation:
            message = explanation + ' ' + message
        message += ' (ref: ' + ref + ')'
    return message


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
                '_copilot_tool_role', 'copilot_ai_tool_answer', 'copilot_ai_tool_key',
                'copilot_brief_context_signature'):
        st.session_state.pop(key, None)


def _clear_tool_state() -> None:
    st.session_state.pop('copilot_tool_result', None)
    st.session_state.pop('copilot_tool_context_id', None)
    st.session_state.pop('copilot_tool_question', None)
    st.session_state.pop('copilot_ai_tool_answer', None)
    st.session_state.pop('copilot_ai_tool_key', None)


def _real_tool_section(harness, context, review, role: str, question: str) -> None:
    """Real-model tool loop (Stage 7 WP7.2/7.5); only shown when the real provider is enabled."""
    st.caption(label('ai_real_scope'))
    key = (context.signature, role, question.strip())
    if st.button(label('ai_ask_live'), key='copilot_ask_live', type='primary', icon=':material/send:'):
        st.session_state.pop('copilot_ai_tool_answer', None)
        st.session_state.pop('copilot_ai_tool_key', None)
        try:
            with st.spinner(label('ai_ask_live')):
                answer = cloud_ai_service().ask_with_tools(
                    st.session_state, ai_settings(), review, harness, role, question)
            st.session_state['copilot_ai_tool_answer'] = answer
            st.session_state['copilot_ai_tool_key'] = key
        except CloudAIRejected as exc:
            st.error(_ai_failure_message(exc))
    answer = st.session_state.get('copilot_ai_tool_answer')
    if answer is None or st.session_state.get('copilot_ai_tool_key') != key:
        return
    with st.chat_message('user'):
        st.markdown(_md(question.strip()))
    with st.chat_message('assistant'):
        st.subheader(label('ai_tool_answer'))
        if answer.answer.segments:
            _render_structured_answer(answer.answer)
        else:
            st.text(answer.answer.summary)
        if answer.answer.executions:
            for execution in answer.answer.executions:
                result = execution.result
                st.caption(execution.tool_name + ' · Run ' + result['run_id']
                           + ' · Scenario ' + result['scenario_id']
                           + ' · Context ' + result['context_id']
                           + ' · section ' + result['section'])
                inputs = result.get('simulation_inputs')
                if isinstance(inputs, dict):
                    # Show the exact verified parameters so a substituted value is visible.
                    st.caption(f"{label('ai_whatif_inputs')}: plant {inputs['plant_id']}"
                               f" · demand ×{inputs['demand_multiplier']}"
                               f" · capacity ×{inputs['capacity_multiplier']}")
            with st.popover(f"{label('ai_sources')} ({len(answer.answer.facts)})", icon=':material/source:'):
                st.caption(label('ai_tool_facts'))
                st.json(list(answer.answer.facts))
                if answer.answer.derivations:
                    st.caption(label('ai_checked_calcs'))
                    for note in answer.answer.derivations:
                        st.text(note)
        else:
            st.info(label('ai_tool_no_data'))
        st.caption(label('ai_tool_labels'))
        st.caption(label('ai_may_err'))
        usage = answer.provider_usage
        st.caption(f"{label('ai_usage')}: input={usage['input_tokens']}, output={usage['output_tokens']}"
                   f" · {label('ai_estimate')}: {answer.estimated_usd_reserved}")


_MARKDOWN_SPECIAL = set('\\`*_{}[]()#+-.!|$<>~')


def _md(text: str) -> str:
    """Escape model text so it renders literally (no markdown, links or LaTeX)."""
    return ''.join('\\' + char if char in _MARKDOWN_SPECIAL else char for char in text)


def _render_structured_answer(answer) -> None:
    """Prose answer (Stage 8 v2): facts plain, interpretation prefixed with a text label
    (no italics, Owner request 2026-12-02), [n] fact markers,
    recommendations listed separately as not verified."""
    if answer.answer_status == 'PARTIAL':
        st.caption(label('ai_status_partial'))
    elif answer.answer_status == 'UNAVAILABLE':
        st.caption(label('ai_status_unavailable'))
    parts = []
    recommendations = []
    for segment in answer.segments:
        markers = ''.join('\\[' + str(i) + '\\]' for i in segment['fact_ids'])
        text = _md(segment['text'])
        if segment['type'] == 'RECOMMENDATION':
            recommendations.append(text + (' ' + markers if markers else ''))
        elif segment['type'] == 'INSIGHT':
            parts.append(_md(label('ai_interpretation_tag')) + ' ' + text
                         + (' ' + markers if markers else ''))
        else:
            parts.append(text + (' ' + markers if markers else ''))
    if parts:
        st.markdown(' '.join(parts))
    if recommendations:
        st.markdown('**' + _md(label('ai_recommendations')) + ':** ' + ' · '.join(recommendations))
    st.caption(label('ai_legend'))


def _ai_access() -> bool:
    now = time.time()
    if ai_access_authorized(st.session_state, ai_settings(), now=now):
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


def create_temporary_context(*, scenario: str = 'Baseline', cleanup_after_seconds: float = 305.0):
    """Own one pinned fixture Run; expire and remove it after Context expiry."""
    if cleanup_after_seconds <= 300:
        raise ValueError('Cleanup must follow Context expiry')
    harness = SyntheticHarness()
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
        harness, context, timer = create_temporary_context(scenario=scenario)
    except (OSError, ValueError, KeyError, TypeError):
        st.error(label('blocked'))
        return False
    st.session_state['copilot_harness'] = harness
    st.session_state['copilot_context'] = context
    st.session_state['copilot_cleanup_timer'] = timer
    st.session_state.pop('copilot_auto_paused', None)
    for key in _CONTEXT_KEYS:
        st.session_state.pop(key, None)
    st.session_state.pop('copilot_brief_context_signature', None)
    _clear_tool_state()
    return True


def _prepare_brief(harness, context) -> None:
    st.session_state['copilot_outcome'] = prepare_brief(harness, context)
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
    if (context is not None and context.scenario == scenario
            and st.session_state.get('copilot_outcome') is not None):
        return
    if context is None or context.scenario != scenario:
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


def _overview_unlocked() -> bool:
    """Read-only access check for the Overview card. Secrets are read only after a password
    was accepted in this session (``_ai_access_until`` present), as for the Copilot page."""
    if '_ai_access_until' not in st.session_state:
        return False
    return ai_access_authorized(st.session_state, ai_settings(), now=time.time())


def _overview_handoff(open_copilot, source_key: str) -> None:
    """Copy the chosen question into the Copilot question box and open the Copilot page.
    Nothing is sent to the provider here; the user still presses Ask on the Copilot page."""
    question = (st.session_state.get(source_key) or '').strip()
    if question:
        st.session_state['copilot_question'] = question
    st.session_state[source_key] = None if source_key == 'ui_overview_suggestion' else ''
    open_copilot()


def overview_card(open_copilot) -> None:
    """Compact "Ask Copilot" card for the Overview page (UI/UX plan §4).

    Locked: suggestions and the question box are shown disabled with an "Unlock AI" button
    that opens the Copilot page, where the only password form lives. Unlocked: a suggestion
    or typed question is handed to the Copilot page."""
    unlocked = _overview_unlocked()
    role = st.session_state.get('copilot_role_choice')
    role = role if role in ('PLANNER', 'BUYER') else 'PLANNER'
    suggestions = list(_SUGGESTIONS[role][1 if current_locale() == 'zh-TW' else 0][:3])
    with st.container(border=True):
        header = st.container(horizontal=True, gap='small', vertical_alignment='center')
        header.markdown(f"**{label('overview_title')}**")
        if not unlocked:
            header.badge(label('overview_locked'), icon=':material/lock:', color='gray')
        st.pills(label('suggested'), suggestions, key='ui_overview_suggestion', label_visibility='collapsed',
                 disabled=not unlocked, on_change=_overview_handoff,
                 args=(open_copilot, 'ui_overview_suggestion'))
        if unlocked:
            with st.form('ui_overview_ask_form', clear_on_submit=False, border=False):
                st.text_input(label('overview_title'), key='ui_overview_question', label_visibility='collapsed',
                              placeholder=label('overview_placeholder'))
                st.form_submit_button(label('overview_ask'), type='primary', icon=':material/send:',
                                      on_click=_overview_handoff, args=(open_copilot, 'ui_overview_question'))
        else:
            st.text_input(label('overview_title'), key='ui_overview_question_locked', label_visibility='collapsed',
                          placeholder=label('overview_placeholder'), disabled=True)
            st.caption(label('overview_locked_hint'))
            st.button(label('overview_unlock'), key='ui_overview_unlock', type='primary',
                      icon=':material/lock_open:', on_click=open_copilot)


def render() -> None:
    st.header(label('title'))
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
                                key='copilot_synthetic_scenario', format_func=lambda v: v.replace('_', ' '))
    _auto_prepare(scenario)
    details = st.expander(label('details'), icon=':material/fact_check:')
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
        st.caption('Question / 問題: ' + item['question'])
        if item['outcome'].status == 'VALIDATED':
            st.text(item['outcome'].response['executive_assessment']['summary'])
    result = st.session_state.get('copilot_result')
    accounting = st.session_state.get('copilot_last_usage')
    if result is not None and isinstance(accounting, dict):
        reported = accounting.get('provider_usage')
        if isinstance(reported, dict):
            st.caption(f"{label('ai_usage')}: input={reported['input_tokens']}, output={reported['output_tokens']}")
        if accounting.get('estimated_usd_reserved') is not None:
            st.caption(f"{label('ai_estimate')}: {accounting['estimated_usd_reserved']}")
    if result is not None:
        if result.status == 'VALIDATED' and result.response is not None:
            render_validated(result.response)
        elif result.status == 'HUMAN_REVIEW_REQUIRED':
            st.warning(label('review_required'))
        else:
            st.error(label('invalid'))
