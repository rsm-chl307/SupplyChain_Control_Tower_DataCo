import EditIcon from '@mui/icons-material/EditOutlined'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import SubdirectoryArrowRightIcon from '@mui/icons-material/SubdirectoryArrowRight'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, AlertTitle, Box, Button, Chip, Stack, Tooltip, Typography,
} from '@mui/material'
import type { ChatEntry, QuestionReading, Refusal } from '../../api/copilot'
import { useLabels } from '../../lib/labels'
import { SourceGroups } from './AnswerView'

type Labels = ReturnType<typeof useLabels>

/** O2: the reason with the user's own words and the metrics the AI cited. */
function specificText(details: Refusal, { t, metric, scenario }: Labels): string | null {
  const s = details.specific
  if (!s) return null
  const cited = (s.cited ?? []).map((field) => metric(field)).join('、')
  const asked = s.asked ? t(`web.copilot.refusal.metric.${s.asked}`) : ''
  const horizon = details.reading?.horizon
  switch (s.type) {
    case 'metric': return t(cited ? 'web.copilot.refusal.specific.metric' : 'web.copilot.refusal.specific.metric_only', { asked, cited })
    case 'level': return t('web.copilot.refusal.specific.level', { level: t(`web.copilot.refusal.level.${s.asked}`) })
    case 'scenario': return t('web.copilot.refusal.specific.scenario', { scenario: scenario(s.asked ?? details.reading?.scenario ?? '') })
    case 'future': return s.term && horizon ? t('web.copilot.refusal.specific.future', { term: s.term, start: horizon[0], end: horizon[1] })
      : t('web.copilot.refusal.specific.future_plain')
    case 'unavailable': return t('web.copilot.refusal.specific.unavailable', { term: s.term })
    case 'numbers': return t('web.copilot.refusal.specific.numbers', { cited })
    default: return null
  }
}

/** O3: what the engine's parser read from the question, with the part the check found wrong marked. */
function Reading({ reading }: { reading: QuestionReading }) {
  const { t, scenario } = useLabels()
  const horizon = reading.horizon
  const parts: [QuestionReading['mismatch'], string][] = [
    ['metric', t(`web.copilot.refusal.metric.${reading.metric}`)],
    ['scenario', scenario(reading.scenario)],
    ['level', t(`web.copilot.refusal.level.${reading.level}`)],
    ['period', reading.period === 'FUTURE' ? t('web.copilot.refusal.period.FUTURE')
      : horizon ? t('web.copilot.refusal.period.HORIZON', { start: horizon[0], end: horizon[1] }) : t('web.copilot.refusal.period.HORIZON_plain')],
  ]
  return (
    <Stack direction="row" sx={{ flexWrap: 'wrap', alignItems: 'center', gap: 0.75, mb: 1 }} data-testid="refusal-reading">
      <Typography variant="body2" color="text.secondary">{t('web.copilot.refusal.reading')}</Typography>
      {parts.map(([part, value]) => {
        const chip = (
          <Chip key={part} size="small" variant={reading.mismatch === part ? 'filled' : 'outlined'}
            color={reading.mismatch === part ? 'warning' : 'default'} label={`${t(`web.copilot.refusal.part.${part}`)}＝${value}`}
            data-mismatch={reading.mismatch === part ? 'true' : undefined} />
        )
        return reading.mismatch === part ? <Tooltip key={part} title={t('web.copilot.refusal.mismatch')}>{chip}</Tooltip> : chip
      })}
    </Stack>
  )
}

/** O7: the question with the problem words marked. */
function MarkedQuestion({ question, mark }: { question: string; mark: string }) {
  const at = question.toLowerCase().indexOf(mark.toLowerCase())
  if (at < 0) return <>{question}</>
  return <>{question.slice(0, at)}<Box component="mark" sx={{ bgcolor: 'warning.light', px: 0.25, borderRadius: 0.5 }}>{question.slice(at, at + mark.length)}</Box>{question.slice(at + mark.length)}</>
}

/** A refused question (Owner decisions 2026-12-15 A+B+C and 2026-12-16 O1, O2, O3, O6, O7). */
export default function RefusalView({ entry, latest, onSuggest, onEdit }: {
  entry: ChatEntry; latest: boolean; onSuggest: (text: string) => void; onEdit?: (question: string) => void
}) {
  const labels = useLabels()
  const { t } = labels
  const details = entry.refusal
  const cause = details?.cause
  const specific = details ? specificText(details, labels) : null
  return (
    <Box data-testid="refusal">
      {cause ? (
        <Alert severity={cause === 'ai_error' ? 'warning' : 'info'} sx={{ mb: 1 }} data-cause={cause}>
          <AlertTitle>{t(`web.copilot.refusal.${cause}.title`)}</AlertTitle>
          <Typography variant="body2" sx={{ mb: 0.5 }}>{specific ?? entry.error}</Typography>
          <Typography variant="body2">{t(`web.copilot.refusal.${cause}.body`)}{details?.retried && cause === 'ai_error' ? `${labels.zh ? '' : ' '}${t('web.copilot.ai_retried')}` : ''}</Typography>
        </Alert>
      ) : <Alert severity="error" sx={{ mb: 1 }}>{entry.error}</Alert>}
      {details && (
        <>
          {details.reading && <Reading reading={details.reading} />}
          {/* The future-period sentence already names the planning period. */}
          {details.specific?.type !== 'future' && details.context.map((line) => <Typography key={line} variant="body2" color="text.secondary">{line}</Typography>)}
          {latest && onEdit && cause && (
            <Box sx={{ mb: 1 }}>
              {details.highlight && <>
                <Typography variant="body2" color="text.secondary">{t('web.copilot.refusal.your_question')}</Typography>
                <Typography variant="body2" sx={{ mb: 0.5 }} data-testid="refusal-question"><MarkedQuestion question={entry.question} mark={details.highlight} /></Typography>
              </>}
              <Button size="small" variant="outlined" startIcon={<EditIcon />} onClick={() => onEdit(entry.question)}>{t('web.copilot.refusal.edit')}</Button>
            </Box>
          )}
          {details.tips.length > 0 && (
            <Box sx={{ mb: 1 }}>
              <Typography variant="subtitle2">{t('web.copilot.ai_try_tips')}</Typography>
              <Box component="ul" sx={{ my: 0, pl: 3 }}>{details.tips.map((tip) => <li key={tip}><Typography variant="body2">{tip}</Typography></li>)}</Box>
            </Box>
          )}
          {latest && details.suggestions.length > 0 && (
            <Box sx={{ mb: 1 }}>
              <Typography variant="body2" color="text.secondary">{t(cause ? 'web.copilot.refusal.answerable' : 'web.copilot.ai_refusal_suggest')}</Typography>
              {details.suggestions.map((text) => (
                <Button key={text} size="small" startIcon={<SubdirectoryArrowRightIcon />} onClick={() => onSuggest(text)}
                  sx={{ display: 'flex', textAlign: 'left', textTransform: 'none' }}>{text}</Button>
              ))}
            </Box>
          )}
          {cause && (details.fact_groups.length > 0 || details.ref) ? (
            <Accordion disableGutters variant="outlined" sx={{ mt: 1 }}>
              <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography variant="body2">{t('web.copilot.refusal.technical')}</Typography></AccordionSummary>
              <AccordionDetails>
                {details.fact_groups.length > 0 && <>
                  <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{t('web.copilot.ai_refusal_facts')}</Typography>
                  <SourceGroups groups={details.fact_groups} />
                </>}
                {details.ref && <Typography variant="caption" color="text.secondary">{t('web.copilot.ai_error_code', { ref: details.ref })}</Typography>}
              </AccordionDetails>
            </Accordion>
          ) : (
            <>
              {details.fact_groups.length > 0 && (
                <Box sx={{ mb: 1 }}>
                  <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{t('web.copilot.ai_refusal_facts')}</Typography>
                  <SourceGroups groups={details.fact_groups} />
                </Box>
              )}
              {details.ref && <Typography variant="caption" color="text.secondary">{t('web.copilot.ai_error_code', { ref: details.ref })}</Typography>}
            </>
          )}
        </>
      )}
    </Box>
  )
}
