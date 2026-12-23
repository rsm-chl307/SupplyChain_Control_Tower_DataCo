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
  /** The separate SpecGuard service for `/api/spec/*`, same format. SpecGuard answers 502 while it is not set. */
  SPEC_API_ORIGIN?: string
  /** Secret shared with the SpecGuard service, which refuses callers that do not come through this site. */
  SPEC_PROXY_KEY?: string
}

const ORIGIN_PATTERN = /^https:\/\/[A-Za-z0-9.-]+$/

export function upstreamUrl(requestUrl: string, apiOrigin: string): string {
  const url = new URL(requestUrl)
  return `${apiOrigin.replace(/\/$/, '')}${url.pathname}${url.search}`
}

export async function onRequest(context: { request: Request; env: ProxyEnv }): Promise<Response> {
  const { pathname } = new URL(context.request.url)
  const isSpec = pathname === '/api/spec' || pathname.startsWith('/api/spec/')
  const origin = ((isSpec ? context.env.SPEC_API_ORIGIN : context.env.API_ORIGIN) ?? '').trim().replace(/\/$/, '')
  if (!ORIGIN_PATTERN.test(origin)) {
    return new Response(JSON.stringify({ detail: 'API_ORIGIN_NOT_CONFIGURED' }), {
      status: 502, headers: { 'Content-Type': 'application/json' },
    })
  }
  if (pathname !== '/api' && !pathname.startsWith('/api/')) {
    return new Response(JSON.stringify({ detail: 'NOT_FOUND' }), {
      status: 404, headers: { 'Content-Type': 'application/json' },
    })
  }
  const request = context.request
  const headers = new Headers(request.headers)
  // Each service only receives its own session cookie.
  const cookies = (headers.get('Cookie') ?? '').split(';').map((c) => c.trim())
    .filter((c) => c && c.startsWith('spec_session=') === isSpec)
  if (cookies.length) headers.set('Cookie', cookies.join('; '))
  else headers.delete('Cookie')
  // Only this function may name the visitor and the key; a browser's own values are dropped.
  headers.delete('X-Spec-Proxy-Key')
  headers.delete('X-Spec-Client')
  if (isSpec && context.env.SPEC_PROXY_KEY) {
    headers.set('X-Spec-Proxy-Key', context.env.SPEC_PROXY_KEY.trim())
    headers.set('X-Spec-Client', request.headers.get('CF-Connecting-IP') ?? '')
  }
  const init: RequestInit = { method: request.method, headers }
  // Buffered body (uploads are at most 10 MB): works the same in Workers and in Node tests.
  if (request.method !== 'GET' && request.method !== 'HEAD') init.body = await request.arrayBuffer()
  return fetch(new Request(upstreamUrl(request.url, origin), init))
}
