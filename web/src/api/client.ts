// Thin API client: cookies for the session, a CSRF header on state-changing calls,
// and polling for background jobs (docs/web_app/SCOPE.md W0).
const BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
let csrfToken: string | null = null
let sessionRequest: Promise<SessionInfo> | null = null

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  /** Values for the message of a refused request (e.g. a countermeasure limit). */
  readonly params: Record<string, string | number>
  constructor(status: number, code: string, params: Record<string, string | number> = {}) {
    super(code)
    this.status = status
    this.code = code
    this.params = params
  }
}

/** Full URL of an API path (downloads open it directly; the session cookie goes with it). */
export const apiUrl = (path: string) => `${BASE}${path}`

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  const raw = body instanceof Blob
  if (body !== undefined) headers['Content-Type'] = raw ? 'text/csv' : 'application/json'
  if (method !== 'GET') {
    if (!csrfToken) await ensureSession()
    headers['X-CSRF-Token'] = csrfToken ?? ''
  }
  const response = await fetch(`${BASE}${path}`, {
    method, headers, credentials: 'include',
    body: body === undefined ? undefined : raw ? body : JSON.stringify(body),
  })
  if (!response.ok) {
    let code = 'HTTP_' + response.status
    let params: Record<string, string | number> = {}
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') code = data.detail
      else if (typeof data?.detail?.code === 'string') { code = data.detail.code; params = data.detail.params ?? {} }
    } catch { /* body without JSON */ }
    // A later explicit retry must obtain the token belonging to the current cookie.
    if (response.status === 401 || code === 'CSRF_FAILED') csrfToken = null
    throw new ApiError(response.status, code, params)
  }
  return (await response.json()) as T
}

export interface SessionInfo { csrf_token: string; plan_loaded: boolean }
export interface VersionInfo { api: string; commit: string; engine_schema: string }
export interface JobState<T = unknown> { id: string; kind: string; status: 'queued' | 'running' | 'done' | 'failed'; result?: T; error?: string }

export async function ensureSession(): Promise<SessionInfo> {
  if (!sessionRequest) {
    sessionRequest = request<SessionInfo>('GET', '/api/session')
      .then((info) => { csrfToken = info.csrf_token; return info })
      .finally(() => { sessionRequest = null })
  }
  return sessionRequest
}

/** Safe, bounded retries for session and plan reads only. Never use for a POST. */
export const retryTransientGet = (failures: number, error: Error) => failures < 2 && (
  error instanceof TypeError || (error instanceof ApiError && [408, 429, 500, 502, 503, 504].includes(error.status)))

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
  /** Raw CSV upload (the request body is the file; no multipart). */
  putFile: <T>(path: string, file: Blob) => request<T>('PUT', path, file),
  del: <T>(path: string) => request<T>('DELETE', path),
  version: () => request<VersionInfo>('GET', '/api/version'),
}

/** Poll a background job until it finishes; rejects with ApiError on failure. */
export async function waitForJob<T>(jobId: string, { intervalMs = 500, timeoutMs = 120_000 } = {}): Promise<T> {
  const end = Date.now() + timeoutMs
  while (Date.now() < end) {
    const job = await api.get<JobState<T>>(`/api/jobs/${encodeURIComponent(jobId)}`)
    if (job.status === 'done') return job.result as T
    if (job.status === 'failed') throw new ApiError(500, job.error ?? 'JOB_FAILED')
    await new Promise((r) => setTimeout(r, intervalMs))
  }
  throw new ApiError(504, 'JOB_TIMEOUT')
}

export function resetClientForTests(): void { csrfToken = null; sessionRequest = null }
