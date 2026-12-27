import { Box, Paper, Typography } from '@mui/material'
import type { ReactNode } from 'react'
import type { AiItem, Box as Place, Finding, SpecCase } from '../../api/specguard'
import { aiValue, limitText, type Shown, type SpecText } from './format'
import OutcomeLabel from './OutcomeLabel'
import RangeBar from './RangeBar'
import SourcePage from './SourcePage'

function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return <Box component="dl" sx={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', columnGap: 2, rowGap: 0.75, my: 1.5 }}>
    {rows.map(([k, v]) => <Box key={k} sx={{ display: 'contents' }}>
      <Typography component="dt" variant="body2" color="textSecondary">{k}</Typography>
      <Typography component="dd" variant="body2" sx={{ m: 0, overflowWrap: 'anywhere' }}>{v}</Typography>
    </Box>)}
  </Box>
}

const sameLine = (a?: Place | null, b?: Place | null) => !!a && !!b && a[1] < b[3] && b[1] < a[3]

export default function EvidencePanel({ c, f, text, shown, label, ai, children }: { c: SpecCase; f: Finding; text: SpecText; shown: Shown; label: string; ai?: AiItem; children?: ReactNode }) {
  const { t } = text
  const review = c.reviews[f.ctq_id], cited = f.extraction?.citation
  const bar = RangeBar({ c, f, text })
  // The value of the AI is not "no value": it is read, but not used before a person has confirmed it.
  const seen = shown === 'AI_READ' && (ai?.value ? aiValue(ai.value) : ai?.said)
  let source: ReactNode
  if (review && (review.page || review.cell)) {
    source = <Facts rows={[[t('sg.where'), review.page ? t('sg.page', { n: review.page }) : `${t('sg.cell')} ${review.cell}`], [t('sg.kind'), review.origin ? text.acted(review) : t('sg.byHand')]]} />
  } else if (review?.origin?.basis) source = <Facts rows={[[t('sg.kind'), text.acted(review)]]} />
  else if (!cited && shown === 'AI_READ') source = null // the AI names the place below
  else if (!cited) source = <Typography variant="body2" color="textSecondary">{t('sg.noSrc')}</Typography>
  else {
    const page = cited.pages?.[0]
    // The AI shows its passage and the page below: one picture is enough, and the same passage is not cited twice.
    const pictured = shown === 'AI_READ' && !!(ai?.page || ai?.cell)
    const repeated = pictured && (ai?.page ? cited.pages?.includes(ai.page) && sameLine(cited.box, ai.box) : cited.cells?.includes(ai!.cell!))
    const rows: [string, ReactNode][] = repeated ? [] : [[t('sg.where'), [page ? t('sg.page', { n: page }) : `${t('sg.cell')} ${cited.cells?.[0]}`, ...cited.section].join(' › ')]]
    if (f.extraction?.authority) rows.push([t('sg.kind'), text.authority(f.extraction.authority)])
    if (f.extraction?.context) rows.push([t('sg.cond'), f.extraction.context])
    source = <>
      {rows.length > 0 && <Facts rows={rows} />}
      {!repeated && <Box component="blockquote" aria-label={t('sg.quote')} sx={{ m: 0, mb: 1.5, px: 1.5, py: 1, bgcolor: 'background.default', borderRadius: 1, fontSize: '.86rem', overflowWrap: 'anywhere' }}>{cited.quote}</Box>}
      {pictured ? null : page && c.images[page] ? <SourcePage image={c.images[page]} alt={`${c.file} · ${t('sg.page', { n: page })}`} box={cited.box} quote={cited.quote} /> : <Typography variant="body2" color="textSecondary">{t('sg.noImg')}</Typography>}
    </>
  }
  return <Paper component="section" aria-label={text.item(f)} sx={{ p: 2, position: { lg: 'sticky' }, top: 16, maxHeight: { lg: 'calc(100vh - 32px)' }, overflow: 'auto' }}>
    <Typography variant="h3">{text.item(f)}</Typography>
    <Box sx={{ mt: 1, fontWeight: 600 }}><OutcomeLabel outcome={shown} text={label} /></Box>
    <Typography variant="body2" color="textSecondary">{text.why(c, f, shown)}</Typography>
    <Facts rows={[[t('sg.req'), limitText(f.requirement, f.comparator, f.unit)], seen ? [t('sg.ai.readAs'), t('sg.ai.notUsed', { value: seen })] : [t('sg.val'), text.stated(c, f) || t('sg.noVal')]]} />
    {bar && <Box sx={{ mb: 1.5 }}>{bar}
      <Typography variant="caption" color="textSecondary" component="div" sx={{ display: 'flex', gap: 2, mt: 0.5, flexWrap: 'wrap' }}>
        <span><Box component="i" sx={{ display: 'inline-block', width: 18, height: 8, borderRadius: 0.5, bgcolor: 'text.secondary', opacity: 0.35, mr: 0.75 }} />{t('sg.acc')}</span>
        <span><Box component="i" sx={{ display: 'inline-block', width: 18, height: 4, borderRadius: 0.5, bgcolor: 'primary.main', mr: 0.75, verticalAlign: 'middle' }} />{t('sg.sup')}</span>
      </Typography></Box>}
    {source}
    {children}
  </Paper>
}
