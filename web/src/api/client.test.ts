import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mockFetch } from '../test/fetchMock'
import { ApiError, api, ensureSession, resetClientForTests, retryTransientGet, waitForJob } from './client'

describe('api client', () => {
  beforeEach(() => resetClientForTests())
  afterEach(() => vi.unstubAllGlobals())

  it('fetches the session first and sends the CSRF token on POST', async () => {
    const fetch = mockFetch({ '/api/things': () => Response.json({ ok: true }) })
    await api.post('/api/things', { a: 1 })
    expect(fetch.mock.calls[0][0]).toBe('/api/session')
    const init = fetch.mock.calls[1][1] as RequestInit
    expect((init.headers as Record<string, string>)['X-CSRF-Token']).toBe('tok')
    expect(init.credentials).toBe('include')
  })

  it('shares one in-flight session request and bounds retries to transient GET errors', async () => {
    let resolve!: (response: Response) => void
    const pending = new Promise<Response>((done) => { resolve = done })
    const fetch = vi.fn(() => pending)
    vi.stubGlobal('fetch', fetch)
    const first = ensureSession()
    const second = ensureSession()
    expect(fetch).toHaveBeenCalledTimes(1)
    resolve(Response.json({ csrf_token: 'tok', plan_loaded: false }))
    await expect(first).resolves.toMatchObject({ plan_loaded: false })
    await expect(second).resolves.toMatchObject({ plan_loaded: false })
    expect(retryTransientGet(0, new ApiError(503, 'TEMPORARY'))).toBe(true)
    expect(retryTransientGet(2, new ApiError(503, 'TEMPORARY'))).toBe(false)
    expect(retryTransientGet(0, new ApiError(403, 'CSRF_FAILED'))).toBe(false)
    expect(retryTransientGet(0, new ApiError(400, 'BAD_REQUEST'))).toBe(false)
  })

  it('turns error responses into ApiError codes', async () => {
    mockFetch({ '/api/bad': () => Response.json({ detail: 'CSRF_FAILED' }, { status: 403 }) })
    await expect(api.get('/api/bad')).rejects.toMatchObject({ status: 403, code: 'CSRF_FAILED' })
  })

  it('polls a job until it is done or failed', async () => {
    let calls = 0
    mockFetch({
      '/api/jobs/j1': () => Response.json({ id: 'j1', kind: 'k', status: ++calls < 2 ? 'running' : 'done', result: 7 }),
      '/api/jobs/j2': () => Response.json({ id: 'j2', kind: 'k', status: 'failed', error: 'JOB_FAILED' }),
    })
    await expect(waitForJob('j1', { intervalMs: 1 })).resolves.toBe(7)
    await expect(waitForJob('j2', { intervalMs: 1 })).rejects.toBeInstanceOf(ApiError)
  })
})
