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

  it('shows a compact summary and reveals the full cause and KPI analysis on demand', async () => {
    mockFetch()
    renderAt('/overview')
    expect(await screen.findByTestId('summary-risk')).toHaveTextContent('15')
    expect(screen.getByText(/主要限制：產線產能不足，占缺口 81.3%/)).toBeInTheDocument()
    expect(screen.getByText('Trail Running Shoe')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '展開完整分析' }))
    expect(screen.getByTestId('cause-conclusion')).toHaveTextContent('81.3% 的生產缺口來自產線產能不足，主要是 Running-shoe assembly (P1-FW1)。')
    await userEvent.click(screen.getByRole('button', { name: '完整指標與每週資料' }))
    expect(within(screen.getByTestId('kpi-Demand_Fulfillment_Rate')).getByText('97.7%')).toBeInTheDocument()
    expect(within(screen.getByTestId('kpi-Ending_Backlog')).getByText('17,496.4')).toBeInTheDocument()
    expect(screen.getByText('建議採購單')).toBeInTheDocument()
  })

  it('switches scenario through the URL and shows changes vs Baseline', async () => {
    mockFetch()
    renderAt('/overview')
    await screen.findByTestId('summary-risk')
    await userEvent.click(screen.getByRole('tab', { name: '條件改變會如何' }))
    await userEvent.click(screen.getByRole('button', { name: '需求及產能變動' }))
    expect(window.location.search).toBe('?scenario=Combined_Stress')
    const tile = await screen.findByTestId('summary-fulfillment')
    const value = fixture.overview_Combined_Stress.tiles[0]
    expect(within(tile).getByText(`${(value.value! * 100).toFixed(1)}%`)).toBeInTheDocument()
  })

  it('opens the risk summary with the selected scenario in the URL', async () => {
    mockFetch()
    renderAt('/overview?scenario=Combined_Stress')
    await screen.findByTestId('summary-risk')
    await userEvent.click(screen.getByTestId('summary-risk'))
    expect(window.location.pathname).toBe('/risks')
    expect(window.location.search).toContain('scenario=Combined_Stress')
    expect(window.location.search).not.toContain('tab=')
  })

  it('autoloads the demo when no plan is loaded', async () => {
    const fetch = mockFetch({}, { planLoaded: false })
    renderAt('/overview')
    expect(await screen.findByText(/正在載入擴充示範計畫/)).toBeInTheDocument()
    await vi.waitFor(() => expect(fetch.mock.calls.some(([url]) => String(url) === '/api/plan/demo')).toBe(true))
  })

  it('renders the Scenarios comparison table', async () => {
    mockFetch()
    renderAt('/scenarios')
    expect(await screen.findByRole('heading', { level: 1, name: '情境' })).toBeInTheDocument()
    expect(await screen.findByText('請選擇參考情境和比較情境；系統不會自動決定比較基準。')).toBeInTheDocument()
    // jsdom has no layout, so the grid virtualizes its rows away; Playwright checks the cells.
    await userEvent.click(screen.getByRole('button', { name: '查看完整情境比較表' }))
    expect(screen.getByRole('grid', { name: '情境比較' })).toBeInTheDocument()
  })
})
