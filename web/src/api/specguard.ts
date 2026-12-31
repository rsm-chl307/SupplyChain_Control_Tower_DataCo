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
  ctq_id: string; name: string; name_zh?: string; kind: string; critical: boolean; unit: string; comparator: Comparator
  outcome: Outcome; reason: string; requirement: SpecValue; actions: Action[]
  extraction: { status: string; value: SpecValue | null; conflict_values?: SpecValue[] | null; authority?: string | null; context?: string | null; citation?: Citation | null } | null
}
export interface Review { action: Action; actor: string; reason: string; value?: string | null; meets?: boolean | null; page?: number | null; cell?: string | null; origin?: { kind: string; basis?: AiBasis; shown_value?: string } | null }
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
  families: Record<string, { label: string; label_zh: string; variants: Record<string, string>; trial?: boolean }>
}
export interface SpecSession { csrf_token: string; new: boolean; idle_hours: number }
export interface AiStatus {
  configured: boolean; mode: 'live' | 'replay' | null; available: boolean; unlocked: boolean; until: number | null; blocked: boolean; model: string
  design?: 'text' | 'fields' // fields: the AI reads every item and is compared with the rules (ADR-058)
}
/** What a person says a value is worth when the document does not (BASIS_OPEN) or calls it a reference (REFERENCE). */
export type AiBasis = 'SUPPLIER_SPEC' | 'REFERENCE'
/** What the person decides about a value that is read right but only partly meets the requirement. */
export type AiDecision = 'MET' | 'NOT_MET' | 'ASK_SUPPLIER'
/** What the rules would decide if a person took the value over; worked out by the service, nothing is stored. */
export interface Preview { outcome: Outcome; reason: string }
/** AS_WRITTEN: the text is in the document, but the program cannot make a value of it; a person types it. */
export interface AiItem {
  ctq_id: string; result: 'FILLED' | 'WARNED' | 'CHECKED' | 'AGREED' | 'TWO_VALUES' | 'BASIS_OPEN' | 'REFERENCE' | 'AS_WRITTEN' | 'REJECTED' | 'NOT_STATED' | 'UNCLEAR'; check: string; warnings: { code: string; detail: string }[]
  quote: string | null; value?: string; said?: string | null; may_be_spec?: boolean; page?: number | null; cell?: string | null; box?: Box | null
  by?: ReadBy // RULES: read by the rules, and the AI did not confirm it
  name?: string | null; limit?: string | null; worth?: string | null; condition?: string | null // words of the document
  preview?: Preview
  readings?: AiReading[] // the rules and the AI read different values; a person chooses
}
export type ReadBy = 'RULES' | 'AI'
export type AiReading = Pick<AiItem, 'result' | 'warnings' | 'quote' | 'value' | 'may_be_spec' | 'page' | 'cell' | 'box' | 'preview'> & { by: ReadBy }
/** stored_because: the model could not answer now, so the reply stored with the sample is shown. */
export interface AiResult { source: string; stored_because?: string | null; model: string; usd: number; design?: 'text' | 'fields'; seq?: number; runs?: number; again?: { max_usd: number; consent_required: boolean } | null; items: AiItem[]; images: Record<string, PageImage> }
export interface AiPlan { open_items: number; calls: number; max_usd: number; refused: boolean; not_sent: string | null; result: AiResult | null; consent_required?: boolean; stored_sample?: boolean }
/** supplier: asked only for a material in trial mode. */
export type MaterialInput = Choice & { product_missing_ok: boolean; supplier: string | null }
export type ReviewInput = {
  ctq_id: string; action: Action; reason: string; value: string | null; meets: boolean | null
  page: number | null; cell: string | null; implausible_ok: boolean
}

/** Material settings of the administrator (local service only, ADR-046). */
export type Shape = 'MIN' | 'MAX' | 'RANGE' | 'NOMINAL_TOL' | 'CATEGORICAL' | 'ATTESTATION'
/** Sign in with Google (stage M4). email: null for a visitor. */
export interface Account { client_id: string; nonce: string; email: string | null }
export interface AdminStatus { configured: boolean; unlocked: boolean; until: number | null }
export interface SettingVersion { version: number; reason: string; changed_by: string; changed_at: string; restored_from: number | null }
export interface MaterialRow extends SettingVersion { code: string; label: string; label_zh: string; items: number }
export type SettingLimits = Partial<Record<'lower' | 'upper' | 'nominal' | 'tol' | 'tol_plus' | 'tol_minus' | 'text', string>> & { allowed?: string[] }
export interface SettingItem {
  ctq_id: string; name: string; name_zh: string; critical: boolean; shape: Shape; unit: string
  names_en: string[]; names_zh: string[]; limits: Record<string, SettingLimits>
}
export interface MaterialSetting {
  code: string; label: string; label_zh: string; variants: Record<string, string>; version: number
  items: SettingItem[]; versions: SettingVersion[]; trial?: TrialProgress | null
}
type TrialCount = Record<'documents' | 'suppliers' | 'readings' | 'critical', number>
export interface TrialProgress extends TrialCount { wrong: number; needed: TrialCount; can_finish: boolean }
export interface ItemEdit {
  ctq_id: string; critical: boolean; names_en: string[]; names_zh: string[]; limits: Record<string, SettingLimits>; unusual_ok: boolean
}
export interface SettingCheck {
  changed: string[]; documents: number; blocked: boolean
  effects: { file: string; ctq_id: string; before: Outcome; after: Outcome; edited: boolean }[]
}

/** A new material is prepared as a draft; nothing is used before a person starts the trial (M2). */
export type FileKind = 'COMPANY_SPEC' | 'SUPPLIER_DATASHEET' | 'COA_OR_CERT'
export interface Source { file: string; page?: number | null; cell?: string | null; quote: string }
export interface NameDraft { text: string; source: Source | null; typed?: boolean; answer: 'YES' | 'NO' | 'LATER' | null }
export interface ItemDraft {
  name_en: string; name_zh: string; shape: Shape; unit: string; other_unit: string; critical: boolean; names: NameDraft[]
  limits: SettingLimits | null; limit_source: Source | null; limit_confirmed: boolean; unusual_ok: boolean
}
export interface SetupSummary { id: string; name: string; created_at: string }
export interface Setup extends SetupSummary {
  name_en: string; name_zh: string; files: { name: string; kind: FileKind; stored: string; readable: boolean }[]
  items: ItemDraft[]; dropped: { item: string; why: string }[]; ai: { model: string; usd: number; documents: number } | null
}
export interface ItemName { ctq_id: string; name: string; name_zh: string }
export interface SetupCheck {
  code: string; items: number; blocked: boolean; read: number
  documents: { file: string; read: number; unclear: ItemName[]; missing: ItemName[] }[]
  readings: { file: string; ctq_id: string; name: string; name_zh: string; unit: string; value: SpecValue; page: number | null; quote: string }[]
}
export interface SetupOptions { units: string[]; ai: boolean; ai_after_sign_in?: boolean }
export interface NameQuestion { id: string; material: string; label: string; label_zh: string; item: string; item_zh: string; name: string; file: string; quote: string }

export class SpecError extends Error {
  readonly code: string
  readonly item: string | null
  constructor(code: string, item: string | null = null) { super(code); this.code = code; this.item = item }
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
  if (!response.ok) throw new SpecError(data?.error?.code ?? (response.status >= 500 ? 'network' : 'else'), data?.error?.details?.[0]?.item ?? null)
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
  material: (c: SpecCase, actor: string, choice: MaterialInput) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/material`, { ...command(c, actor), ...choice }),
  review: (c: SpecCase, actor: string, input: ReviewInput) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/reviews`, { ...command(c, actor), ...input }),
  signOff: (c: SpecCase, actor: string) => call<SpecCase>('POST', `/cases/${c.case_id}/sign-off`, command(c, actor)),
  aiStatus: () => call<AiStatus>('GET', '/ai'),
  aiUnlock: (password: string) => call<AiStatus>('POST', '/ai/unlock', { password }),
  aiLock: () => call<AiStatus>('POST', '/ai/lock', {}),
  aiPlan: (id: string) => call<AiPlan>('GET', `/cases/${id}/ai`),
  aiRun: (c: SpecCase, actor: string, consent: boolean, again = false) => call<AiResult>('POST', `/cases/${c.case_id}/ai`, { ...command(c, actor), consent, ...(again && { again }) }),
  aiAccept: (c: SpecCase, actor: string, ctq_id: string, reason: string, confirmed_warnings: string[], basis: AiBasis | null = null, reading: ReadBy | null = null, decision: AiDecision | null = null) =>
    call<SpecCase>('POST', `/cases/${c.case_id}/ai/accept`, { ...command(c, actor), ctq_id, reason, confirmed_warnings, basis, ...(reading && { reading }), ...(decision && { decision }) }),
  account: () => call<Account>('GET', '/account'),
  signIn: (credential: string) => call<Account>('POST', '/account/sign-in', { credential }),
  signOut: () => call<Account>('POST', '/account/sign-out', {}),
  examples: () => call<MaterialRow[]>('POST', '/admin/examples', {}),
  settingsExport: () => call<object>('GET', '/admin/export'),
  settingsClear: () => call<MaterialRow[]>('DELETE', '/admin/materials'),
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
  finishTrial: (m: MaterialSetting, actor: string, reason: string) =>
    call<MaterialSetting>('POST', `/admin/materials/${m.code}/finish-trial`, { expected_version: m.version, actor, reason }),
  setupOptions: () => call<SetupOptions>('GET', '/admin/setup-options'),
  setups: () => call<SetupSummary[]>('GET', '/admin/setups'),
  setupBegin: (name: string) => call<Setup>('POST', '/admin/setups', { name }),
  setup: (id: string) => call<Setup>('GET', `/admin/setups/${id}`),
  setupDiscard: (id: string) => call<{ deleted: boolean }>('DELETE', `/admin/setups/${id}`),
  setupFile: (id: string, file: File, kind: FileKind) =>
    call<Setup>('POST', `/admin/setups/${id}/files?${new URLSearchParams({ filename: file.name, kind })}`, file),
  setupFileRemove: (id: string, stored: string) => call<Setup>('DELETE', `/admin/setups/${id}/files/${stored}`),
  setupPropose: (id: string, consent: boolean) => call<Setup>('POST', `/admin/setups/${id}/propose`, { consent }),
  setupSave: (s: Setup) => call<Setup>('PUT', `/admin/setups/${s.id}`, { name_en: s.name_en, name_zh: s.name_zh, items: s.items }),
  setupCheck: (id: string, products: Record<string, string>) => call<SetupCheck>('POST', `/admin/setups/${id}/check`, { products }),
  setupStart: (id: string, actor: string, reason: string) => call<MaterialSetting>('POST', `/admin/setups/${id}/start`, { actor, reason }),
  questions: () => call<NameQuestion[]>('GET', '/admin/questions'),
  answer: (id: string, yes: boolean, actor: string) => call<NameQuestion[]>('POST', `/admin/questions/${id}`, { yes, actor }),
  clear: () => call<{ deleted: boolean }>('DELETE', '/session'),
}
