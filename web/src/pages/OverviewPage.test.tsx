import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import i18n from '../i18n'
import { mockFetch } from '../test/fetchMock'
import fixture from '../test/fixtures/plan.json'

function renderAt(path: string) {
  window.history.pushState({}, '', path)
  return render(<App />)
}

describe('overview page', () => {
  beforeEach(async () => { await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('shows a compact summary and renders selected KPI groups and charts directly', async () => {
    mockFetch()
    renderAt('/overview')
    expect(await screen.findByTestId('summary-risk')).toHaveTextContent('15')
    expect(screen.getByText(/主要限制：產線產能不足，占缺口 81.3%/)).toBeInTheDocument()
    expect(screen.getByText('Trail Running Shoe')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: '完整缺貨原因分析圖' }))
    expect(screen.getByTestId('cause-conclusion')).toHaveTextContent('81.3% 的生產缺口來自產線產能不足，主要是 Running-shoe assembly (P1-FW1)。')
    await userEvent.click(screen.getByRole('checkbox', { name: '需求滿足率與生產涵蓋率指標' }))
    expect(within(screen.getByTestId('kpi-Demand_Fulfillment_Rate')).getByText('97.7%')).toBeInTheDocument()
    expect(screen.queryByTestId('kpi-Ending_Backlog')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: '產能利用率、期末欠單與流失銷售指標' }))
    expect(within(screen.getByTestId('kpi-Ending_Backlog')).getByText('17,496.4')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: '物料、產線與採購指標' }))
    expect(screen.getByText('建議採購單')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: '庫存、欠單與流失銷售週次趨勢圖' }))
    expect(screen.getByRole('img', { name: '每週庫存、積壓與流失銷售' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'AI Copilot 決策輔助' }))
    expect(await screen.findByRole('heading', { name: 'AI Copilot' })).toBeInTheDocument()
    expect(screen.queryByText('預覽功能')).not.toBeInTheDocument()
  })

  it('switches scenario through the URL and shows changes vs Baseline', async () => {
    mockFetch()
    renderAt('/overview')
    await screen.findByTestId('summary-risk')
    await userEvent.click(screen.getByRole('tab', { name: '條件改變會如何' }))
    await userEvent.click(screen.getByRole('button', { name: '需求及產能變動' }))
    expect(new URLSearchParams(window.location.search).get('scenario')).toBe('Combined_Stress')
    const tile = await screen.findByTestId('summary-fulfillment')
    const value = fixture.overview_Combined_Stress.tiles[0]
    expect(within(tile).getByText(`${(value.value! * 100).toFixed(1)}%`)).toBeInTheDocument()
  })

  it('lets each exploration preview be selected independently without hiding the core summary', async () => {
    mockFetch()
    renderAt('/overview')
    await screen.findByTestId('summary-risk')
    await userEvent.click(screen.getByRole('checkbox', { name: '缺貨原因圖預覽' }))
    expect(screen.queryByRole('tab', { name: '缺口來自哪裡' })).not.toBeInTheDocument()
    expect(screen.getByRole('tab', { name: '哪些工廠吃緊' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: '工廠產能預覽' }))
    await userEvent.click(screen.getByRole('checkbox', { name: '情境差異預覽' }))
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.getByTestId('summary-risk')).toHaveTextContent('15')
  })

  it('opens the risk summary with the selected scenario in the URL', async () => {
    mockFetch()
    renderAt('/overview?scenario=Combined_Stress')
    await screen.findByTestId('summary-risk')
    await userEvent.click(within(screen.getByTestId('summary-risk')).getByRole('link'))
    expect(window.location.pathname).toBe('/risks')
    expect(window.location.search).toContain('scenario=Combined_Stress')
    expect(window.location.search).not.toContain('tab=')
  })

  it('offers two ways to start when no plan is loaded, and loads the demo only on request', async () => {
    const fetch = mockFetch({}, { planLoaded: false })
    renderAt('/overview')
    const load = await screen.findByRole('button', { name: '載入 Demo' })
    expect(screen.getByRole('link', { name: '匯入資料' })).toHaveAttribute('href', '/data?source=upload')
    const posts = () => fetch.mock.calls.filter(([url]) => String(url).endsWith('/api/plan/demo'))
    expect(posts()).toHaveLength(0)
    await userEvent.click(load)
    expect(await screen.findByText(/正在載入擴充示範計畫|計畫無法執行或載入/)).toBeInTheDocument()
    expect(posts()).toHaveLength(1)
  })

  it('renders the Scenarios comparison table', async () => {
    mockFetch()
    renderAt('/scenarios')
    expect(await screen.findByRole('heading', { level: 1, name: '情境' })).toBeInTheDocument()
    expect(await screen.findByText('請選擇參考情境和比較情境；系統不會自動決定比較基準。')).toBeInTheDocument()
    // jsdom has no layout, so the grid virtualizes its rows away; Playwright checks the cells.
    await userEvent.click(screen.getByRole('button', { name: '自訂顯示內容' }))
    await userEvent.click(screen.getByRole('checkbox', { name: '情境比較資料表' }))
    await userEvent.keyboard('{Escape}')
    await userEvent.click(screen.getByRole('button', { name: '查看完整情境比較表' }))
    expect(screen.getByRole('grid', { name: '情境比較' })).toBeInTheDocument()
  })
})
