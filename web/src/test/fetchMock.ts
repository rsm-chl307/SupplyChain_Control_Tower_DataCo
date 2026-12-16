import { vi } from 'vitest'
import pages from './fixtures/pages.json'
import fixture from './fixtures/plan.json'

const GUIDE = {
  locale: 'zh-TW',
  sections: [
    { id: 'system_overview', title: '系統介紹', introduction: '這是**情境規劃**原型。', subsections: [
      { title: '主要功能', markdown: '- **總覽** — 看風險\n- 情境比較\n\n| 欄位 | 說明 |\n|---|---|\n| `Product_ID` | 產品代碼 |' }] },
    { id: 'dashboard', title: '營運總覽', introduction: '總覽頁的說明。', subsections: [{ title: 'KPI', markdown: '1. 需求滿足率\n2. 欠單' }] },
  ],
}

/** Fetch stub with real API responses for the extended demo (fixtures/plan.json, generated from the API). */
export function mockFetch(overrides: Record<string, () => Response> = {}, { planLoaded = true } = {}) {
  const fn = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const path = String(input)
    const bare = path.split('?')[0]
    const method = (_init?.method ?? 'GET').toUpperCase()
    for (const key of [`${method} ${path}`, `${method} ${bare}`, path, bare]) if (overrides[key]) return overrides[key]()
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
      '/api/plan/countermeasures': pages.countermeasures,
      '/api/plan/thisweek/done': { done: true },
      // W3 Data page (fixtures from the real API) and the guide
      '/api/data/schema': pages.data_schema_empty, '/api/data/run': pages.data_run, '/api/guide': GUIDE,
    }
    const key = Object.keys(page).find((k) => bare.endsWith(k))
    if (key) return Response.json(page[key])
    return Response.json({ detail: 'NOT_FOUND' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return fn
}
