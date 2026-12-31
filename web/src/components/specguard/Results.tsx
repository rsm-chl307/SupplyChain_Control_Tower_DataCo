import { Alert, Box, Button, Chip, Stack, Table, TableBody, TableCell, TableHead, TableRow, ToggleButton, ToggleButtonGroup, Typography } from '@mui/material'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { Action, AiItem, Finding, ReviewInput, SpecCase, SpecConfig } from '../../api/specguard'
import { useOverlay } from '../../lib/navigation'
import EvidencePanel from './EvidencePanel'
import { aiValue, deviates, limitText, shownAs, type Shown, type SpecText } from './format'
import OutcomeLabel from './OutcomeLabel'
import RangeBar from './RangeBar'
import ReviewForm, { type AiRead } from './ReviewForm'

/** On a phone the result stands under the item name instead of in a fourth column. */
const WIDE = { display: { xs: 'none', sm: 'table-cell' } }
const ORDER: Shown[] = ['FAIL', 'NEEDS_REVIEW', 'AI_READ', 'UNKNOWN', 'BOTH_MISSED', 'PASS']
/** These filters are offered only when there is such an item. */
const AFTER_AI: Shown[] = ['AI_READ', 'BOTH_MISSED']

export default function Results({ c, config, text, busy, error, suggested = [], aiItem, aid, onReview, onSignOff, onRematerial }: {
  c: SpecCase; config: SpecConfig; text: SpecText; busy: boolean; error: string | null
  suggested?: string[]; aiItem?: (f: Finding) => AiItem | undefined; aid?: (f: Finding, manual: (start?: Action, read?: AiRead) => ReactNode) => ReactNode // items with an open AI suggestion; its panel, which places the manual form
  onReview: (input: ReviewInput) => void; onSignOff: () => void; onRematerial: () => void
}) {
  const { t, zh } = text
  const [filter, setFilter] = useState<Shown | 'ALL'>('ALL')
  const [picked, setPicked] = useState<string | null>(null)
  const panel = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const state = (f: Finding) => shownAs(c, f, aiItem?.(f))
  /** An item the person has just recorded stays undecided: the name of the open state would be wrong. */
  const label = (f: Finding) => (deviates(f) ? t('sg.out.JUDGED_MET') : f.outcome === 'UNKNOWN' && c.reviews[f.ctq_id]?.origin ? t('sg.docOut.NEEDS_REVIEW') : t(`sg.out.${state(f)}`))
  const count = (o: Shown) => c.findings.filter((f) => state(f) === o).length
  const differing = c.findings.filter(deviates).length // said beside the result of the whole document as well
  const filters = ORDER.filter((o) => count(o) > 0 || !(AFTER_AI.includes(o) || (o === 'UNKNOWN' && AFTER_AI.some(count))))
  const sorted = [...c.findings].sort((a, b) => ORDER.indexOf(state(a)) - ORDER.indexOf(state(b)) || Number(b.critical) - Number(a.critical))
  const rows = sorted.filter((f) => filter === 'ALL' || state(f) === filter)
  const current = rows.find((f) => f.ctq_id === picked) ?? rows[0]
  /** Read by the AI and not used yet: shown in the list as well, so that it does not say "no value" there. */
  const seen = (f: Finding) => {
    const ai = state(f) === 'AI_READ' ? aiItem?.(f) : undefined
    return ai?.value ? aiValue(ai.value) : ai?.said
  }
  const manual = (f: Finding) => (start?: Action, read?: AiRead) => <ReviewForm key={`${f.ctq_id}-${c.seq}`} c={c} f={f} text={text} busy={busy} error={error} start={start} read={read} onReview={onReview} />
  // On a narrow screen the panel stands below the list. Going there is a step, so that Back returns to the list.
  const [atPanel, goToPanel, backToList] = useOverlay('item')
  const scrollToPanel = () => panel.current?.scrollIntoView({ block: 'start' })
  useEffect(() => { if (atPanel) scrollToPanel() }, [atPanel])
  const pick = (id: string) => {
    setPicked(id)
    if (!window.matchMedia?.('(max-width: 1199px)').matches) return
    if (atPanel) scrollToPanel()
    else goToPanel()
  }
  const left = c.open_items.length
  const nextOpen = sorted.find((f) => suggested.includes(f.ctq_id) && f.ctq_id !== current?.ctq_id)
    ?? sorted.find((f) => c.open_items.includes(f.ctq_id) && f.ctq_id !== current?.ctq_id)
    ?? sorted.find((f) => c.open_items.includes(f.ctq_id))
  return <>
    <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1.5, alignItems: 'center', mb: 2 }}>
      <Typography sx={{ fontWeight: 700, fontSize: '1.05rem' }}>{c.outcome && <OutcomeLabel outcome={c.outcome} text={`${t(`sg.docOut.${c.outcome}`)}${differing ? t('sg.docDiffers', { n: differing }) : ''}`} />}</Typography>
      <Typography variant="body2" color="textSecondary" sx={{ flex: 1, minWidth: 180 }}>
        {c.sign_off ? t('sg.signed', { who: c.sign_off.actor, when: new Date(c.sign_off.at).toLocaleString(zh ? 'zh-TW' : 'en') }) : left ? t('sg.left', { n: left }) : t('sg.signReady')}
      </Typography>
      {!c.sign_off && <>
        {nextOpen && <Button size="small" onClick={() => { setFilter('ALL'); pick(nextOpen.ctq_id) }}>{t('sg.nextOpen')}</Button>}
        <Button size="small" color="inherit" onClick={onRematerial}>{t('sg.otherMaterial')}</Button>
        <Button size="small" variant="outlined" disabled={left > 0 || busy} onClick={onSignOff}>{t('sg.sign')}</Button>
      </>}
    </Stack>
    {error && ['four_eyes', 'open_items', 'signed_off'].includes(error) && <Alert severity="warning" sx={{ mb: 2 }}>{text.error(error)}</Alert>}
    <ToggleButtonGroup exclusive size="small" value={filter} onChange={(_, v: Shown | 'ALL' | null) => v && setFilter(v)} aria-label={t('sg.res')}
      sx={{ mb: 2, flexWrap: 'wrap', gap: 1, '& .MuiToggleButton-root': { border: 1, borderColor: 'divider', borderRadius: '8px !important', m: '0 !important', textTransform: 'none', color: 'text.primary' } }}>
      <ToggleButton value="ALL">{t('sg.all')}&nbsp;<b>{c.findings.length}</b></ToggleButton>
      {filters.map((o) => <ToggleButton key={o} value={o}><OutcomeLabel outcome={o} text={t(`sg.out.${o}`)} />&nbsp;<b>{count(o)}</b></ToggleButton>)}
    </ToggleButtonGroup>
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0,1fr)', lg: 'minmax(0,1.15fr) minmax(340px,.85fr)' }, gap: 2.5, alignItems: 'start' }}>
      <Box ref={list} sx={{ overflowX: 'auto' }}>
        <Table size="small" sx={{ '& td, & th': { px: 1.25, py: 1, verticalAlign: 'top' } }}>
          <TableHead><TableRow>{['item', 'req', 'val', 'res'].map((k) => <TableCell key={k} sx={{ color: 'text.secondary', ...(k === 'res' && WIDE) }}>{t(`sg.${k}`)}</TableCell>)}</TableRow></TableHead>
          <TableBody>{rows.map((f) => {
            const review = c.reviews[f.ctq_id]
            return <TableRow key={f.ctq_id} hover selected={f === current} onClick={() => pick(f.ctq_id)} sx={{ cursor: 'pointer' }}>
              <TableCell>
                <Box component="button" type="button" aria-pressed={f === current} sx={{ all: 'unset', cursor: 'pointer', fontWeight: 600, '&:focus-visible': { outline: 2, outlineColor: 'primary.main', outlineOffset: 2 } }}>{text.item(f)}</Box>
                {suggested.includes(f.ctq_id) && <Chip size="small" color="primary" variant="outlined" label={t('sg.ai.chip')} sx={{ ml: 0.75, height: 20 }} />}
                {f.critical && <Chip size="small" variant="outlined" label={t('sg.crit')} sx={{ ml: 0.75, height: 20 }} />}
                <Box sx={{ display: { sm: 'none' }, mt: 0.5 }}><OutcomeLabel outcome={state(f)} text={label(f)} /></Box>
              </TableCell>
              <TableCell sx={{ overflowWrap: 'anywhere' }}>{limitText(f.requirement, f.comparator, f.unit)}</TableCell>
              <TableCell sx={{ overflowWrap: 'anywhere' }}>{seen(f) ? t('sg.ai.notUsed', { value: seen(f)! }) : text.stated(c, f) || <Typography component="span" variant="body2" color="textSecondary">{t('sg.noVal')}</Typography>}<RangeBar c={c} f={f} text={text} /></TableCell>
              <TableCell sx={WIDE}><OutcomeLabel outcome={state(f)} text={label(f)} />
                {review && <Typography variant="caption" color="textSecondary" component="div">{t('sg.saved', { who: review.actor, what: text.acted(review) })}</Typography>}</TableCell>
            </TableRow>
          })}</TableBody>
        </Table>
        {rows.length === 0 && <Typography color="textSecondary" sx={{ p: 2 }}>{t('sg.noRows')}</Typography>}
      </Box>
      {current && <Box ref={panel} sx={{ minWidth: 0, height: '100%' }}>
        <Button size="small" sx={{ display: { xs: 'inline-flex', lg: 'none' }, mb: 1 }} onClick={() => (atPanel ? backToList() : list.current?.scrollIntoView({ block: 'start' }))}>{t('sg.backToItems')}</Button>
        <EvidencePanel c={c} f={current} text={text} shown={state(current)} label={label(current)} ai={aiItem?.(current)}>
          {aid?.(current, manual(current)) || manual(current)()}
        </EvidencePanel>
      </Box>}
    </Box>
    <Typography variant="caption" color="textSecondary" component="p" sx={{ mt: 2 }}>
      {text.family(c.choice!.family, config.families[c.choice!.family])} · {t('sg.by')} {c.confirmed_by}</Typography>
  </>
}
