import { useTranslation } from 'react-i18next'
import type { AiItem, Comparator, Finding, Outcome, Review, SettingLimits, SpecCase, SpecValue } from '../../api/specguard'

const UNIT: Record<string, string> = { 'ohm*cm': 'Ω·cm', mohm: 'mΩ', degC: '°C', '%/degC': '%/°C', um: 'µm', mm2: 'mm²', deg: '°' }
export const unitText = (u: string) => (u && u !== '1' ? UNIT[u] ?? u : '')
const unit = (u: string) => (unitText(u) ? ` ${unitText(u)}` : '')
const num = (x: unknown) => {
  const n = Number(x)
  return Math.abs(n) >= 1e6
    ? n.toExponential(1).replace(/e\+(\d+)/, (_, e: string) => ` × 10${[...e].map((c) => '⁰¹²³⁴⁵⁶⁷⁸⁹'[Number(c)]).join('')}`)
    : String(x)
}

export function limitText(v: SpecValue, comparator: Comparator, u: string): string {
  if (comparator === 'MIN') return `${v.lower_inclusive === false ? '>' : '≥'} ${num(v.lower)}${unit(u)}`
  if (comparator === 'MAX') return `${v.upper_inclusive === false ? '<' : '≤'} ${num(v.upper)}${unit(u)}`
  if (comparator === 'RANGE') return `${num(v.lower)} – ${num(v.upper)}${unit(u)}`
  if (comparator === 'NOMINAL_TOL') {
    const plus = v.tol_plus ?? v.tol, minus = v.tol_minus ?? v.tol
    return plus === minus ? `${num(v.nominal)} ± ${plus}${unit(u)}` : `${num(v.nominal)} +${plus} / −${minus}${unit(u)}`
  }
  if (comparator === 'POINT') return `${num(v.value)}${unit(u)}`
  return (v.allowed ?? (v.text ? [v.text] : [])).join(' / ')
}

/** The AI value is written for the service: "45 +0.2/-0.2 deg". */
export const aiValue = (v: string) => v.replace(/\+(\S+)\/-\1(?=\s|$)/, '± $1').replace(/ (\S+)$/, (all, u: string) => (UNIT[u] ? ` ${UNIT[u]}` : all))

/** Numeric interval of a requirement or a stated value; open ends are infinite. */
export function interval(v: SpecValue, comparator?: Comparator): [number, number] | null {
  if (comparator === 'MIN') return [Number(v.lower), Infinity]
  if (comparator === 'MAX') return [-Infinity, Number(v.upper)]
  if (comparator === 'RANGE') return [Number(v.lower), Number(v.upper)]
  if (comparator === 'NOMINAL_TOL') return [Number(v.nominal) - Number(v.tol_minus ?? v.tol), Number(v.nominal) + Number(v.tol_plus ?? v.tol)]
  if (comparator === 'POINT') return [Number(v.value), Number(v.value)]
  return null
}

export type Shown = Outcome | 'AI_READ' | 'BOTH_MISSED'
/**
 * What the list says about an open item, by what the person has to do next: compare one answer of the AI with its source
 * (AI_READ), or look and choose (NEEDS_REVIEW). For the display only; the outcome of the service does not change.
 */
export function shownAs(c: SpecCase, f: Finding, ai?: AiItem): Shown {
  if (f.outcome === 'PASS' || f.outcome === 'FAIL') return f.outcome
  if (c.reviews[f.ctq_id]) return c.reviews[f.ctq_id].origin ? 'NEEDS_REVIEW' : f.outcome
  if (!ai) return f.outcome
  if (ai.readings || ai.by === 'RULES' || ai.result === 'AGREED') return 'NEEDS_REVIEW'
  if (ai.value || ai.result === 'AS_WRITTEN') return 'AI_READ'
  return f.outcome === 'UNKNOWN' && ai.result === 'NOT_STATED' ? 'BOTH_MISSED' : 'NEEDS_REVIEW'
}

/** Accepted by a person although a part of the value is outside the requirement: never shown as a plain pass. */
export const deviates = (f: Finding) => f.reason === 'JUDGED_MET'

/** Texts that depend on the language and on a person's review. */
export function useSpecText() {
  const { t, i18n } = useTranslation()
  const zh = i18n.language !== 'en'
  const known = (key: string, otherwise: string, values: Record<string, string> = {}) =>
    (i18n.exists(key, { lng: i18n.language, fallbackLng: [] }) ? t(key, values) : otherwise)
  return {
    t, zh, known,
    acted: (r: Review) => [t(r.origin?.basis ? `sg.ai.acted.${r.origin.basis}` : r.action === 'ASK_SUPPLIER' ? 'sg.acted.ASK_SUPPLIER' : r.origin?.kind === 'RULES_READING' ? 'sg.ai.acted.RULES' : r.origin?.kind === 'AI_SUGGESTION' ? 'sg.ai.accepted' : `sg.acted.${r.action}`),
      r.action !== 'JUDGE' && typeof r.meets === 'boolean' && t(r.meets ? 'sg.acted.MET' : 'sg.acted.NOT_MET')].filter(Boolean).join(t('sg.sep')),
    item: (f: { ctq_id: string; name: string; name_zh?: string }) => (zh ? known(`sg.ctq.${f.ctq_id}`, f.name_zh || f.name) : f.name),
    family: (id: string, m?: { label: string; label_zh: string }) => (zh ? known(`sg.family.${id}`, m?.label_zh || id) : m?.label ?? id),
    error: (code: string) => known(`sg.err.${code}`, t('sg.err.else')),
    authority: (a: string) => known(`sg.auth.${a}`, a),
    why: (c: SpecCase, f: Finding, shown?: Shown) => (shown === 'AI_READ' || shown === 'BOTH_MISSED' ? t(`sg.why.${shown}`)
      : shown === 'NEEDS_REVIEW' && f.outcome === 'UNKNOWN' && !c.reviews[f.ctq_id] ? t('sg.why.AI_UNSURE') : c.reviews[f.ctq_id]?.action === 'JUDGE' ? t('sg.acted.JUDGE')
      : known(`sg.why.${f.reason.split(':')[0]}`, t('sg.whyElse'))),
    stated: (c: SpecCase, f: Finding) => {
      const r = c.reviews[f.ctq_id], e = f.extraction
      if (r?.origin?.basis === 'REFERENCE') return t('sg.ai.reference', { value: aiValue(r.origin.shown_value ?? '') })
      if (r?.action === 'ASK_SUPPLIER' && r.origin?.shown_value) return t('sg.ai.notUsed', { value: aiValue(r.origin.shown_value) })
      if (r?.action === 'CORRECT') return r.origin ? aiValue(r.value ?? '') : r.value ?? ''
      if (r?.action === 'JUDGE') return t(r.meets ? 'sg.yes' : 'sg.no')
      if (e?.conflict_values?.length) return e.conflict_values.map((v) => limitText(v, v.comparator ?? '', f.unit)).join(' ⇄ ')
      return e?.value ? limitText(e.value, e.value.comparator ?? '', f.unit) : ''
    },
  }
}
export type SpecText = ReturnType<typeof useSpecText>

type Field = 'lower' | 'upper' | 'nominal' | 'tol' | 'tol_plus' | 'tol_minus'
export const LIMIT_FIELDS: Record<string, [Field, string][]> = {
  MIN: [['lower', 'sg.set.MIN']], MAX: [['upper', 'sg.set.MAX']],
  RANGE: [['lower', 'sg.set.lower'], ['upper', 'sg.set.upper']], NOMINAL_TOL: [['nominal', 'sg.set.nominal'], ['tol', 'sg.set.tol']],
}

/** "300 +30 / −10" has a tolerance for each side. */
export const TWO_SIDED: [Field, string][] = [['nominal', 'sg.set.nominal'], ['tol_plus', 'sg.set.tolPlus'], ['tol_minus', 'sg.set.tolMinus']]
export const limitFields = (shape: string, v: SettingLimits) => (shape === 'NOMINAL_TOL' && v.tol_plus !== undefined ? TWO_SIDED : LIMIT_FIELDS[shape] ?? [])

/** Every field of the requirement holds something. The service checks the numbers themselves. */
export function limitFilled(shape: string, v: SettingLimits | null): boolean {
  if (!v) return false
  if (shape === 'CATEGORICAL') return (v.allowed ?? []).length > 0
  if (shape === 'ATTESTATION') return Boolean(v.text?.trim())
  return limitFields(shape, v).every(([key]) => Boolean(v[key]?.trim()))
}
