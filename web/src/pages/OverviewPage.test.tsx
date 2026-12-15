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

  it('shows the alert, causes and KPI tiles from the engine values', async () => {
    mockFetch()
    renderAt('/overview')
    const alert = await screen.findByTestId('risk-alert')
    // 15 at-risk products and 114,995.7 units (engine values, formatted like ui_shell.format_quantity)
    expect(alert).toHaveTextContent('基準情境：15 項產品有風險，共 114,995.7 件需求未能在當週滿足。最吃緊的是 P1 工廠，16 週中有 16 週產能不足。')
    expect(screen.getByTestId('cause-conclusion')).toHaveTextContent('81.3% 的生產缺口來自產線產能不足，主要是 Running-shoe assembly (P1-FW1)。')
    expect(within(screen.getByTestId('kpi-Demand_Fulfillment_Rate')).getByText('97.7%')).toBeInTheDocument()
    expect(within(screen.getByTestId('kpi-Ending_Backlog')).getByText('17,496.4')).toBeInTheDocument()
    expect(screen.getByText('Trail Running Shoe')).toBeInTheDocument()
    expect(screen.getByText('建議採購單')).toBeInTheDocument()
  })

  it('switches scenario through the URL and shows changes vs Baseline', async () => {
    mockFetch()
    renderAt('/overview')
    await screen.findByTestId('risk-alert')
    await userEvent.click(within(screen.getByTestId('strip-Combined_Stress')).getByRole('button'))
    expect(window.location.search).toBe('?scenario=Combined_Stress')
    const tile = await screen.findByTestId('kpi-Demand_Fulfillment_Rate')
    const value = fixture.overview_Combined_Stress.tiles[0]
    expect(within(tile).getByText(`${(value.value! * 100).toFixed(1)}%`)).toBeInTheDocument()
    expect(within(tile).getByText(/-10\.1 pp 相較基準/)).toBeInTheDocument()
  })

  it('autoloads the demo when no plan is loaded', async () => {
    const fetch = mockFetch({}, { planLoaded: false })
    renderAt('/overview')
    expect(await screen.findByRole('status')).toHaveTextContent('正在載入擴充示範計畫')
    await vi.waitFor(() => expect(fetch.mock.calls.some(([url]) => String(url) === '/api/plan/demo')).toBe(true))
  })

  it('renders the Scenarios comparison table', async () => {
    mockFetch()
    renderAt('/scenarios')
    expect(await screen.findByRole('heading', { level: 1, name: '情境' })).toBeInTheDocument()
    expect(await screen.findByText('請選擇參考情境和比較情境；系統不會自動決定比較基準。')).toBeInTheDocument()
    // jsdom has no layout, so the grid virtualizes its rows away; Playwright checks the cells.
    expect(screen.getByRole('grid', { name: '情境比較' })).toBeInTheDocument()
  })
})
