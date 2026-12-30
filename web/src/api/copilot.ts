import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, waitForJob, type JobState } from './client'

export type Role = 'PLANNER' | 'BUYER'
export type Locale = 'en' | 'zh-TW'
export interface SourceGroup { section: string; lines: string[] }
export interface Answer {
  status: string; notes: string[]; status_note: string | null; structured: boolean; summary: string | null
  parts: { type: string; text: string }[]; recommendations: string[]
  whatif: { plant: string; demand: number; capacity: number }[]
  has_data: boolean; fact_count: number; sources: SourceGroup[]; derivations: string[]; technical: string[]
}
/** The system's reading of the question (the engine's parse_requested_frame) and the part a check found wrong. */
export interface QuestionReading {
  metric: string; level: string; scenario: string; scenario_from_question: boolean; period: 'FUTURE' | 'HORIZON'
  horizon: [string, string] | null; mismatch: 'metric' | 'level' | 'scenario' | 'period' | null
}
export interface RefusalSpecific { type: 'metric' | 'level' | 'scenario' | 'future' | 'unavailable' | 'numbers'; asked?: string | null; cited?: string[]; term?: string | null }
export interface Refusal {
  kind: string; tips: string[]; context: string[]; ref: string | null; fact_groups: SourceGroup[]; suggestions: string[]
  // Owner decision 2026-12-16 (O1-O3, O6, O7); absent on turns from before it.
  cause?: 'ai_error' | 'not_in_data' | 'out_of_range'; retried?: boolean; reading?: QuestionReading
  specific?: RefusalSpecific | null; highlight?: string | null
}
/** The page that belongs to an answer, chosen by the API from the checked numbers (api/copilot/navigation.py). */
export type ViewPage = 'overview' | 'risks' | 'investigation' | 'capacity' | 'scenarios' | 'materials'
export interface ViewLink { page: ViewPage; params: Record<string, string>; name: string | null }
export interface ViewTarget extends ViewLink { open: boolean; others: ViewLink[] }
export interface ChatEntry {
  question: string; answer?: Answer; error?: string; refusal?: Refusal | null
  scenario?: string; view_target?: ViewTarget | null
}
export interface CopilotStatus {
  configured: boolean; real_enabled: boolean; unlocked: boolean; locked?: boolean; until?: number
  max_turns: number; suggestions: string[]; chat: ChatEntry[]; history_count: number; job: JobState | null
}
export interface Clarify { term_id: string; prompt: string; options: { id: string; label: string }[]; default: string }
type AskResult = { kind: 'turn'; entry: ChatEntry } | { kind: 'not_sent'; code: string; message: string }
export type AskOutcome = { status: 'clarify'; clarify: Clarify } | { status: 'done'; result: AskResult }

/** One conversation per plan run and role; it goes on when the page or its scenario changes. */
export function useCopilotStatus(role: Role, runId: string | undefined, locale: Locale) {
  return useQuery({
    queryKey: ['copilot', runId, role, locale],
    queryFn: () => api.get<CopilotStatus>(`/api/copilot?role=${role}&locale=${encodeURIComponent(locale)}`),
    // A question asked before the browser page was reloaded is still running on the server.
    refetchInterval: (query) => (query.state.data?.job ? 2000 : false),
  })
}

/** Unlock, lock and new conversation: each refreshes the Copilot status. */
export function useCopilotAction() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (request: { kind: 'unlock'; password: string } | { kind: 'lock' } | { kind: 'new'; role: Role; scenario: string }) =>
      request.kind === 'unlock' ? api.post('/api/copilot/unlock', { password: request.password })
        : request.kind === 'lock' ? api.post('/api/copilot/lock')
          : api.post('/api/copilot/new', { role: request.role, scenario: request.scenario }),
    onSettled: () => client.invalidateQueries({ queryKey: ['copilot'] }),
  })
}

/** The server gets the data ready while the user is still typing; a failure only means that the question waits for it. */
export function prepareCopilot(role: Role, scenario: string) {
  void api.post('/api/copilot/prepare', { role, scenario }).catch(() => undefined)
}

/** Ask a question: a clarification comes back at once; otherwise the job is polled until it finishes. */
export function useAsk() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: async (body: { role: Role; scenario: string; question: string; locale: Locale; clarify?: { term_id: string; option_id: string } }): Promise<AskOutcome> => {
      const response = await api.post<{ status: 'clarify'; clarify: Clarify } | { status: 'job'; job: JobState }>('/api/copilot/ask', body)
      if (response.status === 'clarify') return response
      const result = await waitForJob<AskResult>(response.job.id, { intervalMs: 700, timeoutMs: 240_000 })
      return { status: 'done', result }
    },
    onSettled: () => client.invalidateQueries({ queryKey: ['copilot'] }),
  })
}
