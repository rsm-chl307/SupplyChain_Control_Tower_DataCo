import { Alert, Box, ButtonBase, LinearProgress, Typography } from '@mui/material'
import type { Shown, SpecText } from './format'
import OutcomeLabel from './OutcomeLabel'

/** Three of the shipped SYNTHETIC samples. Each short one ends differently; the long ones leave items to the AI. */
const DEMOS: Record<'rules' | 'ai', [id: string, ends: Shown][]> = {
  rules: [['frame-quality-spec', 'PASS'], ['junction-box-data-sheet', 'FAIL'], ['glass-quality-spec', 'NEEDS_REVIEW']],
  ai: [['glass-standard', 'AI_READ'], ['frame-standard', 'AI_READ'], ['junction-box-standard', 'AI_READ']],
}

/** One click from the start page to the results of a sample document. */
export default function Demos({ method, blank, text, busy, error, onTry }: {
  method: 'rules' | 'ai'; blank: boolean; text: SpecText; busy: boolean; error: string | null; onTry: (id: string) => void
}) {
  const { t } = text
  return <Box component="section" aria-label={t('sg.demo.title')} sx={{ mb: 3 }}>
    <Typography variant="h3" component="h2">{t('sg.demo.title')}</Typography>
    <Typography variant="body2" color="textSecondary" sx={{ mt: 0.5, mb: 1.5 }}>{t(`sg.demo.p.${method}`)}{blank && ` ${t('sg.demo.blank')}`}</Typography>
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0,1fr)', sm: 'repeat(3, minmax(0,1fr))' }, gap: 1.5 }}>
      {DEMOS[method].map(([id, ends]) => <ButtonBase key={id} disabled={busy} onClick={() => onTry(id)}
        sx={{ p: 2, display: 'flex', flexDirection: 'column', alignItems: 'flex-start', justifyContent: 'flex-start', gap: 0.75, textAlign: 'left', borderRadius: 1, border: 1, borderColor: 'divider', bgcolor: 'background.paper',
          '&:hover, &.Mui-focusVisible': { borderColor: 'primary.main' }, '&.Mui-disabled': { opacity: 0.6 } }}>
        <Typography component="span" sx={{ fontWeight: 650 }}>{t(`sg.demo.${id}`)}</Typography>
        <Typography component="span" variant="body2" color="textSecondary">{t(`sg.demo.${id}.p`)}</Typography>
        <Typography component="span" variant="body2"><OutcomeLabel outcome={ends} text={t(`sg.demo.${id}.ends`)} /></Typography>
        <Typography component="span" variant="body2" color="primary.main" sx={{ mt: 'auto', pt: 0.5, fontWeight: 600 }}>{t('sg.demo.open')}</Typography>
      </ButtonBase>)}
    </Box>
    {busy && <LinearProgress sx={{ mt: 1.5 }} aria-label={t('sg.demo.busy')} />}
    {error && <Alert severity="warning" role="alert" sx={{ mt: 1.5 }}>{text.error(error)}</Alert>}
  </Box>
}
