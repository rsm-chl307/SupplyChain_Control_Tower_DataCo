import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import { Alert, Box, Button, FormControlLabel, Radio, RadioGroup, Stack, TextField, Typography } from '@mui/material'
import { useState, type ReactNode } from 'react'
import type { Action, AiBasis, AiDecision, AiItem, AiReading, AiResult, Finding, ReadBy, SpecCase } from '../../api/specguard'
import { aiValue, limitText, type SpecText } from './format'
import type { AiRead } from './ReviewForm'
import SourcePage from './SourcePage'

/** Doubts that can turn the result around come first; the two frequent, weak ones come last. */
const WEAK = ['NAME_NOT_FOUND', 'UNKNOWN_WORD']

interface Props {
  c: SpecCase; f: Finding; item: AiItem; result: AiResult; text: SpecText; busy: boolean; error: string | null
  manual: (start?: Action, read?: AiRead) => ReactNode // the form in which a person enters the value or asks the supplier
  onAccept: (reason: string, confirmed: string[], basis: AiBasis | null, reading: ReadBy | null, decision: AiDecision | null) => void
}
const frame = { mt: 2, pt: 2, borderTop: 1, borderColor: 'divider' }
const quoted = { m: 0, my: 1, px: 1.5, py: 1, bgcolor: 'background.default', borderRadius: 1, fontSize: '.86rem', overflowWrap: 'anywhere' } as const
const nature = (r: AiReading) => (r.result === 'REFERENCE' ? 'reference' : r.result === 'BASIS_OPEN' ? 'open' : 'spec')

/** Where the rules and the AI differ, both readings stand side by side and a person chooses one. */
export default function AiSuggestion(props: Props) {
  const { c, f, item, text: { t } } = props
  const [by, setBy] = useState<ReadBy | 'NEITHER' | null>(null)
  const readings = item.readings
  if (!readings) return <Suggestion {...props} />
  const review = c.reviews[f.ctq_id]
  const chosen = readings.find((r) => r.by === (review ? (review.origin?.kind === 'RULES_READING' ? 'RULES' : 'AI') : by))
  const one = chosen && <Suggestion key={chosen.by} {...props} item={{ ...item, ...chosen, readings: undefined }} chosen />
  if (review) return one
  return <Box component="section" aria-label={t('sg.ai.two')} sx={frame}>
    <Typography variant="h4" component="h4">{t('sg.ai.two')}</Typography>
    <Typography variant="body2" color="textSecondary" sx={{ my: 1 }}>{t('sg.ai.twoHint')}</Typography>
    <RadioGroup aria-label={t('sg.ai.two')} value={by ?? ''} onChange={(e) => setBy(e.target.value as ReadBy | 'NEITHER')}
      sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0,1fr)', sm: 'repeat(2, minmax(0,1fr))' }, gap: 1 }}>
      {readings.map((r) => <Box key={r.by} sx={{ border: 1, borderColor: by === r.by ? 'primary.main' : 'divider', borderRadius: 1, p: 1.25, minWidth: 0 }}>
        <FormControlLabel value={r.by} disabled={!r.value} sx={{ alignItems: 'flex-start', m: 0 }} control={<Radio size="small" sx={{ p: 0, pr: 1 }} />}
          label={<Typography component="span" variant="body2">{t(`sg.ai.by.${r.by}`)}
            <Typography component="span" sx={{ display: 'block', fontSize: '1.05rem', fontWeight: 700, overflowWrap: 'anywhere' }}>{r.value ? aiValue(r.value) : t('sg.ai.noForm')}</Typography></Typography>} />
        {r.value && <Typography variant="caption" color="textSecondary" component="p">{t(`sg.ai.nature.${nature(r)}`)}{t('sg.sep')}{r.page ? t('sg.page', { n: r.page }) : `${t('sg.cell')} ${r.cell}`}</Typography>}
        {r.by === 'AI' && item.name && <Typography variant="body2" sx={{ mt: 0.5, overflowWrap: 'anywhere' }}>{t('sg.ai.words.name')}{t('sg.colon')}<b>{item.name}</b></Typography>}
        {r.quote && <Box component="blockquote" sx={quoted}>{r.quote}</Box>}
      </Box>)}
      <FormControlLabel value="NEITHER" sx={{ m: 0, gridColumn: '1 / -1' }} control={<Radio size="small" sx={{ p: 0, pr: 1 }} />} label={<Typography variant="body2">{t('sg.ai.neither')}</Typography>} />
    </RadioGroup>
    {by === 'NEITHER' ? props.manual('CORRECT') : one}
  </Box>
}

/** One reading beside its source. Only a person's acceptance turns it into a value. */
function Suggestion({ c, f, item, result, text, busy, error, manual, onAccept, chosen = false }: Props & { chosen?: boolean }) {
  const { t } = text
  const [answers, setAnswers] = useState<Record<string, 'yes' | 'no'>>({})
  const [decision, setDecision] = useState<AiDecision | ''>('')
  const [reason, setReason] = useState('')
  const [basis, setBasis] = useState<AiBasis | 'NONE' | null>(null)
  // The document does not say what the value is worth, or says that it is only a reference (ADR-049).
  const classify = item.result === 'BASIS_OPEN' || item.result === 'REFERENCE'
  const options = (['SUPPLIER_SPEC', 'REFERENCE', 'NONE'] as const).filter((o) => o !== 'SUPPLIER_SPEC' || item.may_be_spec)
  const asReference = basis === 'REFERENCE'
  const image = item.page ? result.images[item.page] : undefined
  const warnings = (classify && basis !== 'SUPPLIER_SPEC' ? [] : [...item.warnings]).sort((a, b) => Number(WEAK.includes(a.code)) - Number(WEAK.includes(b.code)))
  const byRules = item.by === 'RULES', title = byRules ? 'sg.ai.by.RULES' : 'sg.ai.title'
  const head = <Typography variant="h4" component="h4" sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mb: 1 }}>
    <SmartToyOutlinedIcon fontSize="small" color="primary" aria-hidden />{t(title)}</Typography>
  // What the rules read is cited above already, with its page, until a person has decided.
  const cited = byRules && !c.reviews[f.ctq_id]
  const quote = !cited && item.quote && <Box component="blockquote" aria-label={t('sg.ai.quote')} sx={quoted}>{item.quote}</Box>
  /** The words of the document the answer rests on; the name comes first, because a wrong item is the costliest mistake. */
  const words = !byRules && (['name', 'limit', 'worth', 'condition'] as const).filter((k) => item[k] && (k !== 'worth' || item.worth !== item.limit))
  const source = words && words.length > 0 && <Box component="dl" aria-label={t('sg.ai.words')} sx={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', columnGap: 1.5, rowGap: 0.5, my: 1 }}>
    {words.map((k) => <Box key={k} sx={{ display: 'contents' }}>
      <Typography component="dt" variant="body2" color="textSecondary">{t(`sg.ai.words.${k}`)}</Typography>
      <Typography component="dd" variant="body2" sx={{ m: 0, fontWeight: k === 'name' ? 700 : 400, overflowWrap: 'anywhere' }}>{item[k]}</Typography>
    </Box>)}
  </Box>
  const page = !cited && image && <SourcePage image={image} alt={`${c.file} · ${t('sg.page', { n: item.page! })}`} box={item.box} quote={item.quote} />
  /** The words that raised the doubt, unless the label or the quote above shows them already. */
  const said = (w: AiItem['warnings'][number]) => {
    if (w.code === 'UNKNOWN_WORD' || w.code === 'NAME_BY_MODEL' || w.code === 'UNIT_BY_MODEL' || w.detail.includes('…')) return ''
    if (w.code.startsWith('RULES_')) return /^UNEXPLAINED: [A-Z]+: (.+)$/.exec(w.detail)?.[1] ?? '' // the rest is internal
    if (w.code === 'LIMIT_BY_MODEL') return w.detail.replace(/\s*= [A-Z_]+$/, '')
    if (w.code === 'NAME_OF_OTHER_ITEM') return w.detail.split(', ').map((id) => { const other = c.findings.find((x) => x.ctq_id === id); return other ? text.item(other) : id }).join(t('sg.sep'))
    return w.detail.replace(/^R\d+: /, '')
  }
  // Accepted: the source stays visible for the next reader.
  if (c.reviews[f.ctq_id]) return <><Box sx={{ mt: 1 }}>{quote}{page}</Box>{manual()}</>
  if (item.result === 'AGREED' && !item.value) return <><Box component="section" aria-label={t('sg.ai.title')} sx={frame}>
    {head}
    <Typography variant="body2">{t('sg.ai.agreed')}</Typography>
    {source}
  </Box>{manual()}</>
  if (!item.value) return <><Box component="section" aria-label={t('sg.ai.title')} sx={frame}>
    {head}
    {item.result === 'AS_WRITTEN' ? <>
      <Typography sx={{ fontSize: '1.15rem', fontWeight: 700, overflowWrap: 'anywhere' }}>{item.said ?? '—'}</Typography>
      <Typography variant="body2" color="textSecondary">{item.page ? t('sg.page', { n: item.page }) : item.cell && `${t('sg.cell')} ${item.cell}`}</Typography>
      <Alert severity="warning" variant="outlined" sx={{ my: 1 }}>{t('sg.ai.asWritten')} {text.known(`sg.ai.no.${item.check}`, t('sg.ai.no.else'))}</Alert>
      {source}
      {quote}
      {page}
    </> : item.result === 'REJECTED' ? <>
      <Typography variant="body2">{t('sg.ai.blocked', { value: item.said ?? '—' })}</Typography>
      <Typography variant="body2" color="textSecondary">{text.known(`sg.ai.no.${item.check}`, t('sg.ai.no.else'))}</Typography>
      {source}
      {quote}
    </> : <Typography variant="body2" color="textSecondary">{t(item.result === 'NOT_STATED' ? 'sg.ai.none' : 'sg.ai.unclear')}</Typography>}
  </Box>{manual(item.result === 'AS_WRITTEN' ? 'CORRECT' : undefined, item.said ? { value: item.said, page: item.page, cell: item.cell, doubtful: item.result === 'REJECTED' } : undefined)}</>

  const value = aiValue(item.value), limit = limitText(f.requirement, f.comparator, f.unit)
  /** Every doubt is one question; without a doubt the person still confirms the value itself. */
  const questions = warnings.length > 0 ? warnings.map((w) => {
    if (w.code === 'UNIT_BY_MODEL') {
      // "words = unit": the AI chose the unit. "words = unit?": the system read another one and used that. "–": no unit.
      const [, word, unit, differs] = /^(.*) = (.+?)(\?)?$/.exec(w.detail) ?? ['', w.detail, '–', '']
      const hint = differs ? 'sg.ai.y.UNIT_BY_MODEL.differs' : unit === '–' ? 'sg.ai.y.UNIT_BY_MODEL.none' : 'sg.ai.y.UNIT_BY_MODEL'
      return { code: w.code, ask: t('sg.ai.w.UNIT_BY_MODEL', { value, word }), hint: t(hint, { word, unit }) }
    }
    return {
      code: w.code, ask: text.known(`sg.ai.w.${w.code}`, w.code, { item: text.item(f), value, word: (w.code === 'NAME_BY_MODEL' && item.name) || w.detail }),
      hint: `${text.known(`sg.ai.y.${w.code}`, '')}${said(w) && ` ${t('sg.ai.noticed', { text: said(w) })}`}`,
    }
  }) : [{ code: 'VALUE', ask: t('sg.ai.w.VALUE', { item: text.item(f), value }), hint: '' }]
  const comparing = !classify || basis === 'SUPPLIER_SPEC'
  const wrong = basis === 'NONE' || (comparing && questions.some((q) => answers[q.code] === 'no'))
  const right = comparing && questions.every((q) => answers[q.code] === 'yes')
  // Shown only now, so that a good result does not invite to skip the comparison with the document.
  const { outcome, reason: why } = item.preview ?? {}
  const partly = why === 'PARTIAL_OVERLAP', passes = outcome === 'PASS', known = passes || outcome === 'FAIL'
  const step = (key: string) => <Typography component="legend" variant="h4" sx={{ p: 0, mb: 0.5 }}>{t(key)}</Typography>
  const plain = { border: 0, p: 0, m: 0, mt: 2, minWidth: 0 }
  return <Box component="section" aria-label={t(title)} sx={frame}>
    {head}
    {byRules && !chosen && <Alert severity="info" variant="outlined" sx={{ mb: 1 }}>{t('sg.ai.rulesOnly')}</Alert>}
    <Typography variant="body2" color="textSecondary">{item.page ? t('sg.page', { n: item.page }) : `${t('sg.cell')} ${item.cell}`}</Typography>
    {source}
    {quote}
    {page}
    {classify && <Box component="fieldset" sx={plain}>
      {step('sg.ai.basis')}
      <Alert severity="info" variant="outlined" sx={{ my: 1 }}>{t(item.result === 'REFERENCE' ? 'sg.ai.basisReference' : item.may_be_spec ? 'sg.ai.basisOpen' : 'sg.ai.basisNoTolerance')}</Alert>
      <RadioGroup aria-label={t('sg.ai.basis')} value={basis ?? ''} onChange={(e) => setBasis(e.target.value as AiBasis | 'NONE')}>
        {options.map((o) => <FormControlLabel key={o} value={o} sx={{ alignItems: 'flex-start', m: 0, mt: 1 }} control={<Radio size="small" sx={{ p: 0, pr: 1 }} />}
          label={<Typography variant="body2" component="span" sx={{ fontWeight: 600 }}>{t(`sg.ai.basis.${o}`)}
            <Typography component="span" variant="caption" color="textSecondary" sx={{ display: 'block' }}>{t(`sg.ai.basisHint.${o}`)}</Typography></Typography>} />)}
      </RadioGroup>
    </Box>}
    {comparing && <Box component="fieldset" sx={plain}>
      {step(byRules ? 'sg.ai.readRules' : 'sg.ai.readRight')}
      {questions.map((q) => <Box key={q.code} sx={{ mt: 1 }}>
        <Typography variant="body2" sx={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{t('sg.ai.ask', { text: q.ask })}</Typography>
        {q.hint.trim() && <Typography variant="caption" color="textSecondary" component="p" sx={{ overflowWrap: 'anywhere' }}>{q.hint}</Typography>}
        <RadioGroup row aria-label={t('sg.ai.ask', { text: q.ask })} value={answers[q.code] ?? ''} onChange={(e) => setAnswers({ ...answers, [q.code]: e.target.value as 'yes' | 'no' })}>
          {(['yes', 'no'] as const).map((k) => <FormControlLabel key={k} value={k} control={<Radio size="small" />} label={<Typography variant="body2">{t(`sg.ai.answer.${k}`)}</Typography>} />)}
        </RadioGroup>
      </Box>)}
    </Box>}
    {wrong && manual('CORRECT', { value: item.value, page: item.page, cell: item.cell })}
    {!wrong && (right || asReference) && <Box component="form" aria-label={t('sg.ai.decide')} sx={{ mt: 2 }} onSubmit={(e) => {
      e.preventDefault()
      onAccept(reason.trim() || (passes ? t('sg.autoReason') : ''), asReference ? [] : warnings.map((w) => w.code), basis, chosen ? item.by! : null, partly && !asReference ? decision || null : null)
    }}>
      {!asReference && <Box component="fieldset" sx={{ ...plain, mt: 0 }}>
        {step('sg.ai.decide')}
        <Typography variant="body2">{t(`sg.ai.after.${partly ? 'PARTLY' : known ? outcome : 'ELSE'}`, { value, limit })}</Typography>
        {partly && <RadioGroup row aria-label={t('sg.ai.decide')} value={decision} onChange={(e) => setDecision(e.target.value as AiDecision)}>
          {(['MET', 'NOT_MET', 'ASK_SUPPLIER'] as const).map((d) => <FormControlLabel key={d} value={d} control={<Radio size="small" slotProps={{ input: { required: true } }} />} label={<Typography variant="body2">{t(`sg.act.${d}`)}</Typography>} />)}
        </RadioGroup>}
      </Box>}
      <TextField required={asReference || !passes} fullWidth multiline minRows={1} size="small" sx={{ mt: 1.5 }} label={t(!asReference && passes ? 'sg.note' : 'sg.reason')} value={reason} onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 500 } }} />
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center', mt: 1.5 }}>
        <Button type="submit" variant="contained" size="small" disabled={busy || (partly && !asReference && !decision)}>{t(asReference ? 'sg.ai.useReference' : partly ? 'sg.ai.record' : known ? `sg.ai.use.${outcome}` : 'sg.ai.use')}</Button>
        {error && <Typography role="alert" variant="body2" color="warning">{text.error(error)}</Typography>}
      </Stack>
    </Box>}
  </Box>
}
