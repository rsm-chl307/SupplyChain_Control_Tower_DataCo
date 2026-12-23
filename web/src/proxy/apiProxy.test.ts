import { afterEach, describe, expect, it, vi } from 'vitest'
import { onRequest, upstreamUrl } from './apiProxy'

const API = 'https://control-tower-api-104425004560.asia-east1.run.app'
const SITE = 'https://control-tower.pages.dev'

afterEach(() => vi.unstubAllGlobals())

describe('Pages API proxy', () => {
  it('maps the path and query onto the API origin', () => {
    expect(upstreamUrl(`${SITE}/api/plan/overview?scenario=Baseline`, `${API}/`))
      .toBe(`${API}/api/plan/overview?scenario=Baseline`)
  })

  it('forwards method, cookie, Origin, CSRF token and body, and returns Set-Cookie', async () => {
    const seen: Request[] = []
    vi.stubGlobal('fetch', vi.fn(async (req: Request) => {
      seen.push(req)
      return new Response('{"ok":true}', { status: 200, headers: { 'Set-Cookie': 'ct_session=abc; Path=/; HttpOnly' } })
    }))
    const request = new Request(`${SITE}/api/plan/demo?which=extended`, {
      method: 'POST', body: '{"x":1}',
      headers: { Cookie: 'ct_session=abc', Origin: SITE, 'X-CSRF-Token': 'tok', 'Content-Type': 'application/json' },
    })
    const response = await onRequest({ request, env: { API_ORIGIN: API } })
    expect(response.status).toBe(200)
    expect(response.headers.get('Set-Cookie')).toContain('ct_session=abc')
    const sent = seen[0]
    expect(sent.url).toBe(`${API}/api/plan/demo?which=extended`)
    expect(sent.method).toBe('POST')
    expect(sent.headers.get('Cookie')).toBe('ct_session=abc')
    expect(sent.headers.get('Origin')).toBe(SITE)
    expect(sent.headers.get('X-CSRF-Token')).toBe('tok')
    expect(await sent.text()).toBe('{"x":1}')
  })

  it('refuses to forward when API_ORIGIN is missing or not a bare https origin', async () => {
    const fetchSpy = vi.fn()
    vi.stubGlobal('fetch', fetchSpy)
    for (const bad of [undefined, '', 'http://example.com', `${API}/api`, 'https://evil.example/x?y']) {
      const response = await onRequest({ request: new Request(`${SITE}/api/health`), env: { API_ORIGIN: bad } })
      expect(response.status).toBe(502)
    }
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('only proxies /api paths', async () => {
    const fetchSpy = vi.fn()
    vi.stubGlobal('fetch', fetchSpy)
    const response = await onRequest({ request: new Request(`${SITE}/apix/health`), env: { API_ORIGIN: API } })
    expect(response.status).toBe(404)
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('sends SpecGuard calls to its own service, each with its own cookie only', async () => {
    const seen: Request[] = []
    vi.stubGlobal('fetch', vi.fn(async (req: Request) => { seen.push(req); return new Response('{}') }))
    const env = { API_ORIGIN: API, SPEC_API_ORIGIN: 'https://spec.example' }
    const headers = { Cookie: 'ct_session=abc; spec_session=xyz' }
    await onRequest({ request: new Request(`${SITE}/api/spec/cases?x=1`, { headers }), env })
    await onRequest({ request: new Request(`${SITE}/api/plan`, { headers }), env })
    await onRequest({ request: new Request(`${SITE}/api/specials`, { headers }), env })
    expect(seen.map((r) => r.url)).toEqual(['https://spec.example/api/spec/cases?x=1', `${API}/api/plan`, `${API}/api/specials`])
    expect(seen.map((r) => r.headers.get('Cookie'))).toEqual(['spec_session=xyz', 'ct_session=abc', 'ct_session=abc'])
  })

  it('identifies the site and the visitor to SpecGuard only, never with values from the browser', async () => {
    const seen: Request[] = []
    vi.stubGlobal('fetch', vi.fn(async (req: Request) => { seen.push(req); return new Response('{}') }))
    const env = { API_ORIGIN: API, SPEC_API_ORIGIN: 'https://spec.example', SPEC_PROXY_KEY: 'k'.repeat(40) }
    const headers = { 'CF-Connecting-IP': '203.0.113.7', 'X-Spec-Client': 'forged', 'X-Spec-Proxy-Key': 'forged' }
    await onRequest({ request: new Request(`${SITE}/api/spec/session`, { headers }), env })
    await onRequest({ request: new Request(`${SITE}/api/plan`, { headers }), env })
    await onRequest({ request: new Request(`${SITE}/api/spec/session`, { headers }), env: { ...env, SPEC_PROXY_KEY: undefined } })
    expect(seen.map((r) => r.headers.get('X-Spec-Proxy-Key'))).toEqual(['k'.repeat(40), null, null])
    expect(seen.map((r) => r.headers.get('X-Spec-Client'))).toEqual(['203.0.113.7', null, null])
  })

  it('does not send SpecGuard calls to the planning API while its service is not configured', async () => {
    const fetchSpy = vi.fn()
    vi.stubGlobal('fetch', fetchSpy)
    const response = await onRequest({ request: new Request(`${SITE}/api/spec/session`), env: { API_ORIGIN: API } })
    expect(response.status).toBe(502)
    expect(fetchSpy).not.toHaveBeenCalled()
  })
})
