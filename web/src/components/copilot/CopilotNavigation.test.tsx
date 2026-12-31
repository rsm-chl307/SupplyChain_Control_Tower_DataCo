import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ChatEntry, ViewTarget } from '../../api/copilot'
import { resetClientForTests } from '../../api/client'
import App from '../../App'
import i18n from '../../i18n'
import { mockFetch } from '../../test/fetchMock'

const PRODUCT: ViewTarget = { open: true, page: 'risks', params: { scenario: 'Baseline', product: '1001' }, name: 'Trail Running Shoe',
  others: [{ page: 'risks', params: { scenario: 'Baseline', product: '1002' }, name: 'Road Running Shoe' }] }
const MATERIALS: ViewTarget = { open: false, page: 'materials', params: { scenario: 'Baseline', tab: 'supply' }, name: null, others: [] }

/** The real pages with a Copilot whose answer arrives when the test calls `finish`. */
function start(path: string, target: ViewTarget | null, wide = true) {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: wide && query.includes('min-width'), media: query,
    addEventListener: () => undefined, removeEventListener: () => undefined, addListener: () => undefined, removeListener: () => undefined }))
  const entry: ChatEntry = { question: '哪個產品最危險？', scenario: 'Baseline', view_target: target, answer: {
    status: 'ANSWERED', notes: [], status_note: null, structured: true, summary: null, parts: [{ type: 'FACT', text: '答案在這裡。' }],
    recommendations: [], whatif: [], has_data: true, fact_count: 1, sources: [], derivations: [], technical: [] } }
  let finished = false
  mockFetch({
    'GET /api/copilot': () => Response.json({ configured: true, real_enabled: true, unlocked: true, max_turns: 10, suggestions: ['建議題'],
      chat: finished ? [entry] : [], history_count: 0, job: null }),
    'POST /api/copilot/prepare': () => Response.json({ status: 'started' }),
    'POST /api/copilot/ask': () => Response.json({ status: 'job', job: { id: 'j1', kind: 'copilot', status: 'queued' } }),
    'GET /api/jobs/j1': () => Response.json(finished ? { id: 'j1', kind: 'copilot', status: 'done', result: { kind: 'turn', entry } }
      : { id: 'j1', kind: 'copilot', status: 'running' }),
  })
  window.history.pushState({}, '', path)
  const view = render(<App />)
  return { view, finish: () => { finished = true } }
}
const place = () => `${window.location.pathname}?${new URLSearchParams(window.location.search).get('product') ?? ''}`
const openPanel = async () => userEvent.click(await screen.findByRole('button', { name: 'AI Copilot 決策輔助' }))
const ask = async () => userEvent.type(await screen.findByLabelText('供應鏈問題'), '哪個產品最危險？{Enter}')
const dock = () => within(screen.getByTestId('copilot-dock'))

describe('Copilot opens the page of its answer', () => {
  beforeEach(async () => { resetClientForTests(); await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('opens the page after the answer, names it, and goes back', async () => {
    const copilot = start('/overview', PRODUCT)
    await openPanel()
    await ask()
    expect(await screen.findByText(/AI 正在讀取計畫/)).toBeInTheDocument()
    expect(place()).toBe('/overview?')  // nothing moves before the answer has been checked
    copilot.finish()
    expect(await screen.findByRole('heading', { name: 'Trail Running Shoe' })).toBeInTheDocument()
    expect(place()).toBe('/risks?1001')
    expect(dock().getByText('答案在這裡。')).toBeInTheDocument()  // the conversation is still there
    expect(dock().getByText('產品風險 · Trail Running Shoe · 基準情境')).toBeInTheDocument()
    await waitFor(() => expect(document.querySelector('.view-focus')).toHaveTextContent('Trail Running Shoe'))
    await userEvent.click(dock().getByRole('button', { name: 'Road Running Shoe' }))
    expect(place()).toBe('/risks?1002')
    window.history.back()
    await waitFor(() => expect(place()).toBe('/risks?1001'))
    window.history.back()
    await waitFor(() => expect(place()).toBe('/overview?'))
    await userEvent.click(dock().getByRole('button', { name: /^開啟：產品風險/ }))
    expect(place()).toBe('/risks?1001')
    await userEvent.click(dock().getByRole('button', { name: '返回' }))
    expect(place()).toBe('/overview?')
  })

  it('stays when automatic opening is off, and remembers the choice', async () => {
    const copilot = start('/overview', PRODUCT)
    await openPanel()
    await userEvent.click(await screen.findByRole('switch', { name: '自動開啟相關畫面' }))
    expect(localStorage.getItem('ct.copilot.autoOpen')).toBe('off')
    await ask()
    copilot.finish()
    expect(await screen.findByRole('button', { name: /^開啟：產品風險/ })).toBeInTheDocument()
    expect(place()).toBe('/overview?')
  })

  it('stays when the user has moved on, and keeps the running question', async () => {
    const copilot = start('/overview', PRODUCT)
    await openPanel()
    await ask()
    await userEvent.click(screen.getByRole('link', { name: '物料風險', hidden: true }))
    await screen.findByRole('heading', { level: 1, name: '物料風險' })
    expect(dock().getByText('哪個產品最危險？')).toBeInTheDocument()
    copilot.finish()
    expect(await screen.findByRole('button', { name: /^開啟：產品風險/ })).toBeInTheDocument()
    expect(place()).toBe('/materials?')
  })

  it('stays when the next question has been begun, and keeps that text on another page', async () => {
    const copilot = start('/overview', PRODUCT)
    await openPanel()
    await ask()
    await userEvent.type(screen.getByLabelText('供應鏈問題'), '下一題')
    copilot.finish()
    await userEvent.click(await screen.findByRole('button', { name: /^開啟：產品風險/ }))
    expect(place()).toBe('/risks?1001')
    expect(screen.getByLabelText('供應鏈問題')).toHaveValue('下一題')
  })

  it('only offers the materials page, on the tab with suppliers', async () => {
    const copilot = start('/overview', MATERIALS)
    await openPanel()
    await ask()
    copilot.finish()
    await userEvent.click(await screen.findByRole('button', { name: '開啟：物料風險 · 基準情境' }))
    expect(window.location.pathname).toBe('/materials')
    expect(await screen.findByRole('tab', { name: '供應與處置' })).toHaveAttribute('aria-selected', 'true')
  })

  it('shows by address the week, the metric and the chart an answer is about', async () => {
    const first = start('/capacity?scenario=Baseline&plant=P1&week=2017-03-12', null)
    expect(await screen.findByText(/標示週：2017-03-12，產能利用率 \d/)).toBeInTheDocument()
    first.view.unmount()
    const second = start('/scenarios?metric=backlog', null)
    expect(await screen.findByRole('tab', { name: '期末累積欠單' })).toHaveAttribute('aria-selected', 'true')
    second.view.unmount()
    start('/overview?show=weekly', null)
    expect(await screen.findByRole('img', { name: '每週庫存、積壓與流失銷售' })).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: '庫存、欠單與流失銷售週次趨勢圖' })).not.toBeChecked()  // the saved view is unchanged
  })

  it('does not send while a Chinese word is being composed', async () => {
    start('/overview', PRODUCT)
    await openPanel()
    const input = await screen.findByLabelText('供應鏈問題')
    await userEvent.type(input, '產品')
    fireEvent.keyDown(input, { key: 'Enter', isComposing: true })
    expect(input).toHaveValue('產品')
    expect(screen.queryByText(/AI 正在讀取計畫/)).not.toBeInTheDocument()
  })

  it('folds into a bar on a phone, so that the opened page is visible', async () => {
    const copilot = start('/overview', PRODUCT, false)
    await openPanel()
    await ask()
    copilot.finish()
    const bar = await screen.findByRole('region', { name: 'AI Copilot 決策輔助' })
    expect(bar).toHaveTextContent('產品風險 · Trail Running Shoe · 基準情境')
    expect(screen.queryByLabelText('供應鏈問題')).not.toBeInTheDocument()
    window.history.back()  // the bar must not call the page of the answer the page on screen any more
    await userEvent.click(await within(bar).findByRole('button', { name: /^開啟：產品風險/ }))
    expect(place()).toBe('/risks?1001')
    expect(within(bar).getByText('目前畫面')).toBeInTheDocument()
    await userEvent.click(within(bar).getByRole('button', { name: '看回答' }))
    expect(await screen.findByText('答案在這裡。')).toBeInTheDocument()
  })
})
