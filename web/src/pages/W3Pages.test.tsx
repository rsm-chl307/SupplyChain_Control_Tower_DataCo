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

const body = (fetch: ReturnType<typeof mockFetch>, url: string) => {
  const call = fetch.mock.calls.find(([u]) => String(u) === url)
  return call ? JSON.parse(String(call[1]!.body)) : undefined
}

describe('W3 countermeasure simulation', () => {
  beforeEach(async () => { await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('adds a priority lever for the default base scenario', async () => {
    const fetch = mockFetch({ '/api/plan/countermeasures/levers': () => Response.json(pages.countermeasures.set) })
    renderAt('/scenarios')
    const panel = await screen.findByTestId('countermeasures')
    expect(within(panel).getByRole('combobox', { name: '以哪個情境為基礎' })).toHaveTextContent('需求及產能變動')
    expect(within(panel).getByText('尚未加入對策。可在上方加入，或在「物料」頁的催料建議按「加入對策」。')).toBeInTheDocument()
    expect(within(panel).getByRole('button', { name: '以「需求及產能變動」執行對策模擬' })).toBeDisabled()
    await userEvent.click(within(panel).getByRole('tab', { name: '調整優先順序' }))
    await userEvent.click(within(panel).getByRole('button', { name: '加入' }))
    await vi.waitFor(() => expect(body(fetch, '/api/plan/countermeasures/levers'))
      .toEqual({ base: 'Combined_Stress', kind: 'Priority_Changes', product: '1001', priority: 3 }))
  })

  it('words a refused lever with the engine limit', async () => {
    mockFetch({ '/api/plan/countermeasures/levers': () => Response.json(
      { detail: { code: 'CM_HOURS', params: { line: 'Running-shoe assembly (P1-FW1)', week: '2017-01-08', max: '40' } } }, { status: 422 }) })
    renderAt('/scenarios')
    const panel = await screen.findByTestId('countermeasures')
    await userEvent.click(within(panel).getByRole('tab', { name: '調整優先順序' }))
    await userEvent.click(within(panel).getByRole('button', { name: '加入' }))
    expect(await within(panel).findByText('Running-shoe assembly (P1-FW1) 在 2017-01-08 週最多只能加開 40 小時（一週 168 小時）。')).toBeInTheDocument()
  })

  it('shows the active set and the side-by-side result after a run', async () => {
    const fetch = mockFetch({
      '/api/plan/countermeasures': () => Response.json(pages.countermeasures_run),
      '/api/plan/countermeasures/run': () => Response.json({ id: 'job1', kind: 'countermeasures', status: 'queued' }),
      '/api/jobs/job1': () => Response.json({ id: 'job1', kind: 'countermeasures', status: 'done', result: { run_id: 'R-2' } }),
    })
    renderAt('/scenarios')
    const panel = await screen.findByTestId('countermeasures')
    expect(within(panel).getByText('目前的對策（2 項）')).toBeInTheDocument()
    expect(within(panel).getByText('Running-shoe assembly (P1-FW1)：2017-01-15 週加開 8 小時')).toBeInTheDocument()
    expect(within(panel).getByText('Compression Socks (1010)：優先順序改為 3')).toBeInTheDocument()
    expect(within(panel).getByRole('combobox', { name: '以哪個情境為基礎' })).toHaveAttribute('aria-disabled', 'true')
    const result = within(panel).getByTestId('cm-result')
    expect(within(result).getByText('需求及產能變動 與 需求及產能變動 + 對策 比較')).toBeInTheDocument()
    const rate = within(result).getByText('需求滿足率').closest('tr')!
    expect(within(rate).getAllByRole('cell').map((c) => c.textContent)).toEqual(['需求滿足率', '87.7%', '87.6%', '-0.0 pp'])
    const units = within(result).getByText('無法生產的數量（件）').closest('tr')!
    expect(within(units).getAllByRole('cell').map((c) => c.textContent)).toEqual(['無法生產的數量（件）', '798,062.9', '802,384.9', '+4,322.0'])
    expect(within(result).getByRole('link', { name: '到總覽查看「需求及產能變動 + 對策」' }))
      .toHaveAttribute('href', '/overview?scenario=Combined_Stress_Countermeasures')
    await userEvent.click(within(panel).getByRole('button', { name: '以「需求及產能變動」執行對策模擬' }))
    await vi.waitFor(() => expect(fetch.mock.calls.some(([u]) => String(u) === '/api/jobs/job1')).toBe(true))
    expect(await screen.findByText('已加入對策情境。')).toBeInTheDocument()
  })
})

describe('W3 Data page', () => {
  beforeEach(async () => { await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('shows demos, the active run downloads, templates and the privacy notice; uploads a raw CSV', async () => {
    const fetch = mockFetch({ 'PUT /api/data/uploads/products': () => Response.json(pages.data_schema_orders.uploads[0]) })
    renderAt('/data')
    expect(await screen.findByRole('heading', { name: '資料' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '載入示範計畫' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '載入擴充示範計畫' })).toBeInTheDocument()
    const outputs = await screen.findByTestId('published-outputs')
    expect(within(outputs).getByRole('link', { name: '下載 KPI 結果' })).toHaveAttribute('href', '/api/data/outputs/performance_result.csv')
    expect(within(outputs).getByRole('link', { name: '下載執行清單' })).toHaveAttribute('href', '/api/data/outputs/run_manifest.json')
    expect(within(outputs).getByText(/^目前結果：sequential_.* · 上傳資料 · web-user-upload-v1 · /)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: '上傳規劃資料' }))
    expect(screen.getByTestId('privacy-notice')).toHaveTextContent('原始 CSV 檔不會被傳送')
    // The template links sit in a collapsed accordion (in the DOM, hidden from the accessibility tree).
    expect((await screen.findByText('產品 範本')).closest('a')).toHaveAttribute('href', '/api/data/templates/products')
    expect(screen.getByText('必填檔案：已上傳 0／4')).toBeInTheDocument()
    const file = new File(['Product_ID,Product_Name\n1,Shoe\n'], 'products.csv', { type: 'text/csv' })
    await userEvent.upload(within(screen.getByTestId('upload-products')).getByLabelText('產品'), file)
    await vi.waitFor(() => {
      const call = fetch.mock.calls.find(([u, init]) => String(u) === '/api/data/uploads/products?name=products.csv' && init?.method === 'PUT')
      expect(call).toBeDefined()
      expect(call![1]!.body).toBe(file)
      expect((call![1]!.headers as Record<string, string>)['Content-Type']).toBe('text/csv')
    })
  })

  it('maps order lines, classifies the statuses, checks and runs the plan', async () => {
    const fetch = mockFetch({
      '/api/data/schema': () => Response.json(pages.data_schema_orders),
      '/api/data/inspect': () => Response.json(pages.data_inspect),
      '/api/data/check': () => Response.json(pages.data_check_ready),
      'POST /api/data/run': () => Response.json(pages.data_run_started),
      '/api/jobs/job-data': () => Response.json({ id: 'job-data', kind: 'plan', status: 'done', result: { run_id: 'R' } }),
    })
    renderAt('/data')
    await userEvent.click(await screen.findByRole('tab', { name: '上傳規劃資料' }))
    await userEvent.click(await screen.findByRole('button', { name: '訂單明細' }))
    expect(await screen.findByText('必填檔案：已上傳 4／4')).toBeInTheDocument()
    const statuses = await screen.findByTestId('status-eligibility')
    for (const [status, choice] of [['COMPLETE', '合格'], ['CANCELED', '排除'], ['SUSPECTED_FRAUD', '排除']]) {
      await userEvent.click(within(statuses).getByRole('combobox', { name: `來源狀態：${status}` }))
      await userEvent.click(await screen.findByRole('option', { name: choice }))
    }
    await userEvent.click(screen.getByRole('checkbox', { name: '此訂單明細是所述規劃歷史的完整擷取' }))
    await userEvent.click(screen.getByRole('button', { name: '驗證並執行規劃' }))
    expect(await screen.findByText('規劃已成功完成並發布。')).toBeInTheDocument()
    const sent = JSON.parse(String(fetch.mock.calls.find(([u]) => String(u) === '/api/data/check')![1]!.body))
    expect(sent).toMatchObject({
      demand_format: 'ORDER_LINES', start_week: '2017-01-08', end_week: '2017-01-22', source_is_complete: true,
      status_eligibility: { COMPLETE: true, CANCELED: false, SUSPECTED_FRAUD: false }, disrupted_plants: ['P1'],
    })
    expect(sent.mappings.demand).toEqual({ Product_ID: 'Product_ID', Order_Line_ID: 'Order_Line_ID', Date: 'Date', Quantity: 'Quantity', Status: 'Status' })
    expect(fetch.mock.calls.some(([u, init]) => String(u) === '/api/data/run' && init?.method === 'POST')).toBe(true)
    expect(within(screen.getByTestId('readiness')).getByText('資料狀態：可執行，輸入資料已通過規劃檢查。')).toBeInTheDocument()
  })

  it('lists what blocks the plan', async () => {
    mockFetch({ '/api/data/check': () => Response.json(pages.data_check_blocked) })
    renderAt('/data')
    await userEvent.click(await screen.findByRole('tab', { name: '上傳規劃資料' }))
    await userEvent.click(await screen.findByRole('button', { name: '驗證輸入' }))
    const report = await screen.findByTestId('readiness')
    expect(within(report).getByText('資料狀態：無法執行，請先處理下方列出的問題。')).toBeInTheDocument()
    expect(within(report).getByText('Upload the required Products CSV.')).toBeInTheDocument()
  })
})

describe('W3 user guide', () => {
  beforeEach(async () => { await i18n.changeLanguage('zh-TW'); sessionStorage.clear() })
  afterEach(() => vi.unstubAllGlobals())

  it('opens the chapters from the header and renders the guide Markdown', async () => {
    mockFetch()
    renderAt('/scenarios')
    await userEvent.click(await screen.findByRole('button', { name: '使用說明' }))
    const toc = await screen.findByRole('navigation', { name: '目錄' })
    expect(within(toc).getByText('01. 系統介紹')).toBeInTheDocument()
    const section = screen.getByTestId('guide-section')
    expect(within(section).getByText('情境規劃').tagName).toBe('STRONG')
    await userEvent.click(within(section).getByRole('button', { name: '主要功能' }))
    expect(within(section).getByRole('cell', { name: 'Product_ID' })).toBeInTheDocument()
    await userEvent.click(within(toc).getByText('02. 營運總覽'))
    expect(within(screen.getByTestId('guide-section')).getByRole('heading', { name: '營運總覽' })).toBeInTheDocument()
    await userEvent.click(within(toc).getByRole('button', { name: '重新顯示新手導覽' }))
    expect(await screen.findByRole('button', { name: i18n.t('tour.title') })).toHaveAttribute('aria-expanded', 'true')
    expect(await screen.findByText('1. ' + i18n.t('tour.step1.title'))).toBeInTheDocument()
  })
})
