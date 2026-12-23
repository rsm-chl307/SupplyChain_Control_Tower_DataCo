// SpecGuard client. A separate service answers /api/spec: own session cookie, own CSRF token, own error shape.
const BASE = '/api/spec'

export type Outcome = 'PASS' | 'FAIL' | 'NEEDS_REVIEW' | 'UNKNOWN'
export type Action = 'CONFIRM' | 'CORRECT' | 'JUDGE' | 'ASK_SUPPLIER'
export type Comparator = 'MIN' | 'MAX' | 'RANGE' | 'NOMINAL_TOL' | 'POINT' | string
export interface Choice { family: string; variant: string; genre: string; product: string; lot: string | null }
export interface SpecValue {
  comparator?: Comparator; lower?: string | null; upper?: string | null; lower_inclusive?: boolean; upper_inclusive?: boolean
  nominal?: string | null; tol?: string | null; tol_plus?: string | null; tol_minus?: string | null; value?: string | null
  allowed?: string[]; text?: string | null
}
export interface Citation { quote: string; section: string[]; pages?: number[]; cells?: string[]; box?: [number, number, number, number] | null }
export interface Finding {
  ctq_id: string; name: string; kind: string; critical: boolean; unit: string; comparator: Comparator
  outcome: Outcome; reason: string; requirement: SpecValue; actions: Action[]
  extraction: { status: string; value: SpecValue | null; conflict_values?: SpecValue[] | null; authority?: string | null; context?: string | null; citation?: Citation | null } | null
}
export interface Review { action: Action; actor: string; reason: string; value?: string | null; meets?: boolean | null; page?: number | null; cell?: string | null }
export interface CaseSummary {
  case_id: string; file: string; status: 'WAITING_MATERIAL' | 'IN_REVIEW' | 'SIGNED_OFF' | 'DAMAGED'
  seq?: number; choice?: Choice | null; sign_off?: { actor: string; at: string; outcome: Outcome } | null
}
export interface SpecCase extends CaseSummary {
  seq: number; pages: number; text_layer: boolean; suggested: Choice | null; confirmed_by: string | null
  material_guess: { proposed: string[]; ranked: { family: string; ctqs: string[] }[] }
  reviews: Record<string, Review>; outcome: Outcome | null; findings: Finding[]
  images: Record<string, { src: string; width: number; height: number }>; open_items: string[]
}
export interface SpecConfig {
  max_mb: number; max_pages: number; genres: string[]; samples: (Choice & { id: string; file: string })[]
  families: Record<string, { label: string; label_zh: string; variants: Record<string, string> }>
}
export interface SpecSession { csrf_token: string; new: boolean; idle_hours: number }
export type ReviewInput = {
  ctq_id: string; action: Action; reason: string; value: string | null; meets: boolean | null
  page: number | null; cell: string | null; implausible_ok: boolean
}

export class SpecError extends Error {
  readonly code: string
  constructor(code: string) { super(code); this.code = code }
}

let csrf: string | null = null
let opening: Promise<SpecSession> | null = null

async function call<T>(method: string, path: string, body?: Blob | object): Promise<T> {
  const headers: Record<string, string> = {}
  if (method !== 'GET') headers['X-CSRF-Token'] = csrf ?? ''
  if (body !== undefined) headers['Content-Type'] = body instanceof Blob ? 'application/octet-stream' : 'application/json'
  let response: Response
  try {
    response = await fetch(BASE + path, { method, headers, credentials: 'same-origin',
      body: body === undefined || body instanceof Blob ? body : JSON.stringify(body) })
  } catch { throw new SpecError('network') }
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new SpecError(data?.error?.code ?? (response.status >= 500 ? 'network' : 'else'))
  if (data === null) throw new SpecError('network') // e.g. an HTML page instead of the service
  return data as T
}

/** Open the visitor's workspace once, also when several components ask at the same time. */
export function openSession(): Promise<SpecSession> {
  opening ??= call<SpecSession>('GET', '/session').then((s) => { csrf = s.csrf_token; return s }).finally(() => { opening = null })
  return opening
}

const command = (c: SpecCase, actor: string) => ({ actor, expected_seq: c.seq })
export const spec = {
  config: () => call<SpecConfig>('GET', '/config'),
  list: () => call<CaseSummary[]>('GET', '/cases'),
  get: (id: string) => call<SpecCase>('GET', `/cases/${id}`),
  sample: (id: string, actor: string) => call<SpecCase>('POST', `/samples/${id}?${new URLSearchParams({ actor })}`),
  upload: (file: File, actor: string, origin: string) =>
    call<SpecCase>('POST', `/cases?${new URLSearchParams({ filename: file.name, actor, data_origin: origin })}`, file),
  material: (c: SpecCase, actor: string, choice: Choice & { product_missing_ok: boolean }) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/material`, { ...command(c, actor), ...choice }),
  review: (c: SpecCase, actor: string, input: ReviewInput) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/reviews`, { ...command(c, actor), ...input }),
  signOff: (c: SpecCase, actor: string) => call<SpecCase>('POST', `/cases/${c.case_id}/sign-off`, command(c, actor)),
  clear: () => call<{ deleted: boolean }>('DELETE', '/session'),
}
