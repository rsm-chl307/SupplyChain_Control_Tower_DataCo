/**
 * Same-origin API proxy for Cloudflare Pages (W4 Phase 2).
 *
 * The browser talks only to the Pages site; this function forwards `/api/*` to the Cloud Run API.
 * The session cookie is therefore first-party, so Safari and private windows keep it. Method,
 * headers (cookie, Origin, CSRF token) and body pass through unchanged; the API still checks the
 * Origin against WEB_ORIGINS and the CSRF token. No business logic lives here.
 */
export interface ProxyEnv {
  /** The Cloud Run service origin, e.g. https://control-tower-api-….run.app (no path). */
  API_ORIGIN?: string
}

const ORIGIN_PATTERN = /^https:\/\/[A-Za-z0-9.-]+$/

export function upstreamUrl(requestUrl: string, apiOrigin: string): string {
  const url = new URL(requestUrl)
  return `${apiOrigin.replace(/\/$/, '')}${url.pathname}${url.search}`
}

export async function onRequest(context: { request: Request; env: ProxyEnv }): Promise<Response> {
  const origin = (context.env.API_ORIGIN ?? '').trim().replace(/\/$/, '')
  if (!ORIGIN_PATTERN.test(origin)) {
    return new Response(JSON.stringify({ detail: 'API_ORIGIN_NOT_CONFIGURED' }), {
      status: 502, headers: { 'Content-Type': 'application/json' },
    })
  }
  const { pathname } = new URL(context.request.url)
  if (pathname !== '/api' && !pathname.startsWith('/api/')) {
    return new Response(JSON.stringify({ detail: 'NOT_FOUND' }), {
      status: 404, headers: { 'Content-Type': 'application/json' },
    })
  }
  const request = context.request
  const init: RequestInit = { method: request.method, headers: request.headers }
  // Buffered body (uploads are at most 10 MB): works the same in Workers and in Node tests.
  if (request.method !== 'GET' && request.method !== 'HEAD') init.body = await request.arrayBuffer()
  return fetch(new Request(upstreamUrl(request.url, origin), init))
}
