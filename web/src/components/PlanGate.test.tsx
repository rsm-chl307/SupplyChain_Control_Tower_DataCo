import { StrictMode } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { resetClientForTests } from '../api/client'
import i18n from '../i18n'
import { mockFetch } from '../test/fetchMock'
import fixture from '../test/fixtures/plan.json'

function renderOverview(strict = false) {
  window.history.pushState({}, '', '/overview')
  return render(strict ? <StrictMode><App /></StrictMode> : <App />)
}

const loadDemo = async () => userEvent.click(await screen.findByRole('button', { name: '載入 Demo' }))

function deferred() {
  let resolve!: () => void
  const promise = new Promise<void>((done) => { resolve = done })
  return { promise, resolve }
}

describe('demo initialization', () => {
  beforeEach(async () => { resetClientForTests(); await i18n.changeLanguage('zh-TW') })
  afterEach(() => vi.unstubAllGlobals())

  it('waits for one session response before any plan read or demo POST, including StrictMode', async () => {
    const base = mockFetch()
    const gate = deferred()
    let sessions = 0
    let plans = 0
    let posts = 0
    let loaded = false
    const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0]
      if (path === '/api/session') {
        sessions += 1
        await gate.promise
        return Response.json({ csrf_token: 'tok', plan_loaded: false })
      }
      if (path === '/api/plan') { plans += 1; return Response.json(loaded ? fixture.plan : { loaded: false }) }
      if (path === '/api/plan/demo') { posts += 1; return Response.json({ id: 'j1', kind: 'plan', status: 'running' }) }
      if (path === '/api/jobs/j1') {
        loaded = true
        return Response.json({ id: 'j1', kind: 'plan', status: 'done', result: { run_id: 'fixture' } })
      }
      return base(input, init)
    })
    vi.stubGlobal('fetch', fetch)
    renderOverview(true)
    await vi.waitFor(() => expect(sessions).toBe(1))
    expect(plans).toBe(0)
    expect(posts).toBe(0)
    gate.resolve()
    await screen.findByRole('button', { name: '載入 Demo' })
    expect(posts).toBe(0) // nothing is loaded unasked
    await loadDemo()
    expect(await screen.findByTestId('summary-risk')).toBeInTheDocument()
    expect(posts).toBe(1)
    expect(plans).toBeGreaterThan(0)
    expect(fetch.mock.calls.findIndex(([url]) => String(url) === '/api/plan'))
      .toBeGreaterThan(fetch.mock.calls.findIndex(([url]) => String(url) === '/api/session'))
  })

  it('leads from "import data" to the upload on the data page, without loading the demo', async () => {
    const fetch = mockFetch({}, { planLoaded: false })
    renderOverview()
    await userEvent.click(await screen.findByRole('link', { name: '匯入資料' }))
    expect(await screen.findByTestId('upload-workflow')).toBeInTheDocument()
    expect(window.location.pathname).toBe('/data')
    expect(fetch.mock.calls.some(([url]) => String(url).endsWith('/api/plan/demo'))).toBe(false)
  })

  it('retries one transient plan GET failure, then starts only one demo job', async () => {
    const base = mockFetch()
    let reads = 0
    let posts = 0
    let loaded = false
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0]
      if (path === '/api/plan') {
        reads += 1
        if (reads === 1) return Response.json({ detail: 'TEMPORARY' }, { status: 503 })
        return Response.json(loaded ? fixture.plan : { loaded: false })
      }
      if (path === '/api/plan/demo') { posts += 1; return Response.json({ id: 'j1', kind: 'plan', status: 'running' }) }
      if (path === '/api/jobs/j1') {
        loaded = true
        return Response.json({ id: 'j1', kind: 'plan', status: 'done', result: { run_id: 'fixture' } })
      }
      return base(input, init)
    }))
    renderOverview()
    await loadDemo()
    expect(await screen.findByTestId('summary-risk')).toBeInTheDocument()
    expect(reads).toBeGreaterThanOrEqual(2)
    expect(posts).toBe(1)
  })

  it('does not retry a 403 POST and recovers only after the user chooses Retry', async () => {
    const base = mockFetch()
    let sessions = 0
    let posts = 0
    let loaded = false
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0]
      if (path === '/api/session') return Response.json({ csrf_token: `tok${++sessions}`, plan_loaded: false })
      if (path === '/api/plan') return Response.json(loaded ? fixture.plan : { loaded: false })
      if (path === '/api/plan/demo') {
        posts += 1
        if (posts === 1) return Response.json({ detail: 'CSRF_FAILED' }, { status: 403 })
        expect((init!.headers as Record<string, string>)['X-CSRF-Token']).toBe('tok2')
        return Response.json({ id: 'j1', kind: 'plan', status: 'running' })
      }
      if (path === '/api/jobs/j1') {
        loaded = true
        return Response.json({ id: 'j1', kind: 'plan', status: 'done', result: { run_id: 'fixture' } })
      }
      return base(input, init)
    }))
    renderOverview()
    await loadDemo()
    expect(await screen.findByText('瀏覽器工作階段已變更，Demo 尚未載入。請按「重試」重新建立連線。')).toBeInTheDocument()
    expect(posts).toBe(1)
    await userEvent.click(screen.getByRole('button', { name: '重試' }))
    expect(await screen.findByTestId('summary-risk')).toBeInTheDocument()
    expect(posts).toBe(2)
    expect(sessions).toBe(2)
  })

  it('does not re-POST while an earlier demo job may still be running after refresh', async () => {
    const base = mockFetch()
    let posts = 0
    let loaded = false
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0]
      if (path === '/api/plan') return Response.json(loaded ? fixture.plan : { loaded: false })
      if (path === '/api/plan/demo') { posts += 1; return Response.json({ id: 'j1', kind: 'plan', status: 'running' }) }
      if (path === '/api/jobs/j1') return Response.json({ id: 'j1', kind: 'plan', status: loaded ? 'done' : 'running',
        ...(loaded ? { result: { run_id: 'fixture' } } : {}) })
      return base(input, init)
    }))
    const first = renderOverview()
    await loadDemo()
    await vi.waitFor(() => expect(posts).toBe(1))
    first.unmount()
    renderOverview()
    expect(await screen.findByText(/正在載入擴充示範計畫/)).toBeInTheDocument()
    expect(posts).toBe(1)
    loaded = true
    expect(await screen.findByTestId('summary-risk', {}, { timeout: 5000 })).toBeInTheDocument()
    expect(posts).toBe(1)
  })

  it('shows an actionable error for a failed demo POST without retrying it', async () => {
    const base = mockFetch()
    let posts = 0
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0]
      if (path === '/api/plan') return Response.json({ loaded: false })
      if (path === '/api/plan/demo') { posts += 1; return Response.json({ detail: 'TEMPORARY' }, { status: 503 }) }
      return base(input, init)
    }))
    renderOverview()
    await loadDemo()
    expect(await screen.findByText('計畫無法執行或載入，請稍後再試。')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '重試' })).toBeEnabled()
    expect(posts).toBe(1)
  })
})
