import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import { Alert, Button, Checkbox, FormControlLabel, LinearProgress, Paper, Stack, Typography } from '@mui/material'
import { useState } from 'react'
import type { AiPlan, AiStatus, SpecCase } from '../../api/specguard'
import type { SpecText } from './format'

/** What the AI may do for this document: how many items, the maximum cost, and what came back. */
export default function AiRun({ c, ai, plan, text, busy, error, onRun }: {
  c: SpecCase
  ai: AiStatus; plan?: AiPlan; text: SpecText; busy: boolean; error: string | null; onRun: (consent: boolean, again: boolean) => void
}) {
  const { t } = text
  const [consent, setConsent] = useState(false)
  if (!ai.unlocked) return <Alert severity="info" variant="outlined" sx={{ mb: 2 }}>{t('sg.ai.unlockFirst')}</Alert>
  const problem = error && <Typography role="alert" variant="body2" color="warning" sx={{ mt: 1 }}>{text.error(error)}</Typography>
  if (!plan) return problem || <LinearProgress sx={{ mb: 2 }} aria-label={t('sg.loading')} />
  if (plan.not_sent) return <Alert severity="info" variant="outlined" sx={{ mb: 2 }}>{text.known(`sg.ai.notSent.${plan.not_sent}`, t('sg.ai.notSent.else'))}</Alert>
  const result = plan.result, count = (...kinds: string[]) => result?.items.filter((i) => kinds.includes(i.result)).length ?? 0
  if (!result && plan.open_items === 0) return <Alert severity="success" variant="outlined" sx={{ mb: 2 }}>{t('sg.ai.nothing')}</Alert>
  const all = (result?.design ?? ai.design) === 'fields' // the AI reads every item, not only the open ones
  const stored = plan.calls === 0 || (!ai.available && Boolean(plan.stored_sample))
  const mustAgree = Boolean(plan.consent_required) && !stored && ai.available
  // The service asks for it: the box stays, whatever the page knew before.
  const asked = error === 'ai_consent_required', again = result ? result.again : null
  const box = (result ? again?.consent_required || (again && asked) : mustAgree || asked) && <FormControlLabel sx={{ alignItems: 'flex-start', m: 0, mt: 1.5 }} control={<Checkbox size="small" checked={consent} disabled={busy} onChange={(e) => setConsent(e.target.checked)} sx={{ p: 0, pr: 1 }} />}
    label={<Typography variant="body2">{t('sg.ai.consent')}</Typography>} />
  // What the rules decided alone, and what is decided with the accepted suggestions.
  const decided = c.findings.filter((f) => f.outcome === 'PASS' || f.outcome === 'FAIL')
  const byAi = decided.filter((f) => c.reviews[f.ctq_id]?.origin).length
  return <Paper component="section" aria-label={t('sg.ai.section')} sx={{ p: 2, mb: 2 }}>
    <Stack direction="row" sx={{ gap: 1.5, alignItems: 'center', flexWrap: 'wrap' }}>
      <SmartToyOutlinedIcon color="primary" aria-hidden />
      <Stack sx={{ flex: 1, minWidth: 220 }}>
        <Typography sx={{ fontWeight: 650 }}>{t(all ? 'sg.ai.openAll' : 'sg.ai.openCombined', { n: c.open_items.length, m: plan.open_items })}</Typography>
        {result && <Typography variant="body2">{t(all ? 'sg.ai.summaryAll' : 'sg.ai.summary', { found: count('FILLED', 'WARNED', 'CHECKED', 'BASIS_OPEN', 'REFERENCE'), agreed: count('AGREED'), two: count('TWO_VALUES'), blocked: count('REJECTED'), none: count('NOT_STATED', 'UNCLEAR') })}{count('AS_WRITTEN') > 0 && t('sg.ai.summaryText', { n: count('AS_WRITTEN') })}</Typography>}
        <Typography variant="body2" color="textSecondary">{result
          ? `${t('sg.ai.next')}${count('BASIS_OPEN', 'REFERENCE') ? t('sg.ai.toClassify', { n: count('BASIS_OPEN', 'REFERENCE') }) : ''} ${result.usd > 0 ? t('sg.ai.paid', { usd: result.usd.toFixed(4) }) : t('sg.ai.free')}`
          : stored ? t('sg.ai.freeRun') : ai.available ? t('sg.ai.costs', { usd: plan.max_usd.toFixed(4), model: ai.model }) : t('sg.ai.noReply')}</Typography>
      </Stack>
      {!result && <Button variant="contained" size="small" disabled={busy || plan.refused || (!stored && !ai.available) || (Boolean(box) && !consent)} onClick={() => onRun(consent, false)}>{t(busy ? 'sg.ai.running' : 'sg.ai.run')}</Button>}
      {again && <Button variant="outlined" size="small" disabled={busy || !ai.available || (Boolean(box) && !consent)} onClick={() => onRun(consent, true)}>{t(busy ? 'sg.ai.running' : 'sg.ai.again')}</Button>}
    </Stack>
    {box}
    {!result && box && !consent && <Typography variant="caption" color="textSecondary" component="p" sx={{ mt: 0.5 }}>{t('sg.ai.consentFirst')}</Typography>}
    {again && <Typography variant="caption" color="textSecondary" component="p" sx={{ mt: 1 }}>{(result!.runs ?? 1) > 1 && t('sg.ai.runs', { n: result!.runs! })}{t('sg.ai.againHint', { usd: again.max_usd.toFixed(4) })}</Typography>}
    {result?.stored_because && <Alert severity="warning" variant="outlined" sx={{ mt: 1.5 }}>{t(result.stored_because === 'BUDGET_EXCEEDED' ? 'sg.ai.storedBudget' : 'sg.ai.storedElse')}</Alert>}
    {byAi > 0 && !all && <Typography variant="body2" sx={{ mt: 1.5 }}>{t('sg.ai.compare', { rules: decided.length - byAi, both: decided.length, all: c.findings.length })}</Typography>}
    {busy && <LinearProgress sx={{ mt: 1.5 }} />}
    {problem}
  </Paper>
}
