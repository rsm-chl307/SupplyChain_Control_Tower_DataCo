// Display formatting identical to dashboard/ui_shell.py (copies only; values are never recalculated).
const finite = (value: unknown): number | null => {
  if (value === null || value === undefined || value === '') return null
  const n = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(n) ? n : null
}

const group = (digits: number) =>
  new Intl.NumberFormat('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
const G0 = group(0)
const G1 = group(1)

/** Whole numbers without decimals, otherwise one decimal; '—' when missing. */
export function formatQuantity(value: unknown): string {
  const n = finite(value)
  if (n === null) return '—'
  return Number.isInteger(n) ? G0.format(n) : G1.format(n)
}

/** Ratio as a percentage with one decimal (0.9772 → 97.7%). */
export function formatRatio(value: unknown): string {
  const n = finite(value)
  return n === null ? '—' : `${(n * 100).toFixed(1)}%`
}

/** Percentage-point difference of two ratios, signed (−0.0267 → −2.7 pp). */
export function formatPoints(value: unknown): string {
  const n = finite(value)
  if (n === null) return '—'
  const pts = n * 100
  return `${pts >= 0 && !Object.is(pts, -0) ? '+' : '-'}${Math.abs(pts).toFixed(1)} pp`
}

/** Signed change of a quantity. */
export function formatSignedQuantity(value: unknown): string {
  const n = finite(value)
  if (n === null) return '—'
  const text = Number.isInteger(n) ? G0.format(Math.abs(n)) : G1.format(Math.abs(n))
  return `${n >= 0 ? '+' : '-'}${text}`
}

/** 'YYYY-MM-DD' → 'MM/DD' (heat map and weekly axes). */
export const shortWeek = (date: string) => `${date.slice(5, 7)}/${date.slice(8, 10)}`
