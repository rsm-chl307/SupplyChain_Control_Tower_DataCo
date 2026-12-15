// Thin API client: cookies for the session, a CSRF header on state-changing calls,
// and polling for background jobs (docs/web_app/SCOPE.md W0).
const BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
let csrfToken: string | null = null

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  constructor(status: number, code: string) {
    super(code)
    this.status = status
    this.code = code
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (method !== 'GET') {
    if (!csrfToken) await ensureSession()
    headers['X-CSRF-Token'] = csrfToken ?? ''
  }
  const response = await fetch(`${BASE}${path}`, {
    method, headers, credentials: 'include',
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    let code = 'HTTP_' + response.status
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') code = data.detail
    } catch { /* body without JSON */ }
    throw new ApiError(response.status, code)
  }
  return (await response.json()) as T
}

export interface SessionInfo { csrf_token: string; plan_loaded: boolean }
export interface VersionInfo { api: string; commit: string; engine_schema: string }
export interface JobState<T = unknown> { id: string; kind: string; status: 'queued' | 'running' | 'done' | 'failed'; result?: T; error?: string }

export async function ensureSession(): Promise<SessionInfo> {
  const info = await request<SessionInfo>('GET', '/api/session')
  csrfToken = info.csrf_token
  return info
}

export const api = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {}),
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

export function resetClientForTests(): void { csrfToken = null }
