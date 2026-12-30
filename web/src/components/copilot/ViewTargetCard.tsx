import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import CheckIcon from '@mui/icons-material/Check'
import OpenInBrowserIcon from '@mui/icons-material/OpenInBrowser'
import { Box, Button, Chip, Stack, Typography } from '@mui/material'
import type { ViewLink, ViewTarget } from '../../api/copilot'
import { useLabels } from '../../lib/labels'
import { useViewLabel, type CopilotNavigation } from './useCopilotNavigation'

/** The page of an answer: on screen (with the way back) or one click away, and the next products or plants. */
export default function ViewTargetCard({ target, latest, navigation, onOpen }: {
  target: ViewTarget; latest: boolean; navigation: CopilotNavigation; onOpen: (link: ViewLink) => void
}) {
  const { t } = useLabels()
  const label = useViewLabel()
  const shown = navigation.isHere(target)
  return (
    <Box data-testid="view-target" sx={{ mb: 1.25, p: 1.25, borderRadius: 1.5, border: 1, transition: 'border-color .2s, background-color .2s',
      borderColor: shown ? 'primary.main' : 'divider', bgcolor: 'action.hover' }}>
      {shown ? (
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
          <CheckIcon fontSize="small" color="primary" />
          <Box sx={{ flex: 1, minWidth: 0 }}>
            <Typography variant="caption" color="text.secondary" component="div">{t('web.copilot.view.on_screen')}</Typography>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>{label(target)}</Typography>
          </Box>
          {latest && navigation.back && <Button size="small" startIcon={<ArrowBackIcon />} onClick={navigation.goBack}
            sx={{ flexShrink: 0 }}>{t('web.copilot.view.back')}</Button>}
        </Stack>
      ) : (
        <Button fullWidth size="small" startIcon={<OpenInBrowserIcon />} onClick={() => onOpen(target)}
          sx={{ justifyContent: 'flex-start', textAlign: 'left' }}>{t('web.copilot.view.open', { view: label(target) })}</Button>
      )}
      {target.others.length > 0 && (
        <Stack direction="row" sx={{ mt: 1, flexWrap: 'wrap', gap: 0.75, alignItems: 'center' }}>
          <Typography variant="caption" color="text.secondary">{t('web.copilot.view.others')}</Typography>
          {target.others.map((link) => (
            <Chip key={link.name} size="small" label={link.name} onClick={() => onOpen(link)}
              color={navigation.isHere(link) ? 'primary' : 'default'} variant="outlined" />
          ))}
        </Stack>
      )}
    </Box>
  )
}
