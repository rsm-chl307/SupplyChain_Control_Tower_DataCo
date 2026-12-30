import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChatEntry } from '../../api/copilot'
import { resetClientForTests } from '../../api/client'
import i18n from '../../i18n'
import CopilotPanel from './CopilotPanel'

const ANSWER: ChatEntry = {
  question: '需求滿足率是多少？',
  answer: {
    status: 'ANSWERED', notes: [], status_note: null, structured: true, summary: null,
    parts: [{ type: 'FACT', text: '基準情境的需求滿足率為 97.72%。' }, { type: 'INSIGHT', text: '整體服務仍穩定。' }],
    recommendations: ['優先檢查 P1 產能。'], whatif: [], has_data: true, fact_count: 1,
    sources: [{ section: 'service_analysis', lines: ['[1] Demand_Fulfillment_Rate: 0.98'] }], derivations: [],
    technical: ['read_planning_section · Run R-1 · Scenario Baseline · Context ctx-1 · section service_analysis'],
  },
}
const REFUSED: ChatEntry = {
  question: '比較所有產品', error: '回答中有數字無法核對。系統已自動重試一次。',
  refusal: { kind: 'ai_check', tips: ['一次只問一個數字。'], context: [], ref: 'EX_DERIVED_NUMBER_UNVERIFIED',
    fact_groups: [{ section: 'service_analysis', lines: ['[1] Trail Running Shoe · 需求滿足率: 0.97'] }],
    suggestions: ['Trail Running Shoe 的需求滿足率是多少？'] },
}

// Owner decision 2026-12-16 (O1-O3, O6, O7): a metric substitution with the system's reading of the question.
const SUBSTITUTED: ChatEntry = {
  question: '各工廠的服務水準是多少？', error: '回答未使用您詢問的指標，因此不予顯示。',
  refusal: { kind: 'metric', tips: [], context: [], ref: 'EX_METRIC_SUBSTITUTION', suggestions: ['整體的服務水準是多少？'],
    fact_groups: [{ section: 'backlog', lines: ['[1] P1 · 期末欠單: 120'] }],
    cause: 'ai_error', retried: true, highlight: '服務水準',
    reading: { metric: 'SERVICE_LEVEL', level: 'PLANT', scenario: 'Baseline', scenario_from_question: false, period: 'HORIZON',
      horizon: ['2017-01-08', '2017-04-23'], mismatch: 'metric' },
    specific: { type: 'metric', asked: 'SERVICE_LEVEL', cited: ['Ending_Backlog'] } },
}

/** A stateful Copilot API: locked → unlock → questions (clarification first for 缺貨). */
function copilotApi() {
  const state = { unlocked: false, chat: [] as ChatEntry[], asked: [] as Record<string, unknown>[] }
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input).split('?')[0]
    const body = init?.body ? JSON.parse(String(init.body)) : {}
    if (path.endsWith('/api/session')) return Response.json({ csrf_token: 'tok', plan_loaded: true })
    if (path.endsWith('/api/copilot')) {
      return Response.json({ configured: true, real_enabled: true, unlocked: state.unlocked, locked: false, max_turns: 10,
        suggestions: ['需求滿足率是多少？', '哪些工廠週是產能瓶頸？'], chat: state.chat, history_count: state.chat.length ? 1 : 0, job: null })
    }
    if (path.endsWith('/api/copilot/unlock')) {
      if (body.password !== 'right') return Response.json({ detail: 'ai_denied' }, { status: 401 })
      state.unlocked = true
      return Response.json({ unlocked: true })
    }
    if (path.endsWith('/api/copilot/ask')) {
      state.asked.push(body)
      if (String(body.question).includes('缺貨') && !body.clarify) {
        return Response.json({ status: 'clarify', clarify: { term_id: 'STOCKOUT', prompt: '「缺貨」在本計畫中有兩種意思，您指的是哪一種？',
          options: [{ id: 'IN_WEEK', label: '某週交不出貨（當週未交量）' }, { id: 'BOTH', label: '兩者都要（預設）' }], default: 'BOTH' } })
      }
      const entry = String(body.question).includes('比較') ? REFUSED : String(body.question).includes('各工廠') ? SUBSTITUTED
        : { ...ANSWER, question: body.question }
      state.chat = [...state.chat, entry]
      return Response.json({ status: 'job', job: { id: 'j1', kind: 'copilot', status: 'queued' } })
    }
    if (path.endsWith('/api/jobs/j1')) {
      return Response.json({ id: 'j1', kind: 'copilot', status: 'done', result: { kind: 'turn', entry: state.chat[state.chat.length - 1] } })
    }
    return Response.json({ detail: 'NOT_FOUND' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return state
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><MemoryRouter>
    <CopilotPanel runId="R1" scenarios={['Baseline', 'Demand_Surge']} pageScenario="Baseline" docked open onClose={() => undefined} />
  </MemoryRouter></QueryClientProvider>)
}

describe('Copilot panel', () => {
  beforeEach(async () => { resetClientForTests(); await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('unlocks with the password and never keeps it in the page', async () => {
    copilotApi()
    renderPanel()
    const field = await screen.findByLabelText('AI 存取密碼')
    await userEvent.type(field, 'wrong')
    await userEvent.click(screen.getByRole('button', { name: '解鎖 AI 預覽' }))
    expect(await screen.findByText('AI 存取遭拒。')).toBeInTheDocument()
    expect(field).toHaveValue('')
    await userEvent.type(field, 'right')
    await userEvent.click(screen.getByRole('button', { name: '解鎖 AI 預覽' }))
    expect(await screen.findByRole('button', { name: '規劃員' })).toBeInTheDocument()
  })

  it('asks a suggested question and shows the verified answer with sources', async () => {
    const state = copilotApi()
    state.unlocked = true
    renderPanel()
    await userEvent.click(await screen.findByText('需求滿足率是多少？'))
    await userEvent.click(screen.getByRole('button', { name: '詢問 AI' }))
    expect(await screen.findByText('基準情境的需求滿足率為 97.72%。', {}, { timeout: 4000 })).toBeInTheDocument()
    expect(screen.getByText('（解讀） 整體服務仍穩定。')).toBeInTheDocument()
    expect(screen.getByText(/所有數字已與規劃結果核對/)).toBeInTheDocument()
    expect(screen.getByText(/來源 \(1\)/)).toBeInTheDocument()
    expect(screen.getByText(/優先檢查 P1 產能/)).toBeInTheDocument()
    expect(state.asked[0]).toMatchObject({ role: 'PLANNER', scenario: 'Baseline', locale: 'zh-TW', question: '需求滿足率是多少？' })
    await waitFor(() => expect(screen.getByText(/第 1 \/ 10 題/)).toBeInTheDocument())
  })

  it('asks which meaning an ambiguous term has before sending', async () => {
    const state = copilotApi()
    state.unlocked = true
    renderPanel()
    await userEvent.type(await screen.findByLabelText('供應鏈問題'), '哪些產品缺貨？')
    await userEvent.click(screen.getByRole('button', { name: '詢問 AI' }))
    expect(await screen.findByText('「缺貨」在本計畫中有兩種意思，您指的是哪一種？')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '某週交不出貨（當週未交量）' }))
    await waitFor(() => expect(state.asked[1]).toMatchObject({ clarify: { term_id: 'STOCKOUT', option_id: 'IN_WEEK' } }))
  })

  it('shows refusal feedback and puts a suggested question in the box', async () => {
    const state = copilotApi()
    state.unlocked = true
    renderPanel()
    await userEvent.type(await screen.findByLabelText('供應鏈問題'), '比較所有產品')
    await userEvent.click(screen.getByRole('button', { name: '詢問 AI' }))
    expect(await screen.findByText('回答中有數字無法核對。系統已自動重試一次。', {}, { timeout: 4000 })).toBeInTheDocument()
    expect(screen.getByText('一次只問一個數字。')).toBeInTheDocument()
    expect(screen.getByText(/EX_DERIVED_NUMBER_UNVERIFIED/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Trail Running Shoe 的需求滿足率是多少？' }))
    expect(screen.getByLabelText('供應鏈問題')).toHaveValue('Trail Running Shoe 的需求滿足率是多少？')
  })

  it('explains a refusal with its cause, the reading of the question and an edit button', async () => {
    const state = copilotApi()
    state.unlocked = true
    renderPanel()
    expect(await screen.findByTestId('copilot-can-answer')).toHaveTextContent('不含成本、價格、交期')
    await userEvent.type(screen.getByLabelText('供應鏈問題'), '各工廠的服務水準是多少？')
    await userEvent.click(screen.getByRole('button', { name: '詢問 AI' }))
    const refusal = await screen.findByTestId('refusal', {}, { timeout: 4000 })
    const alert = within(refusal).getByRole('alert')
    expect(alert).toHaveAttribute('data-cause', 'ai_error')
    expect(alert).toHaveTextContent('AI 的回答有錯，已被系統攔下')
    expect(alert).toHaveTextContent('你問的是「服務水準（需求滿足率）」，但 AI 的回答用了「EB」，所以沒有顯示。'.replace('EB', i18n.t('metric.Ending_Backlog.label')))
    expect(alert).toHaveTextContent('這不是你的問題')
    expect(alert).toHaveTextContent('系統已自動重試一次。')
    const reading = within(refusal).getByTestId('refusal-reading')
    expect(within(reading).getByText('指標＝服務水準（需求滿足率）').closest('[data-mismatch]')).toHaveAttribute('data-mismatch', 'true')
    expect(within(reading).getByText('層級＝工廠')).toBeInTheDocument()
    expect(within(reading).getByText('期間＝規劃期間（2017-01-08 至 2017-04-23）')).toBeInTheDocument()
    expect(within(refusal).getByTestId('refusal-question').querySelector('mark')).toHaveTextContent('服務水準')
    expect(within(refusal).getByText('可以直接回答的問法（點選後放入提問框，再按「詢問」）：')).toBeInTheDocument()
    expect(within(refusal).queryByText(/EX_METRIC_SUBSTITUTION/)).not.toBeVisible()
    await userEvent.click(within(refusal).getByRole('button', { name: '技術細節' }))
    expect(within(refusal).getByText(/EX_METRIC_SUBSTITUTION/)).toBeVisible()
    await userEvent.click(within(refusal).getByRole('button', { name: '修改問題' }))
    expect(screen.getByLabelText('供應鏈問題')).toHaveValue('各工廠的服務水準是多少？')
    expect(screen.getByLabelText('供應鏈問題')).toHaveFocus()
  })
})
