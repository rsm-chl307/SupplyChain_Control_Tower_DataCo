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
            <Box component="pre" sx={{ m: 0, whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 14 }}>{group.lines.join('\n')}</Box>
          </Box>
        )
      })}
    </>
  )
}

/** One verified AI answer (Streamlit `_render_tool_answer` and `_render_structured_answer`). */
export default function AnswerView({ answer }: { answer: Answer }) {
  const { t } = useLabels()
  const text = answer.parts.map((p) => (p.type === 'INSIGHT' ? `${t('web.copilot.ai_interpretation_tag')} ${p.text}` : p.text)).join(' ')
  return (
    <Box>
      <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 0.5 }}>{t('web.copilot.ai_tool_answer')}</Typography>
      {answer.notes.map((note) => <Caption key={note}>{t(`web.copilot.${note}`)}</Caption>)}
      {answer.status_note && <Caption>{t(`web.copilot.${answer.status_note}`)}</Caption>}
      {answer.structured ? (
        <>
          {text && <Typography sx={{ mb: 1, whiteSpace: 'pre-wrap' }}>{text}</Typography>}
          {answer.recommendations.length > 0 && (
            <Typography sx={{ mb: 1 }}><b>{t('web.copilot.ai_recommendations')}:</b> {answer.recommendations.join(' · ')}</Typography>
          )}
          <Caption>{t('web.copilot.ai_legend')}</Caption>
        </>
      ) : <Typography sx={{ mb: 1, whiteSpace: 'pre-wrap' }}>{answer.summary}</Typography>}
      {answer.whatif.map((w, i) => (
        <Caption key={i}>
          {t('web.copilot.ai_whatif_inputs')}: {t('web.copilot.whatif_plant')} {w.plant} · {t('web.copilot.whatif_demand')} ×{w.demand} · {t('web.copilot.whatif_capacity')} ×{w.capacity}
        </Caption>
      ))}
      {answer.has_data ? (
        <>
          {answer.fact_count > 0 && <Typography variant="body2" sx={{ color: 'success.main', mb: 0.5 }}>{t('web.copilot.ai_all_checked')}</Typography>}
          <Accordion disableGutters variant="outlined" sx={{ mb: 1 }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <SourceIcon fontSize="small" sx={{ mr: 1 }} />{t('web.copilot.ai_sources')} ({answer.fact_count})
            </AccordionSummary>
            <AccordionDetails>
              <SourceGroups groups={answer.sources} />
              {answer.derivations.length > 0 && (
                <>
                  <Caption>{t('web.copilot.ai_checked_calcs')}</Caption>
                  <Box component="pre" sx={{ m: 0, mb: 1, whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: 14 }}>{answer.derivations.join('\n')}</Box>
                </>
              )}
              <Typography variant="caption" color="text.secondary">{t('web.copilot.ai_source_details')}: {answer.technical.join(' | ')}</Typography>
            </AccordionDetails>
          </Accordion>
        </>
      ) : <Caption>{t('web.copilot.ai_tool_no_data')}</Caption>}
      <Caption>{t('web.copilot.ai_tool_labels')}</Caption>
      <Caption>{t('web.copilot.ai_may_err')}</Caption>
    </Box>
  )
}
