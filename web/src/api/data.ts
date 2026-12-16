import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, waitForJob, type JobState } from './client'

// Data page (web SCOPE W3): mirrors api/routers/data.py.
export type DemandFormat = 'WEEKLY' | 'ORDER_LINES'
export interface DatasetDef {
  id: string; label: string; group: 'required' | 'optional' | 'enterprise'
  required: string[]; optional: string[]; columns: string[]; template: boolean; replaced_by_lines: boolean
}
export interface UploadInfo { dataset: string; name: string; rows: number; columns: string[]; suggested: Record<string, string> }
export interface DataSchema { datasets: DatasetDef[]; uploads: UploadInfo[]; max_file_mb: number; max_session_mb: number }
export interface Inspection { status_values: string[]; plants: string[]; horizon: [string, string] }
export interface ReadinessReport {
  Status: 'READY' | 'BLOCKED'; Errors?: string[]; Warnings?: string[]
  Sources?: Record<string, unknown>[]; Assumptions?: Record<string, unknown>[]
  Derived_Values?: unknown[]; Explicit_Configuration?: Record<string, unknown>; Unavailable_Capabilities?: string[]
  Capabilities?: Record<string, unknown>
}
export interface DataForm {
  demand_format: DemandFormat; mappings: Record<string, Record<string, string>>; provenance: Record<string, string>
  status_eligibility: Record<string, boolean>; already_qualified: boolean; source_is_complete: boolean
  start_week: string; end_week: string; interpretation: 'USER_PROVIDED_PLAN' | 'RETROSPECTIVE'
  assumption_version: string; quantity_step: number; surge_pct: number; disruption_pct: number
  disrupted_plants: string[]; lost_sales_pct: number; assumptions: Record<string, unknown>
}
export interface PublishedRun {
  loaded: boolean; run_id?: string; data_mode?: string; assumption_version?: string; interpretation?: string
  downloads?: string[]; details?: Record<string, unknown>
}

export const dataKeys = { schema: (format: DemandFormat) => ['data', 'schema', format] as const }

export function useDataSchema(format: DemandFormat) {
  return useQuery({ queryKey: dataKeys.schema(format), queryFn: () => api.get<DataSchema>(`/api/data/schema?demand_format=${format}`) })
}

export function useInspection(format: DemandFormat, mappings: Record<string, Record<string, string>>, uploads: string) {
  return useQuery({
    queryKey: ['data', 'inspect', format, mappings, uploads],
    queryFn: () => api.post<Inspection>('/api/data/inspect', { demand_format: format, mappings }),
  })
}

export function usePublishedRun() {
  return useQuery({ queryKey: ['plan', 'data-run'], queryFn: () => api.get<PublishedRun>('/api/data/run') })
}

/** Upload or remove one CSV; refreshes the schema (which lists the session's uploads). */
export function useUploadAction() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (request: { kind: 'put'; dataset: string; file: File } | { kind: 'remove'; dataset: string }) =>
      request.kind === 'put'
        ? api.putFile<UploadInfo>(`/api/data/uploads/${request.dataset}?name=${encodeURIComponent(request.file.name)}`, request.file)
        : api.del<unknown>(`/api/data/uploads/${request.dataset}`),
    onSettled: () => client.invalidateQueries({ queryKey: ['data'] }),
  })
}

/** Readiness check; with ``run`` and a READY report, run the plan and refresh every plan view. */
export function useCheckAndRun() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async ({ form, run }: { form: DataForm; run: boolean }) => {
      const { report } = await api.post<{ report: ReadinessReport }>('/api/data/check', form)
      if (!run || report.Status !== 'READY') return { report, ran: false }
      const started = await api.post<{ job: JobState; report: ReadinessReport }>('/api/data/run', form)
      await waitForJob<{ run_id: string }>(started.job.id, { intervalMs: 500, timeoutMs: 600_000 })
      await client.invalidateQueries({ queryKey: ['plan'] })
      return { report: started.report, ran: true }
    },
  })
}
