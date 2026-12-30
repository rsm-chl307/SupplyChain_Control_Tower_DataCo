import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import i18n from '../i18n'
import { mockFetch } from '../test/fetchMock'

function renderAt(path: string) {
  window.history.pushState({}, '', path)
  return render(<App />)
}

describe('platform workflow', () => {
  beforeEach(async () => { await i18n.changeLanguage('zh-TW'); mockFetch() })
  afterEach(() => vi.unstubAllGlobals())

  it('shows a separate page tour once, closes it, and reopens it from the header', async () => {
    localStorage.removeItem('ct.pageIntro.v1.overview')
    const first = renderAt('/overview')
    const introduction = await screen.findByRole('dialog', { name: '頁面導覽' })
    expect(introduction).toHaveTextContent('總覽呈現目前規劃的整體狀態。')
    expect(introduction).toHaveTextContent('調查原因並比較規劃情境')
    expect(within(introduction).queryByRole('link', { name: '使用指南' })).not.toBeInTheDocument()
    await userEvent.click(within(introduction).getByRole('button', { name: '略過' }))
    expect(localStorage.getItem('ct.pageIntro.v1.overview')).toBe('done')
    first.unmount()
    const second = renderAt('/overview')
    await screen.findByRole('heading', { level: 1, name: '計畫總覽' })
    expect(screen.queryByRole('dialog', { name: '頁面導覽' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '頁面導覽' }))
    expect(await screen.findByRole('dialog', { name: '頁面導覽' })).toBeInTheDocument()
    await userEvent.click(within(screen.getByRole('dialog', { name: '頁面導覽' })).getByRole('button', { name: '開始' }))
    second.unmount()
    renderAt('/overview?intro=1')
    expect(await screen.findByRole('dialog', { name: '頁面導覽' })).toHaveTextContent('總覽呈現目前規劃的整體狀態。')
  })

  it('persists optional sections by page and restores defaults without hiding key metrics', async () => {
    const first = renderAt('/overview')
    await screen.findByTestId('summary-risk')
    expect(screen.getByTestId('summary-risk')).toHaveTextContent('15')
    const detail = screen.getByRole('checkbox', { name: '需求滿足率與生產涵蓋率指標' })
    expect(detail).not.toBeChecked()
    await userEvent.click(detail)
    expect(screen.getByTestId('kpi-Demand_Fulfillment_Rate')).toBeInTheDocument()
    first.unmount()
    const second = renderAt('/overview')
    expect(await screen.findByTestId('kpi-Demand_Fulfillment_Rate')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '恢復此頁預設內容' }))
    expect(screen.queryByTestId('kpi-Demand_Fulfillment_Rate')).not.toBeInTheDocument()
    expect(screen.getByTestId('summary-risk')).toHaveTextContent('15')
    second.unmount()
    renderAt('/risks')
    await screen.findByRole('heading', { level: 1, name: '產品風險監控' })
    await userEvent.click(screen.getByRole('button', { name: '自訂顯示內容' }))
    expect(screen.getByRole('checkbox', { name: '產品每週與情境明細' })).not.toBeChecked()
  })

  it('keeps saved Overview choices from the earlier grouped customization', async () => {
    localStorage.setItem('ct.view.v1.overview', JSON.stringify({ explore: false, details: true, copilot: false }))
    renderAt('/overview')
    await screen.findByTestId('summary-risk')
    expect(screen.getByRole('checkbox', { name: '缺貨原因圖預覽' })).not.toBeChecked()
    expect(screen.getByRole('checkbox', { name: '需求滿足率與生產涵蓋率指標' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: '庫存、欠單與流失銷售週次趨勢圖' })).toBeChecked()
  })

  it('offers metric help on click and a way back that preserves product context', async () => {
    renderAt('/risks?scenario=Baseline&product=1001')
    await screen.findByRole('heading', { name: 'Trail Running Shoe' })
    const help = screen.getAllByRole('button', { name: '指標說明' })[0]
    await userEvent.click(help)
    expect((await screen.findAllByText(/當週需求中尚未被滿足的數量|需求滿足率/)).length).toBeGreaterThan(0)
    await userEvent.keyboard('{Escape}')
    await userEvent.click(within(screen.getByRole('main')).getByRole('link', { name: '根因調查' }))
    expect(window.location.pathname).toBe('/investigation')
    const steps = window.history.length
    expect(screen.queryByRole('link', { name: '返回先前分析' })).not.toBeInTheDocument() // the header leads there already
    await userEvent.click(screen.getByRole('button', { name: '返回' }))
    await waitFor(() => expect(window.location.pathname).toBe('/risks'))
    expect(window.history.length).toBe(steps) // a step back, so that the next Back does not return to the investigation
    expect(new URLSearchParams(window.location.search).get('product')).toBe('1001')
  })

  it('offers the way to the origin of an analysis when it is not the step before', async () => {
    renderAt(`/investigation?scenario=Baseline&product=1001&from=${encodeURIComponent('/risks?scenario=Baseline&product=1001')}`)
    const back = await screen.findByRole('link', { name: '返回先前分析' })
    expect(back).toHaveAttribute('href', '/risks?scenario=Baseline&product=1001')
    await userEvent.click(back)
    await waitFor(() => expect(window.location.pathname).toBe('/risks'))
  })

  it('returns to the tab that was open, and does not stop at a change of the scenario', async () => {
    renderAt('/materials')
    await userEvent.click(await screen.findByRole('tab', { name: '供應與處置' }))
    expect(window.location.search).toContain('area=supply')
    const steps = window.history.length
    await userEvent.click(screen.getByRole('combobox', { name: '目前情境' }))
    await userEvent.click((await screen.findAllByRole('option'))[1])
    expect(window.history.length).toBe(steps)
    act(() => window.history.back())
    await waitFor(() => expect(window.location.search).not.toContain('area=supply'))
    expect(window.location.pathname).toBe('/materials')
  })

  it('has a back button on every page: the step before, or one level up without one', async () => {
    renderAt('/settings')
    await screen.findByRole('heading', { level: 1, name: '設定' })
    await userEvent.click(screen.getByRole('button', { name: '開啟導覽選單' }))
    await userEvent.click(await screen.findByRole('link', { name: '使用指南' }))
    expect(await screen.findByRole('heading', { level: 1, name: '使用指南' })).toBeInTheDocument()
    const back = () => userEvent.click(screen.getByRole('button', { name: '返回' }))
    await back()
    await waitFor(() => expect(window.location.pathname).toBe('/settings'))
    const steps = window.history.length
    await back() // opened directly: there is no step before
    await waitFor(() => expect(window.location.pathname).toBe('/overview'))
    await back() // not back to the settings
    await waitFor(() => expect(window.location.pathname).toBe('/'))
    expect(window.history.length).toBe(steps)
  })

  it('closes the guide with Back and stays on the page', async () => {
    renderAt('/settings')
    await screen.findByRole('heading', { level: 1, name: '設定' })
    await userEvent.click(within(screen.getByRole('banner')).getByRole('button', { name: '使用說明' }))
    expect(await screen.findByRole('navigation', { name: '目錄' })).toBeInTheDocument()
    act(() => window.history.back())
    await waitFor(() => expect(screen.queryByRole('navigation', { name: '目錄' })).not.toBeInTheDocument())
    expect(window.location.pathname).toBe('/settings')
  })

  it('opens Settings and the full User Guide without starting a plan', async () => {
    const fetch = vi.mocked(globalThis.fetch)
    const settings = renderAt('/settings')
    expect(await screen.findByRole('heading', { level: 1, name: '設定' })).toBeInTheDocument()
    expect(fetch.mock.calls.some(([url]) => String(url) === '/api/plan')).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: '切換為淺色模式' }))
    expect(localStorage.getItem('ct.mode')).toBe('light')
    settings.unmount()
    renderAt('/guide')
    expect(await screen.findByRole('heading', { name: '使用指南' })).toBeInTheDocument()
    expect(await screen.findByRole('navigation', { name: '目錄' })).toBeInTheDocument()
  })
})
