import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, waitForJob, type JobState } from './client'
import type { Row } from './plan'

const q = (params: Record<string, string | number | boolean | null | undefined>) => {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) if (value !== null && value !== undefined && value !== '') search.set(key, String(value))
  return search.toString()
}

// ---------------------------------------------------------------- This week
export interface Cause { cause: string; detail: string }
export interface ActionRow { Item_ID: string; Done: boolean; Cause?: Cause; [column: string]: string | number | boolean | null | Cause | undefined }
export interface ActionGroup { group: 'release' | 'expedite' | 'short' | 'bottleneck'; rows: ActionRow[]; count: number; open: number }
export interface ThisWeek { scenario: string; first_week: string; window: number; windows: number[]; line_model: boolean; groups: ActionGroup[] }

export function useThisWeek(scenario: string, window: number) {
  return useQuery({
    queryKey: ['plan', 'thisweek', scenario, window], enabled: Boolean(scenario), placeholderData: keepPreviousData,
    queryFn: () => api.get<ThisWeek>(`/api/plan/thisweek?${q({ scenario, window })}`),
  })
}

export function useMarkDone(scenario: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { group: string; item: string; done: boolean }) => api.post('/api/plan/thisweek/done', { scenario, ...body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['plan', 'thisweek', scenario] }),
  })
}

// ---------------------------------------------------------------- Risks
export interface Thresholds { values: Record<string, number>; kinds: Record<string, 'rate' | 'qty'>; is_default: boolean }
export interface PlantCard { plant: string; utilization: number | null; short: number; weeks: number; unmet: number | null; unit: string }
export interface RisksView {
  scenario: string; available: boolean; thresholds: Thresholds; products: Row[]; product_compact: string[]
  plants: PlantCard[]; plant_table: Row[]; allocation_columns: string[]
  scenario_risk: { comparison: Row[]; product_changes?: Row[]; plant_changes?: Row[] }
}
export interface ProductCard { metric: string; better: 'higher' | 'lower'; value: number | null; change: number | null }
export interface ProductView {
  product_id: string; name: string; category: string; cards: ProductCard[]; reason: string
  series: Row[]; weekly_table: Row[]; problem: { n: number; total: number; first: string; short: number } | null
  scenarios?: Row[]; first_problem_week: string | null
}
export interface PlantView {
  plant: string; weekly: Row[]; short: { n: number; weeks: number; first: string | null }
  lines: { summary: Row[]; weekly: Row[] } | null; products: Row[]; first_problem_weeks: Record<string, string | null>; contributors: Row[]
}
export interface VerdictMessage { key: string; severity: 'error' | 'warning' | 'info' | 'success'; reason?: Cause; before?: number; workload?: number; remaining?: number | null; backlog?: number | null }
export interface Investigation {
  scenario: string
  options: { plants: string[]; products: { id: string; name: string }[]; weeks: { week: string; problem: boolean }[] }
  selection: { plant: string; product: string; week: string; product_name: string }
  verdict: { values: { qty: number; plant: string; util: number | null; k: number; n: number; unit: string }; messages: VerdictMessage[]; priority: number | null }
  signals: string[]; peers: Row[]; adjacent: Row[]
  evidence?: { name: string; artifact: string; rows: Row[] }[]
}
export interface InvestigationEntry { plant?: string | null; product?: string | null; week?: string | null }

export function useRisks(scenario: string) {
  return useQuery({ queryKey: ['plan', 'risks', scenario], enabled: Boolean(scenario),
    queryFn: () => api.get<RisksView>(`/api/plan/risks?${q({ scenario })}`) })
}

export function useThresholds() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { reset: true } | { values: Record<string, number> }) => api.post<Thresholds>('/api/plan/risk-thresholds', body),
    onSuccess: () => client.invalidateQueries({ queryKey: ['plan'] }),
  })
}

export function useProduct(scenario: string, product: string | null) {
  return useQuery({ queryKey: ['plan', 'risks', scenario, 'product', product], enabled: Boolean(scenario && product),
    queryFn: () => api.get<ProductView>(`/api/plan/risks/product?${q({ scenario, product })}`) })
}

export function usePlant(scenario: string, plant: string | null) {
  return useQuery({ queryKey: ['plan', 'risks', scenario, 'plant', plant], enabled: Boolean(scenario && plant),
    queryFn: () => api.get<PlantView>(`/api/plan/risks/plant?${q({ scenario, plant })}`) })
}

export function useAllocationDetail(scenario: string, enabled: boolean) {
  return useQuery({ queryKey: ['plan', 'risks', scenario, 'allocation'], enabled: Boolean(scenario) && enabled,
    queryFn: () => api.get<Row[]>(`/api/plan/risks/allocation?${q({ scenario })}`) })
}

export function useInvestigation(scenario: string, entry: InvestigationEntry, evidence: boolean) {
  return useQuery({
    queryKey: ['plan', 'investigation', scenario, entry.plant ?? null, entry.product ?? null, entry.week ?? null, evidence],
    enabled: Boolean(scenario), placeholderData: keepPreviousData,
    queryFn: () => api.get<Investigation>(`/api/plan/investigation?${q({ scenario, ...entry, evidence: evidence || null })}`),
  })
}

export const evidenceUrl = (name: string, scenario: string, selection: InvestigationEntry) =>
  `${(import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')}/api/plan/investigation/${name}.csv?${q({ scenario, ...selection })}`

// ---------------------------------------------------------------- Materials
export interface ExpediteRow {
  Plant_ID: string; Material_ID: string; Material: string; Supplier: string; Shortage_Week: string; Shortfall_Qty: number
  Action: 'PULL_IN' | 'EMERGENCY'; PO_ID: string; PO_Qty: number | null; PO_Arrival_Week: string | null
  Weeks_Earlier: number | null; Suggested_Qty: number
}
export type SupplierStatus = 'URGENT' | 'EXPEDITE' | 'ORDER' | 'NONE'
/** One supplier over the chosen time range (web SCOPE W3-0; quantities are per material unit). */
export interface SupplierRow {
  Supplier: string; Materials: string[]; Lead_Time_Weeks: string; Shortage_By_Plant: Record<string, number>
  First_Shortage_Week: string | null; PO_Count: number; PO_Qty: Record<string, number>; Next_Release_Week: string | null
  Pull_In_Count: number; Emergency_Count: number; Expedite_Qty: Record<string, number>; Past_Due_Count: number
  Status: SupplierStatus
}
export interface ScheduleRow { Supplier: string; Material_ID: string; Material_Name: string; Unit: string; Release_Week: string; PO_Count: number; Qty: number }
export interface MaterialsRange { span: number; spans: number[]; start: string; end: string; weeks: string[] }
export interface CoverageRow {
  Plant_ID: string; Material_ID: string; Material: string; Supplier: string; On_Hand: number; Open_PO_Qty: number
  Coverage_Weeks: number; Horizon_Weeks: number; First_Uncovered_Week: string | null
}
export interface MaterialsView {
  scenario: string; available: boolean; supplier?: string | null; suppliers?: string[]
  kpis?: Record<string, number | null> | null; shortages?: Row[]
  range?: MaterialsRange; supplier_overview?: SupplierRow[]; order_schedule?: ScheduleRow[]
  expedite?: ExpediteRow[]; coverage?: CoverageRow[]
  keys?: { plant: string; material: string; name: string; short: boolean }[]
  timeline?: { plant: string; material: string; name: string; unit: string; rows: Row[] } | null
  planned?: Row[]; past_due?: Row[]
}

export function useMaterials(scenario: string, supplier: string | null, key: { plant: string; material: string } | null, span: number) {
  return useQuery({
    queryKey: ['plan', 'materials', scenario, supplier, key?.plant ?? null, key?.material ?? null, span],
    enabled: Boolean(scenario), placeholderData: keepPreviousData,
    queryFn: () => api.get<MaterialsView>(`/api/plan/materials?${q({ scenario, supplier, plant: key?.plant, material: key?.material, span: String(span) })}`),
  })
}


export function useAddPullIn(scenario: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { po_id: string; week: string }) => api.post<LeverSet>('/api/plan/countermeasures/pull-in', { scenario, ...body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['plan', 'countermeasures'] }),
  })
}

// ---------------------------------------------------------------- countermeasure simulation (W3, WP-2)
export type LeverKind = 'Extra_Line_Hours' | 'Extra_Plant_Capacity' | 'PO_Arrival_Changes' | 'Priority_Changes'
export interface LeverSet { base: string | null; count: number; levers: Record<LeverKind, Record<string, string | number>[]> }
export interface CmComparisonRow { Metric: string; Without: number; With: number; Change: number; Kind: 'rate' | 'qty' }
export interface CmPanel {
  available: boolean; base: string; bases: string[]; locked: boolean; line_model: boolean; weeks: string[]; max_week_hours: number
  lines: { id: string; name: string }[]; plants: string[]
  pos: { po: string; material: string; plant: string; week: string; qty: number; earlier: string[] }[]
  products: { id: string; name: string; priority: number }[]
  set: LeverSet; target: string; comparison: CmComparisonRow[] | null
}
export interface LeverRequest {
  base: string; kind: LeverKind; line?: string; plant?: string; weeks?: string[]; hours?: number; capacity?: number
  po?: string; week?: string; product?: string; priority?: number
}

export function useCountermeasurePanel(base: string | null) {
  return useQuery({
    queryKey: ['plan', 'countermeasures', base], placeholderData: keepPreviousData,
    queryFn: () => api.get<CmPanel>(`/api/plan/countermeasures?${q({ base })}`),
  })
}

/** Add, remove, run or reset; a run or reset republishes the plan (a job), then every plan view refreshes. */
export function useCountermeasureAction() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (action: { kind: 'add'; lever: LeverRequest } | { kind: 'remove'; lever: LeverKind; index: number }
      | { kind: 'run' } | { kind: 'reset' }) => {
      if (action.kind === 'add') return api.post<LeverSet>('/api/plan/countermeasures/levers', action.lever)
      if (action.kind === 'remove') return api.post<LeverSet>('/api/plan/countermeasures/remove', { kind: action.lever, index: action.index })
      if (action.kind === 'run') {
        const job = await api.post<JobState>('/api/plan/countermeasures/run')
        return waitForJob(job.id, { intervalMs: 400 })
      }
      const reset = await api.post<{ job: JobState | null }>('/api/plan/countermeasures/reset')
      return reset.job ? waitForJob(reset.job.id, { intervalMs: 400 }) : null
    },
    onSuccess: (_r, action) => client.invalidateQueries({ queryKey: action.kind === 'run' || action.kind === 'reset' ? ['plan'] : ['plan', 'countermeasures'] }),
  })
}
