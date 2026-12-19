import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, retryTransientGet, waitForJob, type JobState } from './client'

export interface LiveSettings { demand_pct: number; capacity_pct: number; lost_pct: number }
export interface PlanSummary {
  loaded: boolean; run_id?: string; data_mode?: string; planning_model?: string
  horizon?: [string, string]; scenarios?: string[]; live?: LiveSettings | null; has_materials?: boolean
}
export interface Tile { metric: string; better: 'higher' | 'lower' | 'neutral'; value: number | null; change: number | null; trend: (number | null)[] }
export interface Alert { level: 'at_risk' | 'watch' | 'healthy'; n: number; units: number | null; watch: number; plant: { plant: string; weeks: number; total: number } | null }
export interface CauseItem { plant: string; item: string; name: string; qty: number }
export interface Causes {
  line_model: boolean; total: number; split: { cause: string; qty: number; share: number }[]
  materials: CauseItem[]; lines: CauseItem[]; plants: CauseItem[]
  lead: { cause: string; share: number; item: string | null } | null
}
export interface HeatCell { Plant_ID: string; Order_Date: string; Capacity_Utilization: number | null; Bottleneck_Plant_Weeks: number | null; Demand_Fulfillment_Rate: number | null; Ending_Backlog: number | null }
export interface StripItem { scenario: string; at_risk: number; rate: number | null; backlog: number | null; bottleneck_weeks: number; rate_change: number | null; backlog_change: number | null }
export interface Overview {
  scenario: string; alert: Alert | null; watch: number; bottleneck_weeks: number; custom_thresholds: boolean
  causes: Causes; tiles: Tile[]; enterprise_kpis: Record<string, number | null> | null
  heatmap: HeatCell[]; plants: { plant: string; utilization: number | null; weeks: number; total: number }[]
  top_risks: { product_id: string; name: string; category: string; rate: number | null; backlog: number | null }[]
  strip: StripItem[]; weekly: Record<string, number | string | null>[]; pools: Record<string, number | string | null>[]
}
export type Row = Record<string, number | string | boolean | null>
export interface ScenariosView {
  scenarios: string[]; comparison_columns: string[]; comparison: Row[]; all_columns: string[]; all: Row[]
  tradeoff_scenarios: string[]; product_ids: string[]
}
export interface Tradeoff {
  reference: string; candidate: string; priorities: number[]
  context: { scope: { product_ids?: string[]; plant_ids?: string[]; start_week?: string; end_week?: string; selected_priorities?: number[] }
    reference_policy: string; candidate_policy: string; policy_comparison: string; input_differences: string[]
    comparability: Record<string, number>; priority_changed: number; comparison_id: string }
  raw_context: Record<string, unknown>
  kpis: { Metric_ID: string; Reference_Value: number | null; Candidate_Value: number | null; Delta: number | null; Unit: string; Delta_Unit: string }[]
  membership: Row[]; membership_changed: Row[]; summary: Row[]; metrics: Row[]; pool_context: Row[]; evidence: Row[]; exports: string[]
}

export const planKeys = {
  summary: ['plan'] as const,
  overview: (s: string) => ['plan', 'overview', s] as const,
  scenarios: ['plan', 'scenarios'] as const,
}

export function usePlanSummary(pollWhilePending = false) {
  return useQuery({ queryKey: planKeys.summary, queryFn: () => api.get<PlanSummary>('/api/plan'),
    retry: retryTransientGet, retryDelay: (attempt) => Math.min(500 * 2 ** attempt, 1500),
    refetchInterval: (query) => pollWhilePending && !query.state.data?.loaded ? 2000 : false })
}

/** Start a plan job (demo load or recalculation), wait for it, then refresh every plan view. */
export function usePlanJob() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (request: { kind: 'demo'; which?: 'extended' | 'small' } | { kind: 'recalculate'; settings: LiveSettings }) => {
      const job = request.kind === 'demo'
        ? await api.post<JobState>(request.which === 'small' ? '/api/plan/demo?which=small' : '/api/plan/demo')
        : await api.post<JobState>('/api/plan/recalculate', request.settings)
      return waitForJob<{ run_id: string }>(job.id, { intervalMs: 400 })
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ['plan'] }),
  })
}

export function useOverview(scenario: string | undefined) {
  return useQuery({
    queryKey: planKeys.overview(scenario ?? ''), enabled: Boolean(scenario),
    queryFn: () => api.get<Overview>(`/api/plan/overview?scenario=${encodeURIComponent(scenario ?? '')}`),
  })
}

export function useScenarios(enabled = true) {
  return useQuery({ queryKey: planKeys.scenarios, enabled, queryFn: () => api.get<ScenariosView>('/api/plan/scenarios') })
}

export function useTradeoff() {
  return useMutation({
    mutationFn: (body: { reference: string; candidate: string; priorities: number[] }) =>
      api.post<Tradeoff>('/api/plan/tradeoff', body),
  })
}

export function tradeoffCsvUrl(name: string, t: { reference: string; candidate: string; priorities: number[] }): string {
  const base = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const query = new URLSearchParams({ reference: t.reference, candidate: t.candidate })
  t.priorities.forEach((p) => query.append('priorities', String(p)))
  return `${base}/api/plan/tradeoff/${encodeURIComponent(name)}.csv?${query}`
}
