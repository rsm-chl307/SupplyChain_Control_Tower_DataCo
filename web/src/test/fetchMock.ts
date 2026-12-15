import { vi } from 'vitest'

/** Minimal fetch stub for the W0 endpoints; records calls for assertions. */
export function mockFetch(overrides: Record<string, () => Response> = {}) {
  const fn = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const path = String(input)
    if (overrides[path]) return overrides[path]()
    if (path.endsWith('/api/session')) return Response.json({ csrf_token: 'tok', plan_loaded: false })
    if (path.endsWith('/api/version')) return Response.json({ api: '0.1.0', commit: 'abc1234', engine_schema: 'sequential_v1' })
    return Response.json({ detail: 'NOT_FOUND' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}
