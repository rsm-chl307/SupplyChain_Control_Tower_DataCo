import { useState } from 'react'

export interface ViewSection { id: string; label: string; defaultVisible: boolean }
const PREFIX = 'ct.view.v1.'
const PREVIOUS_OVERVIEW: Record<string, string> = {
  causePreview: 'explore', capacityPreview: 'explore', scenarioPreview: 'explore',
  serviceKpis: 'details', pressureKpis: 'details', enterpriseKpis: 'details', weeklyChart: 'details', capacityTable: 'details',
}

function saved(page: string, sections: readonly ViewSection[]): Record<string, boolean> {
  try {
    const raw = localStorage.getItem(`${PREFIX}${page}`)
    const values = raw ? JSON.parse(raw) as Record<string, unknown> : {}
    return Object.fromEntries(sections.map((section) => [section.id,
      typeof values[section.id] === 'boolean' ? values[section.id]
        : page === 'overview' && typeof values[PREVIOUS_OVERVIEW[section.id]] === 'boolean'
          ? values[PREVIOUS_OVERVIEW[section.id]] : section.defaultVisible])) as Record<string, boolean>
  } catch { return Object.fromEntries(sections.map((section) => [section.id, section.defaultVisible])) as Record<string, boolean> }
}

/** Only optional sections are listed. Each page keeps independent browser-local choices. */
export function useViewPreferences(page: string, sections: readonly ViewSection[]) {
  const [values, setValues] = useState(() => saved(page, sections))
  const change = (id: string, visible: boolean) => setValues((current) => {
    const next = { ...current, [id]: visible }
    try { localStorage.setItem(`${PREFIX}${page}`, JSON.stringify(next)) } catch { /* keep the current view usable */ }
    return next
  })
  const reset = () => {
    try { localStorage.removeItem(`${PREFIX}${page}`) } catch { /* keep the current view usable */ }
    setValues(Object.fromEntries(sections.map((section) => [section.id, section.defaultVisible])))
  }
  return { visible: (id: string) => values[id] ?? true, values, change, reset }
}
