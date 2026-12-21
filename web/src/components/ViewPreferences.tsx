import TuneIcon from '@mui/icons-material/Tune'
import { Box, Button, Checkbox, FormControlLabel, Menu, Stack, Typography } from '@mui/material'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { ViewSection } from '../lib/viewPreferences'

export function CustomizeView({ sections, values, onChange, onReset }: {
  sections: readonly ViewSection[]; values: Record<string, boolean>; onChange: (id: string, visible: boolean) => void; onReset: () => void
}) {
  const { t } = useTranslation()
  const [anchor, setAnchor] = useState<HTMLElement | null>(null)
  return <>
    <Button size="small" variant="outlined" startIcon={<TuneIcon />} onClick={(event) => setAnchor(event.currentTarget)}
      aria-haspopup="menu" aria-expanded={Boolean(anchor)}>{t('web.ia.customize')}</Button>
    <Menu anchorEl={anchor} open={Boolean(anchor)} onClose={() => setAnchor(null)} keepMounted
      slotProps={{ paper: { sx: { p: 1.5, width: 290, maxWidth: 'calc(100vw - 32px)' } } }}>
      <Typography variant="body2" sx={{ px: 1, mb: 0.5, fontWeight: 650 }}>{t('web.ia.optional_sections')}</Typography>
      <Stack>{sections.map((section) => <FormControlLabel key={section.id}
        control={<Checkbox size="small" checked={values[section.id] ?? section.defaultVisible}
          onChange={(_, checked) => onChange(section.id, checked)} />}
        label={t(section.label)} sx={{ mx: 0, '& .MuiFormControlLabel-label': { fontSize: '.86rem' } }} />)}</Stack>
      <Button size="small" onClick={onReset} sx={{ mt: 1 }}>{t('web.ia.reset_view')}</Button>
    </Menu>
  </>
}

/** Overview keeps the available choices visible, so selecting a chart never requires a second expansion. */
export function InlineCustomizeView({ sections, values, onChange, onReset }: {
  sections: readonly ViewSection[]; values: Record<string, boolean>; onChange: (id: string, visible: boolean) => void; onReset: () => void
}) {
  const { t } = useTranslation()
  return <Box component="fieldset" sx={{ border: 1, borderColor: 'divider', px: { xs: 1.5, sm: 2 }, pb: 1.5, mb: 2.5, minWidth: 0 }}>
    <Typography component="legend" variant="body2" sx={{ px: 0.75, fontWeight: 650 }}>{t('web.ia.customize')}</Typography>
    <Stack direction="row" sx={{ flexWrap: 'wrap', columnGap: { xs: 1, md: 2 }, rowGap: 0.25 }}>
      {sections.map((section) => <FormControlLabel key={section.id}
        control={<Checkbox size="small" checked={values[section.id] ?? section.defaultVisible}
          onChange={(_, checked) => onChange(section.id, checked)} />}
        label={t(section.label)} sx={{ mx: 0, minWidth: { xs: '100%', sm: '46%', lg: '30%' },
          '& .MuiFormControlLabel-label': { fontSize: '.82rem' } }} />)}
    </Stack>
    <Button size="small" onClick={onReset}>{t('web.ia.reset_view')}</Button>
  </Box>
}
