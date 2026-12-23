import { Box, Paper, Typography } from '@mui/material'
import { useEffect, useRef, type ReactNode } from 'react'
import type { Box as Place, Finding, PageImage, SpecCase } from '../../api/specguard'
import { limitText, type SpecText } from './format'
import OutcomeLabel from './OutcomeLabel'
import RangeBar from './RangeBar'

function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return <Box component="dl" sx={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', columnGap: 2, rowGap: 0.75, my: 1.5 }}>
    {rows.map(([k, v]) => <Box key={k} sx={{ display: 'contents' }}>
      <Typography component="dt" variant="body2" color="textSecondary">{k}</Typography>
      <Typography component="dd" variant="body2" sx={{ m: 0, overflowWrap: 'anywhere' }}>{v}</Typography>
    </Box>)}
  </Box>
}

/** Page image with the cited passage marked and scrolled into view. */
export function PageCrop({ image, alt, box }: { image: PageImage; alt: string; box?: Place | null }) {
  const frame = useRef<HTMLDivElement>(null), mark = useRef<HTMLDivElement>(null)
  useEffect(() => { if (frame.current && mark.current) frame.current.scrollTop = Math.max(0, mark.current.offsetTop - 110) }, [image.src, box])
  const pct = (v: number, all: number) => `${(v / all) * 100}%`
  return <Box ref={frame} tabIndex={0} sx={{ maxHeight: 320, overflow: 'auto', border: 1, borderColor: 'divider', borderRadius: 1 }}>
    <Box sx={{ position: 'relative', aspectRatio: `${image.width} / ${image.height}`, bgcolor: '#fff' }}>
      <Box component="img" src={image.src} alt={alt} sx={{ display: 'block', width: '100%' }} />
      {box && <Box ref={mark} sx={{ position: 'absolute', border: '2px solid #4f46e5', bgcolor: 'rgba(99,102,241,.18)', borderRadius: 0.5,
        left: pct(box[0] - 4, image.width), top: pct(box[1] - 3, image.height),
        width: pct(box[2] - box[0] + 8, image.width), height: pct(box[3] - box[1] + 6, image.height) }} />}
    </Box>
  </Box>
}

export default function EvidencePanel({ c, f, text, children }: { c: SpecCase; f: Finding; text: SpecText; children?: ReactNode }) {
  const { t } = text
  const review = c.reviews[f.ctq_id], cited = f.extraction?.citation
  const bar = RangeBar({ c, f, text })
  let source: ReactNode
  if (review && (review.page || review.cell)) {
    source = <Facts rows={[[t('sg.where'), review.page ? t('sg.page', { n: review.page }) : `${t('sg.cell')} ${review.cell}`], [t('sg.kind'), review.origin ? text.acted(review) : t('sg.byHand')]]} />
  } else if (!cited) source = <Typography variant="body2" color="textSecondary">{t('sg.noSrc')}</Typography>
  else {
    const page = cited.pages?.[0]
    const rows: [string, ReactNode][] = [[t('sg.where'), [page ? t('sg.page', { n: page }) : `${t('sg.cell')} ${cited.cells?.[0]}`, ...cited.section].join(' › ')]]
    if (f.extraction?.authority) rows.push([t('sg.kind'), text.authority(f.extraction.authority)])
    if (f.extraction?.context) rows.push([t('sg.cond'), f.extraction.context])
    source = <>
      <Facts rows={rows} />
      <Box component="blockquote" aria-label={t('sg.quote')} sx={{ m: 0, mb: 1.5, px: 1.5, py: 1, bgcolor: 'background.default', borderRadius: 1, fontSize: '.86rem', overflowWrap: 'anywhere' }}>{cited.quote}</Box>
      {page && c.images[page] ? <PageCrop image={c.images[page]} alt={`${c.file} ${page}`} box={cited.box} /> : <Typography variant="body2" color="textSecondary">{t('sg.noImg')}</Typography>}
    </>
  }
  return <Paper component="section" aria-label={text.item(f)} sx={{ p: 2, position: { lg: 'sticky' }, top: 16, maxHeight: { lg: 'calc(100vh - 32px)' }, overflow: 'auto' }}>
    <Typography variant="h3">{text.item(f)}</Typography>
    <Box sx={{ mt: 1, fontWeight: 600 }}><OutcomeLabel outcome={f.outcome} text={t(`sg.out.${f.outcome}`)} /></Box>
    <Typography variant="body2" color="textSecondary">{text.why(c, f)}</Typography>
    <Facts rows={[[t('sg.req'), limitText(f.requirement, f.comparator, f.unit)], [t('sg.val'), text.stated(c, f) || t('sg.noVal')]]} />
    {bar && <Box sx={{ mb: 1.5 }}>{bar}
      <Typography variant="caption" color="textSecondary" component="div" sx={{ display: 'flex', gap: 2, mt: 0.5, flexWrap: 'wrap' }}>
        <span><Box component="i" sx={{ display: 'inline-block', width: 18, height: 8, borderRadius: 0.5, bgcolor: 'text.secondary', opacity: 0.35, mr: 0.75 }} />{t('sg.acc')}</span>
        <span><Box component="i" sx={{ display: 'inline-block', width: 18, height: 4, borderRadius: 0.5, bgcolor: 'primary.main', mr: 0.75, verticalAlign: 'middle' }} />{t('sg.sup')}</span>
      </Typography></Box>}
    {source}
    {children}
  </Paper>
}
