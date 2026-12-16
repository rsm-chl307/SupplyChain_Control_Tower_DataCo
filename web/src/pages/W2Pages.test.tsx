import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import i18n from '../i18n'
import { mockFetch } from '../test/fetchMock'

function renderAt(path: string) {
  window.history.pushState({}, '', path)
  return render(<App />)
}

describe('W2 pages', () => {
  beforeEach(async () => { await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('This week lists the four groups and marks an item done through the API', async () => {
    const fetch = mockFetch()
    renderAt('/thisweek')
    expect(await screen.findByText('本週 = 規劃第 1 週（2017-01-08）。規劃從固定的起始週開始，與今天的日期無關。')).toBeInTheDocument()
    const release = screen.getByRole('table', { name: '本週要下的採購單' })
    expect(within(release).getAllByRole('row')).toHaveLength(21)
    const short = screen.getByRole('table', { name: '未來幾週會缺貨的產品' })
    expect(within(short).getByText('產能不足：產線 P1-SK（含備線）已滿')).toBeInTheDocument()
    expect(screen.getByText('· 共 20 項，未完成 20 項')).toBeInTheDocument()
    await userEvent.click(within(release).getByRole('checkbox', { name: '完成 PPO-Baseline-0001' }))
    await vi.waitFor(() => {
      const call = fetch.mock.calls.find(([url]) => String(url) === '/api/plan/thisweek/done')
      expect(call).toBeTruthy()
      expect(JSON.parse(String(call![1]!.body))).toEqual({ scenario: 'Baseline', group: 'release', item: 'PPO-Baseline-0001', done: true })
    })
  })

  it('Risks opens the product dashboard and hands off to the root cause investigation', async () => {
    mockFetch()
    renderAt('/risks')
    expect(await screen.findByRole('tab', { name: '產品風險', selected: true })).toBeInTheDocument()
    expect(await screen.findByText('產品儀表板：Trail Running Shoe（1001）')).toBeInTheDocument()
    expect(screen.getByText('16 週中有 8 週的需求沒在當週完全滿足，最早是 2017-02-05 這一週；其中 8 週所屬工廠產能不足。')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '調查產品' }))
    expect(new URLSearchParams(window.location.search).get('tab')).toBe('rca')
    expect(new URLSearchParams(window.location.search).get('week')).toBe('2017-02-05')
    expect(await screen.findByText('本週有 1,100.0 件需求未能滿足。主要限制：原料不足：Waterproof breathable membrane。')).toBeInTheDocument()
    expect(screen.getByText('規劃優先順序：2；分配順序：5')).toBeInTheDocument()
  })

  it('a heat-map hand-off (plant and week) opens the investigation tab', async () => {
    mockFetch()
    renderAt('/risks?scenario=Baseline&plant=P1&week=2017-01-29')
    expect(await screen.findByRole('tab', { name: '根因調查', selected: true })).toBeInTheDocument()
  })

  it('Plant bottlenecks shows the cards and the line view', async () => {
    mockFetch()
    renderAt('/risks?tab=plant')
    const card = await screen.findByTestId('plant-card-P1')
    expect(card).toHaveTextContent('16/16 週產能不足 · 產能缺口 1,484.3 小時')
    expect(await screen.findByText('P1 產線')).toBeInTheDocument()
    expect(screen.getByText('16 週中有 16 週產能不足，第一次在 2017-01-08 那一週。')).toBeInTheDocument()
  })

  it('Materials shows the buyer sections and adds a pull-in to the countermeasures', async () => {
    const fetch = mockFetch({ '/api/plan/countermeasures/pull-in': () => Response.json({ base: 'Baseline', count: 1, levers: {} }) })
    renderAt('/materials')
    expect(await screen.findByRole('heading', { name: '催料建議' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: '供應商摘要' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: '原料供需時間軸' })).toBeInTheDocument()
    expect(screen.getByText('17 筆缺口已來不及下單')).toBeInTheDocument()
    expect(screen.getByText('17 筆應及早下單')).toBeInTheDocument()   // Owner wording (W1 review, now in dashboard/locales)
    // W3-0: KPI, page guide, supplier overview over a time range, order schedule, split expedite columns.
    expect(screen.getByText('受缺料影響的產品數')).toBeInTheDocument()
    expect(within(screen.getByTestId('materials-guide')).getByText('建議採購單')).toBeInTheDocument()
    // Owner 2026-12-16: one week by default (the fixture is the API's default view).
    expect(fetch.mock.calls.some(([url]) => String(url).startsWith('/api/plan/materials?') && String(url).includes('span=1'))).toBe(true)
    const electronics = screen.getByTestId('supplier-Electronics Supplier A')
    expect(within(electronics).getByText('緊急')).toBeInTheDocument()
    expect(within(electronics).getByText('10,000 pc')).toBeInTheDocument()
    expect(screen.getByText('2017-01-08 這一週，要和每家供應商處理的事：缺料、要下的採購單、催料和來不及下單的缺口。依狀態排序，最緊急的在前。')).toBeInTheDocument()
    expect(screen.getByRole('table', { name: '下單時程' })).toBeInTheDocument()
    expect(screen.getAllByText('其餘 2,348 仍於 2017-02-05 到貨').length).toBeGreaterThan(0)
    await userEvent.click(screen.getByRole('button', { name: '全期' }))
    await vi.waitFor(() => expect(fetch.mock.calls.some(([url]) => String(url).startsWith('/api/plan/materials?') && String(url).includes('span=0'))).toBe(true))
    await userEvent.click(screen.getByRole('button', { name: '加入對策' }))
    await vi.waitFor(() => {
      const call = fetch.mock.calls.find(([url]) => String(url) === '/api/plan/countermeasures/pull-in')
      expect(JSON.parse(String(call![1]!.body))).toEqual({ scenario: 'Baseline', po_id: 'PO-0002', week: '2017-01-29' })
    })
    expect(await screen.findByText('已加入。請到「情境」頁的「對策模擬」執行。')).toBeInTheDocument()
  })
})
