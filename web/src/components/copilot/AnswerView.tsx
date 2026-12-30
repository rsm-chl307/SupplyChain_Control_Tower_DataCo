import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import SourceIcon from '@mui/icons-material/Source'
import { Accordion, AccordionDetails, AccordionSummary, Box, Typography } from '@mui/material'
import type { Answer, SourceGroup } from '../../api/copilot'
import { useLabels } from '../../lib/labels'

const Caption = ({ children }: { children: React.ReactNode }) => (
  <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{children}</Typography>
)

/** Cited numbers by Brief section (Streamlit `_render_sources`); plain text, never markdown. */
export function SourceGroups({ groups }: { groups: SourceGroup[] }) {
  const { t } = useLabels()
  const has = (key: string) => t(key) !== key
  return (
    <>
      {groups.map((group, i) => {
        const key = `web.copilot.sec_${group.section}`
        return (
          <Box key={i} sx={{ mb: 1 }}>
            <Typography variant="subtitle2">{has(key) ? t(key) : group.section || t('web.copilot.ai_tool_facts')}</Typography>
            <Box component="pre" sx={{ m: 0, whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 13, lineHeight: 1.6 }}>{group.lines.join('\n')}</Box>
          </Box>
        )
      })}
    </>
  )
}

/** One verified AI answer (Streamlit `_render_tool_answer` and `_render_structured_answer`). */
export default function AnswerView({ answer }: { answer: Answer }) {
  const { t } = useLabels()
  return (
    <Box>
      {answer.notes.map((note) => <Caption key={note}>{t(`web.copilot.${note}`)}</Caption>)}
      {answer.status_note && <Caption>{t(`web.copilot.${answer.status_note}`)}</Caption>}
      {answer.structured ? (
        <>
          {answer.parts.map((part, i) => part.type === 'INSIGHT' ? (
            // The view of the AI looks different from the checked facts.
            <Box key={i} title={t('web.copilot.ai_legend')} sx={{ borderLeft: 3, borderColor: 'divider', pl: 1.25, mb: 1 }}>
              <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.65 }}>
                {t('web.copilot.ai_interpretation_tag')} {part.text}
              </Typography>
            </Box>
          ) : <Typography key={i} variant="body2" sx={{ mb: 1, whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>{part.text}</Typography>)}
          {answer.recommendations.length > 0 && (
            <Box sx={{ mb: 1 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{t('web.copilot.ai_recommendations')}</Typography>
              <Box component="ul" sx={{ my: 0.25, pl: 2.5 }}>
                {answer.recommendations.map((text) => <li key={text}><Typography variant="body2" sx={{ lineHeight: 1.65 }}>{text}</Typography></li>)}
              </Box>
            </Box>
          )}
        </>
      ) : <Typography variant="body2" sx={{ mb: 1, whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>{answer.summary}</Typography>}
      {answer.whatif.map((w, i) => (
        <Caption key={i}>
          {t('web.copilot.ai_whatif_inputs')}: {t('web.copilot.whatif_plant')} {w.plant} · {t('web.copilot.whatif_demand')} ×{w.demand} · {t('web.copilot.whatif_capacity')} ×{w.capacity}
        </Caption>
      ))}
      {answer.has_data ? (
        <>
          {answer.fact_count > 0 && <Typography variant="caption" component="div" sx={{ color: 'success.main', mb: 0.5 }}>{t('web.copilot.ai_all_checked')}</Typography>}
          <Accordion disableGutters elevation={0} variant="outlined" sx={{ borderRadius: 1, '&:before': { display: 'none' } }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon fontSize="small" />} sx={{ minHeight: 36, px: 1.25, '& .MuiAccordionSummary-content': { my: 0.5 } }}>
              <SourceIcon fontSize="small" sx={{ mr: 1 }} /><Typography variant="body2">{t('web.copilot.ai_sources')} ({answer.fact_count})</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <SourceGroups groups={answer.sources} />
              {answer.derivations.length > 0 && (
                <>
                  <Caption>{t('web.copilot.ai_checked_calcs')}</Caption>
                  <Box component="pre" sx={{ m: 0, mb: 1, whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 13, lineHeight: 1.6 }}>{answer.derivations.join('\n')}</Box>
                </>
              )}
              <Typography variant="caption" color="text.secondary" sx={{ overflowWrap: 'anywhere' }}>{t('web.copilot.ai_source_details')}: {answer.technical.join(' | ')}</Typography>
            </AccordionDetails>
          </Accordion>
        </>
      ) : <Caption>{t('web.copilot.ai_tool_no_data')}</Caption>}
    </Box>
  )
}
