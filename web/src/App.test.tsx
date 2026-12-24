import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import i18n from './i18n'
import { mockFetch } from './test/fetchMock'

function renderAt(path: string) {
  window.history.pushState({}, '', path)
  return render(<App />)
}

describe('app shell', () => {
  beforeEach(async () => { mockFetch(); await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('shows the product portfolio and enters the existing control tower', async () => {
    renderAt('/')
    expect(await screen.findByRole('heading', { level: 1, name: 'Operations Intelligence' })).toBeInTheDocument()
    expect(screen.getAllByText('Supply Chain Decision Intelligence Platform')).toHaveLength(2)
    expect(window.location.pathname).toBe('/')
    const portalNav = screen.getByRole('navigation', { name: '產品入口導覽' })
    expect(within(portalNav).getByRole('link', { name: '產品組合' })).toHaveAttribute('href', '#products')
    expect(within(portalNav).getByRole('link', { name: '平台能力' })).toHaveAttribute('href', '#capabilities')
    expect(screen.getByText('原物料規格合規檢測系統')).toBeInTheDocument()
    expect(screen.getByText('AI 輔助擷取（測試中，需密碼）')).toBeInTheDocument()
    expect(screen.getByText('原物料缺料風險監測平台')).toBeInTheDocument()
    expect(screen.getAllByText('In Development／開發中')).toHaveLength(1)
    expect(screen.getAllByRole('button', { name: 'Under Development／開發中' })).toHaveLength(1)
    expect(screen.getByRole('link', { name: /SpecGuard/ })).toHaveAttribute('href', '/specguard')
    expect(screen.queryByRole('link', { name: /Material Risk Monitor/ })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: 'Supply Chain Control Tower — Enter Platform／進入平台' }))
    expect(await screen.findByRole('heading', { level: 1, name: '計畫總覽' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '開啟導覽選單' }))
    const nav = screen.getByRole('navigation', { name: '頁面' })
    expect(within(nav).getAllByRole('link').map((item) => item.textContent)).toEqual([
      '總覽', '行動中心', '產品風險', '根因調查', '產能與瓶頸', '物料風險', '情境規劃', '資料與品質', '設定', '使用指南',
    ])
    expect(window.location.pathname).toBe('/overview')
  })

  it('gives every page its own URL', async () => {
    renderAt('/materials')
    expect(await screen.findByRole('heading', { level: 1, name: '物料風險' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '開啟導覽選單' }))
    await userEvent.click(within(screen.getByRole('navigation', { name: '頁面' })).getByRole('link', { name: '資料與品質' }))
    expect(window.location.pathname).toBe('/data')
    expect(await screen.findByRole('heading', { level: 1, name: '資料與品質' })).toBeInTheDocument()
    await vi.waitFor(() => expect(window.scrollTo).toHaveBeenCalledWith(0, 0))
  })

  it('switches language and remembers it', async () => {
    renderAt('/thisweek')
    await userEvent.click(await screen.findByRole('combobox', { name: '語言' }))
    await userEvent.click(await screen.findByRole('option', { name: 'English' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'This week' })).toBeInTheDocument()
    expect(localStorage.getItem('ct.locale')).toBe('en')
    expect(document.documentElement.lang).toBe('en')
  })

  it('starts dark, preserves a saved light preference, and marks a capacity deep link active', async () => {
    localStorage.removeItem('ct.mode')
    renderAt('/risks?scenario=Combined_Stress&tab=plant&plant=P1')
    expect(await screen.findByRole('heading', { level: 1, name: '產能與瓶頸' })).toBeInTheDocument()
    expect(window.location.pathname).toBe('/capacity')
    expect(screen.getByTestId('LightModeIcon')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '切換深色／淺色' }))
    expect(localStorage.getItem('ct.mode')).toBe('light')
    expect(screen.getByTestId('DarkModeIcon')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '開啟導覽選單' }))
    expect(within(screen.getByRole('navigation', { name: '頁面' })).getByRole('link', { name: '產能與瓶頸' })).toHaveAttribute('aria-current', 'page')
    expect(window.location.search).toContain('scenario=Combined_Stress')
    expect(window.location.search).toContain('plant=P1')
    localStorage.removeItem('ct.mode')
  })

  it('shows build info from the API in the footer', async () => {
    renderAt('/overview')
    expect(await screen.findByText(/abc1234/)).toBeInTheDocument()
  })

  it('shows a not-found page for unknown paths', async () => {
    renderAt('/nope')
    expect(await screen.findByText('找不到這一頁')).toBeInTheDocument()
  })

  it('reports an unreachable API instead of failing', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('offline') }))
    renderAt('/materials')
    expect(await screen.findByText('無法連線到伺服器', {}, { timeout: 4000 })).toBeInTheDocument()
  })
})
