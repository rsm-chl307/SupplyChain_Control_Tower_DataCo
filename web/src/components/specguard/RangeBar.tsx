import { Box, useTheme } from '@mui/material'
import type { Finding, SpecCase } from '../../api/specguard'
import { interval, limitText, type SpecText } from './format'

/** The buyer's accepted range (thick, neutral) and the document value (thin) on one linear scale. */
export default function RangeBar({ c, f, text }: { c: SpecCase; f: Finding; text: SpecText }) {
  const { palette } = useTheme()
  const e = f.extraction
  if (['CORRECT', 'JUDGE'].includes(c.reviews[f.ctq_id]?.action ?? '')) return null // shown as text
  if (f.kind !== 'NUMERIC' || e?.status !== 'STATED' || !e.value) return null
  const accepted = interval(f.requirement, f.comparator), stated = interval(e.value, e.value.comparator)
  if (!accepted || !stated) return null
  const ends = [...accepted, ...stated].filter(Number.isFinite)
  let lo = Math.min(...ends), hi = Math.max(...ends)
  if (lo > 0 && hi / lo > 50) return null // a linear scale would hide the comparison
  const pad = (hi - lo || Math.abs(hi) * 0.1 || 1) * 0.35
  lo -= pad; hi += pad
  const x = (v: number) => (v === -Infinity ? 0 : v === Infinity ? 200 : ((v - lo) / (hi - lo)) * 200)
  const [a, b] = [accepted, stated]
  const label = `${text.t('sg.acc')} ${limitText(f.requirement, f.comparator, f.unit)} · ${text.t('sg.sup')} ${text.stated(c, f)}`
  return <Box component="svg" viewBox="0 0 200 16" preserveAspectRatio="none" role="img" aria-label={label}
    sx={{ display: 'block', width: '100%', maxWidth: 210, height: 16, mt: 0.5 }}>
    <title>{label}</title>
    <rect x="0" y="7.5" width="200" height="1" fill={palette.divider} />
    <rect x={x(a[0])} y="2" width={Math.max(2, x(a[1]) - x(a[0]))} height="12" rx="2" fill={palette.text.secondary} opacity=".35" />
    {b[0] === b[1] ? <rect x={x(b[0]) - 2} y="0" width="4" height="16" rx="1" fill={palette.primary.main} />
      : <rect x={x(b[0])} y="6" width={Math.max(2, x(b[1]) - x(b[0]))} height="4" rx="1" fill={palette.primary.main} />}
  </Box>
}
