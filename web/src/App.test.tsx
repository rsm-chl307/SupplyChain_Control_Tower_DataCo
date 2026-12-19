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

  it('redirects / to the overview and shows six pages in order', async () => {
    renderAt('/')
    expect(await screen.findByRole('heading', { level: 1, name: '計畫總覽' })).toBeInTheDocument()
    const nav = screen.getByRole('tablist', { name: '頁面' })
    expect(within(nav).getAllByRole('tab').map((t) => t.textContent)).toEqual(['總覽', '本週待辦', '情境', '風險', '物料', '資料'])
    expect(window.location.pathname).toBe('/overview')
  })

  it('gives every page its own URL', async () => {
    renderAt('/materials')
    expect(await screen.findByRole('heading', { level: 1, name: '物料' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: '資料' }))
    expect(window.location.pathname).toBe('/data')
    expect(await screen.findByRole('heading', { level: 1, name: '資料' })).toBeInTheDocument()
  })

  it('switches language and remembers it', async () => {
    renderAt('/thisweek')
    await userEvent.click(await screen.findByRole('combobox', { name: '語言' }))
    await userEvent.click(await screen.findByRole('option', { name: 'English' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'This week' })).toBeInTheDocument()
    expect(localStorage.getItem('ct.locale')).toBe('en')
    expect(document.documentElement.lang).toBe('en')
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
