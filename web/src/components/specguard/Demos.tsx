import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded'
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutlined'
import { Alert, Box, ButtonBase, LinearProgress, Paper, Stack, Typography } from '@mui/material'
import type { Shown, SpecText } from './format'
import OutcomeLabel from './OutcomeLabel'

/** Three of the shipped SYNTHETIC samples. Each short one ends differently; the long ones leave items to the AI. */
const DEMOS: Record<'rules' | 'ai', [id: string, ends: Shown][]> = {
  rules: [['frame-quality-spec', 'PASS'], ['junction-box-data-sheet', 'FAIL'], ['glass-quality-spec', 'NEEDS_REVIEW']],
  ai: [['glass-standard', 'AI_READ'], ['frame-standard', 'AI_READ'], ['junction-box-standard', 'AI_READ']],
}

/** One click from the start page to the results of an example document. Beside the page; on a phone above it. */
export default function Demos({ method, blank, text, busy, error, onTry }: {
  method: 'rules' | 'ai'; blank: boolean; text: SpecText; busy: boolean; error: string | null; onTry: (id: string) => void
}) {
  const { t } = text
  return <Paper component="section" aria-label={t('sg.demo.title')} sx={{ p: 2, border: 1, borderColor: 'primary.main', gridColumn: { lg: 2 }, order: { xs: -1, lg: 0 }, minWidth: 0 }}>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 1 }}>
      <PlayCircleOutlineIcon color="primary" aria-hidden />
      <Typography variant="h3" component="h2">{t('sg.demo.title')}</Typography>
    </Stack>
    <Typography variant="body2" color="textSecondary" sx={{ mt: 0.5, mb: 1.5 }}>{t(`sg.demo.p.${method}`)}{blank && ` ${t('sg.demo.blank')}`}</Typography>
    <Stack spacing={1}>
      {DEMOS[method].map(([id, ends]) => <ButtonBase key={id} disabled={busy} onClick={() => onTry(id)}
        sx={{ px: 1.5, py: 1, display: 'flex', justifyContent: 'space-between', gap: 1, textAlign: 'left', borderRadius: 1, border: 1, borderColor: 'divider',
          '&:hover, &.Mui-focusVisible': { borderColor: 'primary.main' }, '&.Mui-disabled': { opacity: 0.6 } }}>
        <Box component="span" sx={{ minWidth: 0 }}>
          <Typography component="span" sx={{ display: 'block', fontWeight: 650 }}>{t(`sg.demo.${id}`)}</Typography>
          <Typography component="span" variant="body2" color="textSecondary"><OutcomeLabel outcome={ends} text={t(`sg.demo.${id}.ends`)} /></Typography>
        </Box>
        <ArrowForwardRoundedIcon color="primary" fontSize="small" aria-hidden />
      </ButtonBase>)}
    </Stack>
    {busy && <LinearProgress sx={{ mt: 1.5 }} aria-label={t('sg.demo.busy')} />}
    {error && <Alert severity="warning" role="alert" sx={{ mt: 1.5 }}>{text.error(error)}</Alert>}
  </Paper>
}
