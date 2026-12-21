import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import i18n from '../i18n'
import { mockFetch } from '../test/fetchMock'
import pages from '../test/fixtures/pages.json'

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
    await userEvent.click(screen.getByRole('tab', { name: /未來幾週會缺貨的產品/ }))
    const short = screen.getByRole('table', { name: '未來幾週會缺貨的產品' })
    expect(within(short).getByText('產能不足：產線 P1-SK（含備線）已滿')).toBeInTheDocument()
    expect(within(short).getAllByRole('link', { name: '調查原因' })[0]).toHaveAttribute('href', expect.stringContaining('/investigation?scenario=Baseline&plant='))
    await userEvent.click(screen.getByRole('tab', { name: /本週要下的採購單/ }))
    expect(screen.getByText('本週要下的採購單 · 共 20 項，未完成 20 項')).toBeInTheDocument()
    await userEvent.click(within(screen.getByRole('table', { name: '本週要下的採購單' })).getByRole('checkbox', { name: '完成 PPO-Baseline-0001' }))
    await vi.waitFor(() => {
      const call = fetch.mock.calls.find(([url]) => String(url) === '/api/plan/thisweek/done')
      expect(call).toBeTruthy()
      expect(JSON.parse(String(call![1]!.body))).toEqual({ scenario: 'Baseline', group: 'release', item: 'PPO-Baseline-0001', done: true })
    })
  })

  it('Risks opens the product dashboard and hands off to the root cause investigation', async () => {
    mockFetch()
    renderAt('/risks')
    expect(await screen.findByRole('heading', { level: 1, name: '產品風險監控' })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Trail Running Shoe' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: '整體規劃風險統計' })).toBeInTheDocument()
    const forecast = screen.getByRole('table', { name: '未來各週欠單預測' })
    expect(within(forecast).getAllByRole('row')).toHaveLength(2)
    expect(within(forecast).getAllByRole('columnheader')).toHaveLength(17)
    await userEvent.click(screen.getByRole('button', { name: '累積欠單' }))
    expect(within(forecast).getByRole('rowheader', { name: '累積欠單' })).toBeInTheDocument()
    const values = within(forecast).getAllByRole('cell').map((cell) => cell.textContent)
    expect(values[10]).toBe('5,316.4')
    expect(values[11]).toBe('1,821.2') // backlog falls after prior orders are fulfilled
    expect(screen.getByRole('checkbox', { name: '需求' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: '生產' })).not.toBeChecked()
    await userEvent.click(screen.getByRole('checkbox', { name: '生產' }))
    expect(screen.getByRole('checkbox', { name: '生產' })).toBeChecked()
    await userEvent.click(screen.getByRole('checkbox', { name: '需求' }))
    await userEvent.click(screen.getByRole('checkbox', { name: '生產' }))
    expect(screen.getByText('請選擇至少一項指標以顯示趨勢。')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: '根因調查' }))
    expect(window.location.pathname).toBe('/investigation')
    expect(new URLSearchParams(window.location.search).get('week')).toBe('2017-02-05')
    expect(await screen.findByText('本週有 1,100.0 件需求未能滿足。主要限制：原料不足：Waterproof breathable membrane。')).toBeInTheDocument()
    expect(screen.getByText('規劃優先順序：2；分配順序：5')).toBeInTheDocument()
  })

  it('searches products, keeps detail aligned with the selected product, and exposes thresholds near the top', async () => {
    const base = mockFetch()
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).includes('/api/plan/risks/product?') && String(input).includes('product=1002'))
        return Response.json({ ...pages.product, product_id: '1002', name: 'Road Running Shoe' })
      return base(input, init)
    }))
    renderAt('/risks')
    expect(await screen.findByRole('heading', { name: 'Trail Running Shoe' })).toBeInTheDocument()
    const settings = screen.getByRole('button', { name: /風險判斷標準/ })
    expect(settings).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(settings)
    expect(settings).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('spinbutton', { name: /需求滿足率低於/ })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('combobox', { name: '搜尋或選擇產品' }))
    await userEvent.click(await screen.findByRole('option', { name: 'Road Running Shoe (1002)' }))
    expect(new URLSearchParams(window.location.search).get('product')).toBe('1002')
    expect(await screen.findByRole('heading', { name: 'Road Running Shoe' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Trail Running Shoe' })).not.toBeInTheDocument()
  })

  it('preserves threshold field names and submits the full existing configuration', async () => {
    const fetch = mockFetch({ 'POST /api/plan/risk-thresholds': () => Response.json({ ...pages.risks.thresholds, is_default: false }) })
    renderAt('/risks')
    await userEvent.click(await screen.findByRole('button', { name: /風險判斷標準/ }))
    const field = screen.getByRole('spinbutton', { name: /需求滿足率低於/ })
    await userEvent.clear(field)
    await userEvent.type(field, '99')
    await userEvent.tab()
    await vi.waitFor(() => {
      const call = fetch.mock.calls.find(([url]) => String(url) === '/api/plan/risk-thresholds')
      expect(call).toBeTruthy()
      const body = JSON.parse(String(call![1]!.body))
      expect(body.values).toEqual({ ...pages.risks.thresholds.values, at_risk_fulfillment_below: 99 })
    })
  })

  it('moves a legacy scenario-risk deep link into Scenario Planning', async () => {
    mockFetch()
    renderAt('/risks?tab=scenario&scenario=Baseline')
    expect(await screen.findByRole('heading', { level: 1, name: '情境' })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/scenarios')
    expect(window.location.search).toContain('view=risk')
    expect(await screen.findByRole('button', { name: '情境風險' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('prevents scenario recalculation when an adjustment is empty or out of range', async () => {
    mockFetch()
    renderAt('/scenarios')
    await userEvent.click(await screen.findByRole('button', { name: '調整需求與產能條件' }))
    const recalculate = screen.getByRole('button', { name: '重新計算' })
    const demand = screen.getByRole('spinbutton', { name: '需求增減 %' })
    expect(recalculate).toBeEnabled()
    await userEvent.clear(demand)
    expect(recalculate).toBeDisabled()
    await userEvent.type(demand, '101')
    expect(recalculate).toBeDisabled()
  })

  it('a legacy heat-map hand-off (plant and week) opens the investigation route', async () => {
    mockFetch()
    renderAt('/risks?scenario=Baseline&plant=P1&week=2017-01-29')
    expect(await screen.findByRole('heading', { level: 1, name: '根因調查' })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/investigation')
    expect(window.location.search).toContain('plant=P1')
  })

  it('Plant bottlenecks shows the cards and the line view', async () => {
    mockFetch()
    renderAt('/risks?tab=plant')
    const card = await screen.findByTestId('plant-card-P1')
    expect(window.location.pathname).toBe('/capacity')
    expect(card).toHaveTextContent('16/16 週產能不足 · 產能缺口 1,484.3 小時')
    expect(await screen.findByText('P1 產線')).toBeInTheDocument()
    expect(screen.getByText('16 週中有 16 週產能不足，第一次在 2017-01-08 那一週。')).toBeInTheDocument()
  })

  it('Materials shows the buyer sections and adds a pull-in to the countermeasures', async () => {
    const fetch = mockFetch({ '/api/plan/countermeasures/pull-in': () => Response.json({ base: 'Baseline', count: 1, levers: {} }) })
    renderAt('/materials')
    await userEvent.click(await screen.findByRole('tab', { name: '缺料影響' }))
    expect(screen.getByRole('button', { name: /Waterproof breathable membrane/ })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '自訂顯示內容' }))
    await userEvent.click(screen.getByRole('checkbox', { name: '完整物料指標' }))
    await userEvent.click(screen.getByRole('checkbox', { name: '採購與涵蓋週數明細' }))
    await userEvent.keyboard('{Escape}')
    await userEvent.click(screen.getByRole('button', { name: '查看完整物料指標' }))
    expect(screen.getByText('受缺料影響的產品數')).toBeInTheDocument()
    expect(screen.getByText('17 筆應及早下單')).toBeInTheDocument()   // Owner wording (W1 review, now in dashboard/locales)
    await userEvent.click(screen.getByRole('tab', { name: '供應與處置' }))
    expect(await screen.findByRole('heading', { name: '催料建議' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: '供應商摘要' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '訂單、涵蓋率與每週明細' }))
    expect(screen.getByText('17 筆缺口已來不及下單')).toBeInTheDocument()
    // W3-0: KPI, page guide, supplier overview over a time range, order schedule, split expedite columns.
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

  it('shows each shortage material supplier inline and expands its existing supply context', async () => {
    const fetch = mockFetch()
    renderAt('/materials')
    const material = await screen.findByRole('button', { name: /Waterproof breathable membrane/ })
    expect(within(material).getByText('供應商：Membrane Supplier A')).toBeInTheDocument()
    await userEvent.click(material)
    expect(material).toHaveAttribute('aria-expanded', 'true')
    const detail = document.getElementById(material.getAttribute('aria-controls')!)!
    expect(within(detail).getByText('前置時間（週）')).toBeInTheDocument()
    expect(within(detail).getByText('2017-01-29 – 2017-02-19 (4)')).toBeInTheDocument()
    await vi.waitFor(() => expect(fetch.mock.calls.some(([url]) =>
      String(url).startsWith('/api/plan/materials?') && String(url).includes('plant=P1') && String(url).includes('material=MEMBRANE'))).toBe(true))
    expect(await screen.findByRole('heading', { name: '原料供需時間軸' })).toBeInTheDocument()
    await userEvent.click(material)
    expect(material).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('heading', { name: '原料供需時間軸' })).not.toBeInTheDocument()
    expect(new URLSearchParams(window.location.search).has('material')).toBe(false)
  })

  it('opens the matching shortage and timeline from a material deep link', async () => {
    mockFetch()
    renderAt('/materials?scenario=Baseline&plant=P1&material=MEMBRANE')
    const material = await screen.findByRole('button', { name: /Waterproof breathable membrane/ })
    expect(material).toHaveAttribute('aria-expanded', 'true')
    expect(await screen.findByRole('heading', { name: '原料供需時間軸' })).toBeInTheDocument()
  })
})
