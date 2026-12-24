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
export interface Review { action: Action; actor: string; reason: string; value?: string | null; meets?: boolean | null; page?: number | null; cell?: string | null; origin?: { kind: string } | null }
export interface PageImage { src: string; width: number; height: number }
export type Box = [number, number, number, number]
export interface CaseSummary {
  case_id: string; file: string; status: 'WAITING_MATERIAL' | 'IN_REVIEW' | 'SIGNED_OFF' | 'DAMAGED'
  seq?: number; choice?: Choice | null; sign_off?: { actor: string; at: string; outcome: Outcome } | null
}
export interface SpecCase extends CaseSummary {
  seq: number; pages: number; text_layer: boolean; suggested: Choice | null; confirmed_by: string | null
  material_guess: { proposed: string[]; ranked: { family: string; ctqs: string[] }[] }
  reviews: Record<string, Review>; outcome: Outcome | null; findings: Finding[]
  images: Record<string, PageImage>; open_items: string[]
}
export interface Sample extends Choice { id: string; file: string; group: 'basic' | 'standard' }
export interface SpecConfig {
  max_mb: number; max_pages: number; genres: string[]; samples: Sample[]
  families: Record<string, { label: string; label_zh: string; variants: Record<string, string> }>
}
export interface SpecSession { csrf_token: string; new: boolean; idle_hours: number }
export interface AiStatus {
  configured: boolean; mode: 'live' | 'replay' | null; available: boolean; unlocked: boolean; until: number | null; blocked: boolean; model: string
}
export interface AiItem {
  ctq_id: string; result: 'FILLED' | 'WARNED' | 'REJECTED' | 'NOT_STATED' | 'UNCLEAR'; check: string; warnings: { code: string; detail: string }[]
  quote: string | null; value?: string; said?: string | null; page?: number | null; cell?: string | null; box?: Box | null
}
/** stored_because: the model could not answer now, so the reply stored with the sample is shown. */
export interface AiResult { source: string; stored_because?: string | null; model: string; usd: number; items: AiItem[]; images: Record<string, PageImage> }
export interface AiPlan { open_items: number; calls: number; max_usd: number; refused: boolean; not_sent: string | null; result: AiResult | null; consent_required?: boolean; stored_sample?: boolean }
export type ReviewInput = {
  ctq_id: string; action: Action; reason: string; value: string | null; meets: boolean | null
  page: number | null; cell: string | null; implausible_ok: boolean
}

/** Material settings of the administrator (local service only, ADR-046). */
export type Shape = 'MIN' | 'MAX' | 'RANGE' | 'NOMINAL_TOL' | 'CATEGORICAL' | 'ATTESTATION'
export interface AdminStatus { configured: boolean; unlocked: boolean; until: number | null }
export interface SettingVersion { version: number; reason: string; changed_by: string; changed_at: string; restored_from: number | null }
export interface MaterialRow extends SettingVersion { code: string; label: string; label_zh: string; items: number }
export type SettingLimits = Partial<Record<'lower' | 'upper' | 'nominal' | 'tol' | 'text', string>> & { allowed?: string[] }
export interface SettingItem {
  ctq_id: string; name: string; name_zh: string; critical: boolean; shape: Shape; unit: string
  names_en: string[]; names_zh: string[]; limits: Record<string, SettingLimits>
}
export interface MaterialSetting {
  code: string; label: string; label_zh: string; variants: Record<string, string>; version: number
  items: SettingItem[]; versions: SettingVersion[]
}
export interface ItemEdit {
  ctq_id: string; critical: boolean; names_en: string[]; names_zh: string[]; limits: Record<string, SettingLimits>; unusual_ok: boolean
}
export interface SettingCheck {
  changed: string[]; documents: number; blocked: boolean
  effects: { file: string; ctq_id: string; before: Outcome; after: Outcome; edited: boolean }[]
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
  upload: (file: File, actor: string) =>
    call<SpecCase>('POST', `/cases?${new URLSearchParams({ filename: file.name, actor })}`, file),
  material: (c: SpecCase, actor: string, choice: Choice & { product_missing_ok: boolean }) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/material`, { ...command(c, actor), ...choice }),
  review: (c: SpecCase, actor: string, input: ReviewInput) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/reviews`, { ...command(c, actor), ...input }),
  signOff: (c: SpecCase, actor: string) => call<SpecCase>('POST', `/cases/${c.case_id}/sign-off`, command(c, actor)),
  aiStatus: () => call<AiStatus>('GET', '/ai'),
  aiUnlock: (password: string) => call<AiStatus>('POST', '/ai/unlock', { password }),
  aiLock: () => call<AiStatus>('POST', '/ai/lock', {}),
  aiPlan: (id: string) => call<AiPlan>('GET', `/cases/${id}/ai`),
  aiRun: (c: SpecCase, actor: string, consent: boolean) => call<AiResult>('POST', `/cases/${c.case_id}/ai`, { ...command(c, actor), consent }),
  aiAccept: (c: SpecCase, actor: string, ctq_id: string, reason: string, confirmed_warnings: string[]) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/ai/accept`, { ...command(c, actor), ctq_id, reason, confirmed_warnings }),
  admin: () => call<AdminStatus>('GET', '/admin'),
  adminUnlock: (password: string) => call<AdminStatus>('POST', '/admin/unlock', { password }),
  adminLock: () => call<AdminStatus>('POST', '/admin/lock', {}),
  materials: () => call<MaterialRow[]>('GET', '/admin/materials'),
  setting: (code: string) => call<MaterialSetting>('GET', `/admin/materials/${code}`),
  settingCheck: (m: MaterialSetting, items: ItemEdit[]) =>
    call<SettingCheck>('POST', `/admin/materials/${m.code}/check`, { expected_version: m.version, items }),
  settingSave: (m: MaterialSetting, items: ItemEdit[], actor: string, reason: string) =>
    call<MaterialSetting>('POST', `/admin/materials/${m.code}`, { expected_version: m.version, items, actor, reason }),
  settingRestore: (m: MaterialSetting, version: number, actor: string, reason: string) =>
    call<MaterialSetting>('POST', `/admin/materials/${m.code}/restore`, { expected_version: m.version, version, actor, reason }),
  clear: () => call<{ deleted: boolean }>('DELETE', '/session'),
}
