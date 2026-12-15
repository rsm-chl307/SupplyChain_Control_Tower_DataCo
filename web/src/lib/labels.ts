import { useTranslation } from 'react-i18next'
import baseEn from '../locales/generated/en.json'

const EN = baseEn as Record<string, string>
// Reverse lookup used by dashboard/i18n.localize: an English owned label stored as data → its key.
const SOURCE_KEYS: Record<string, string> = Object.fromEntries(
  Object.entries(EN).filter(([key]) => !key.startsWith('scenario.')).map(([key, value]) => [value, key]),
)
// Ratio metrics (dashboard/display_metadata METRICS kind "ratio") and ratio suffixes.
const RATIO_METRICS = new Set(['Production_Coverage_Rate', 'Demand_Fulfillment_Rate', 'Horizon_Service_Level',
  'Weekly_Service_Level', 'Capacity_Utilization', 'Service_Level', 'Allocation_Rate'])
const RATIO_SUFFIXES = ['_Rate', '_Utilization', '_Level', '_Pct']

export const isRatio = (column: string) => RATIO_METRICS.has(column) || RATIO_SUFFIXES.some((s) => column.endsWith(s))

/** Labels that follow dashboard/display_metadata.label, ui_shell.scenario_label and i18n.localize. */
export function useLabels() {
  const { t, i18n } = useTranslation()
  const has = (key: string) => key in EN
  const metric = (column: string): string => {
    if (has(`metric.${column}.label`)) return t(`metric.${column}.label`)
    if (has(`field.${column}`)) return t(`field.${column}`)
    return column
  }
  const metricHelp = (column: string): string | undefined =>
    has(`metric.${column}.help`) ? t(`metric.${column}.help`) : undefined
  const scenario = (value: string): string => {
    if (value.endsWith('_Countermeasures') && value.length > '_Countermeasures'.length) {
      return `${scenario(value.slice(0, -'_Countermeasures'.length))} + ${t('cm.suffix')}`
    }
    return has(`scenario.${value}`) ? t(`scenario.${value}`) : value.replaceAll('_', ' ')
  }
  const localize = (value: unknown): string => {
    const text = String(value)
    const key = SOURCE_KEYS[text]
    return key ? t(key) : text
  }
  const code = (value: unknown): string => (has(`shell.code.${value}`) ? t(`shell.code.${value}`) : localize(value))
  return { t, metric, metricHelp, scenario, localize, code, zh: i18n.language === 'zh-TW' }
}
