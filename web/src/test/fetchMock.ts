import { vi } from 'vitest'
import pages from './fixtures/pages.json'
import fixture from './fixtures/plan.json'

/** Fetch stub with real API responses for the extended demo (fixtures/plan.json, generated from the API). */
export function mockFetch(overrides: Record<string, () => Response> = {}, { planLoaded = true } = {}) {
  const fn = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const path = String(input)
    const bare = path.split('?')[0]
    if (overrides[path]) return overrides[path]()
    if (overrides[bare]) return overrides[bare]()
    if (bare.endsWith('/api/session')) return Response.json({ csrf_token: 'tok', plan_loaded: planLoaded })
    if (bare.endsWith('/api/version')) return Response.json({ api: '0.1.0', commit: 'abc1234', engine_schema: 'sequential_v1' })
    if (bare.endsWith('/api/plan')) return Response.json(planLoaded ? fixture.plan : { loaded: false })
    if (bare.endsWith('/api/plan/overview')) {
      const scenario = new URLSearchParams(path.split('?')[1]).get('scenario')
      const body = (fixture as Record<string, unknown>)[`overview_${scenario}`]
      return body ? Response.json(body) : Response.json({ detail: 'SCENARIO_UNKNOWN' }, { status: 404 })
    }
    if (bare.endsWith('/api/plan/scenarios')) return Response.json(fixture.scenarios)
    // W2 pages (fixtures/pages.json: Baseline only, from the real API)
    const page: Record<string, unknown> = {
      '/api/plan/thisweek': pages.thisweek, '/api/plan/risks': pages.risks, '/api/plan/risks/product': pages.product,
      '/api/plan/risks/plant': pages.plant, '/api/plan/investigation': pages.investigation, '/api/plan/materials': pages.materials,
      '/api/plan/countermeasures': { base: null, count: 0, levers: {} },
      '/api/plan/thisweek/done': { done: true },
    }
    const key = Object.keys(page).find((k) => bare.endsWith(k))
    if (key) return Response.json(page[key])
    return Response.json({ detail: 'NOT_FOUND' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}
