import type { TFunction } from 'i18next'
import type { Cause } from '../api/pages'

// Copy of dashboard/risk_text.py: the engine's English Risk_Reason / Risk_Signals rewritten phrase by
// phrase for display only (stored values and exports keep the original text). Unknown phrases stay.
const NUMBER = String.raw`([-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?%?)`
const PHRASES: [string, string, string[]][] = [
  [String.raw`internal production covered less than the calculated requirement; inventory/receipts may have covered demand`, 'risk.text.coverage_short', []],
  [String.raw`Priority: (\S+); allocation order: (\S+)`, 'risk.text.priority', ['priority', 'order']],
  [`${NUMBER} units were not fulfilled in their demand week`, 'risk.text.unfulfilled', ['n']],
  [`${NUMBER} units of backlog remain at horizon end`, 'risk.text.ending_backlog', ['n']],
  [`${NUMBER} units are lost sales`, 'risk.text.lost_sales', ['n']],
  [`horizon demand fulfillment is ${NUMBER}`, 'risk.text.fulfillment', ['rate']],
  [String.raw`${NUMBER} (\S+) of production requirement was unmet`, 'risk.text.unmet_workload', ['n', 'unit']],
  ['no inventory remains at horizon end', 'risk.text.no_ending_inventory', []],
  [`ending inventory of ${NUMBER} units is at or below the watch level`, 'risk.text.low_ending_inventory', ['n']],
  ['No modeled service, backlog, loss, or production-coverage risk signal', 'risk.text.none', []],
  ['Plant-week capacity pool is unavailable', 'risk.text.pool_unavailable', []],
  ['Plant-week capacity pool had unmet workload', 'risk.text.pool_unmet', []],
  ['Scenario capacity is below the run baseline', 'risk.text.capacity_below', []],
  ['Scenario demand exceeds baseline demand', 'risk.text.demand_above', []],
  ['Backlog was already open at the start of this week', 'risk.text.opening_backlog', []],
  ['No inventory was available at the start of this week', 'risk.text.no_opening_inventory', []],
  [`Workload factor: ${NUMBER} workload units per product unit`, 'risk.text.workload_factor', ['n']],
]
const G0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const G1 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })

/** Display rounding to one decimal (169.083 → 169.1); percentages are kept as written. */
export function shortNumber(text: string): string {
  if (text.endsWith('%')) return text
  const n = Number(text)
  if (!Number.isFinite(n)) return text
  if (n !== 0 && Math.abs(n) < 0.1) return n.toPrecision(2).replace(/\.?0+$/, '').replace(/\.?0+e/, 'e')
  return Math.abs(n - Math.round(n)) < 0.05 ? G0.format(Math.round(n)) : G1.format(n)
}

/** Readable capacity unit: HOURS and EqWU in plain words (risk_text.unit_text). */
export function unitText(unit: string, t: TFunction): string {
  if (unit === 'HOURS') return t('ent.unit.hours')
  if (unit === 'EqWU') return t('ent.unit.capacity_units')
  return unit
}

/** The engine explanation in the interface language (English is rewritten too, as in Streamlit). */
export function translateRisk(value: unknown, t: TFunction, zh: boolean): string {
  if (typeof value !== 'string') return value === null || value === undefined ? '' : String(value)
  let text = value
  for (const [pattern, key, names] of PHRASES) {
    text = text.replace(new RegExp(pattern, 'g'), (...match: string[]) => {
      const params: Record<string, string> = {}
      names.forEach((name, i) => {
        const group = match[i + 1]
        params[name] = name === 'n' ? shortNumber(group) : name === 'unit' ? unitText(group, t) : group
      })
      return t(key, params)
    })
  }
  return zh ? text.replaceAll('; ', '；') : text
}

const LINE_CAUSES = new Set(['MATERIAL', 'LINE_CAPACITY', 'CHANGEOVER'])

/** One-line cause for the action list (action_views.cause_text). */
export function causeText(cause: Cause | undefined, t: TFunction): string {
  if (!cause) return ''
  return LINE_CAUSES.has(cause.cause) ? t(`reason.${cause.cause}`, { detail: cause.detail }) : t(`cause.${cause.cause}`)
}

/** Binding constraint for the investigation verdict (enterprise_views.reason_text). */
export const reasonText = (cause: Cause, t: TFunction) => t(`reason.${cause.cause}`, { detail: cause.detail })
