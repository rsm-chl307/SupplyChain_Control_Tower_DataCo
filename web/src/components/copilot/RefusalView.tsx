import SubdirectoryArrowRightIcon from '@mui/icons-material/SubdirectoryArrowRight'
import { Alert, Box, Button, Typography } from '@mui/material'
import type { ChatEntry } from '../../api/copilot'
import { useLabels } from '../../lib/labels'
import { SourceGroups } from './AnswerView'

/** A refused question: the cause, what to change, the checked plan numbers and narrower questions (A+B+C). */
export default function RefusalView({ entry, latest, onSuggest }: { entry: ChatEntry; latest: boolean; onSuggest: (text: string) => void }) {
  const { t } = useLabels()
  const details = entry.refusal
  return (
    <Box>
      <Alert severity="error" sx={{ mb: 1 }}>{entry.error}</Alert>
      {details && (
        <>
          {details.context.map((line) => <Typography key={line} variant="body2" color="text.secondary">{line}</Typography>)}
          {details.tips.length > 0 && (
            <Box sx={{ mb: 1 }}>
              <Typography variant="subtitle2">{t('web.copilot.ai_try_tips')}</Typography>
              <Box component="ul" sx={{ my: 0, pl: 3 }}>{details.tips.map((tip) => <li key={tip}><Typography variant="body2">{tip}</Typography></li>)}</Box>
            </Box>
          )}
          {details.fact_groups.length > 0 && (
            <Box sx={{ mb: 1 }}>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{t('web.copilot.ai_refusal_facts')}</Typography>
              <SourceGroups groups={details.fact_groups} />
            </Box>
          )}
          {latest && details.suggestions.length > 0 && (
            <Box sx={{ mb: 1 }}>
              <Typography variant="body2" color="text.secondary">{t('web.copilot.ai_refusal_suggest')}</Typography>
              {details.suggestions.map((text) => (
                <Button key={text} size="small" startIcon={<SubdirectoryArrowRightIcon />} onClick={() => onSuggest(text)}
                  sx={{ display: 'flex', textAlign: 'left', textTransform: 'none' }}>{text}</Button>
              ))}
            </Box>
          )}
          {details.ref && <Typography variant="caption" color="text.secondary">{t('web.copilot.ai_error_code', { ref: details.ref })}</Typography>}
        </>
      )}
    </Box>
  )
}
