import CloseIcon from '@mui/icons-material/Close'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import TourIcon from '@mui/icons-material/Tour'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Drawer, List, ListItemButton, ListItemText, Skeleton, Stack, Typography,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { Markdown } from '../lib/markdown'
import { TOUR_KEY, TOUR_EVENT, TOUR_OPEN_KEY } from './overview/tour'

interface GuideSection { id: string; title: string; introduction: string; subsections: { title: string; markdown: string }[] }

/** In-app user guide (Streamlit _render_user_guide): nine chapters from the guide Markdown, read-only. */
export default function GuideDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const locale = i18n.language === 'en' ? 'en' : 'zh-TW'
  const guide = useQuery({
    queryKey: ['guide', locale], enabled: open, staleTime: Infinity,
    queryFn: () => api.get<{ sections: GuideSection[] }>(`/api/guide?locale=${locale}`),
  })
  const [active, setActive] = useState('system_overview')
  const sections = guide.data?.sections ?? []
  const section = sections.find((s) => s.id === active) ?? sections[0]

  return (
    <Drawer anchor="right" open={open} onClose={onClose} slotProps={{ paper: { sx: { width: { xs: '100%', md: 920 } } } }}>
      <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', px: 3, pt: 2 }}>
        <Box>
          <Typography variant="h2" component="h2">{t('guide.title')}</Typography>
          <Typography variant="body2" color="text.secondary">{t('guide.introduction')}</Typography>
        </Box>
        <Button startIcon={<CloseIcon />} onClick={onClose}>{t('guide.close')}</Button>
      </Stack>
      {guide.isError && <Alert severity="error" sx={{ m: 3 }}>{t('guide.content_error')}</Alert>}
      {!guide.data && !guide.isError && <Skeleton variant="rounded" height={400} sx={{ m: 3 }} />}
      {section && (
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={3} sx={{ p: 3, minHeight: 0 }}>
          <Box component="nav" aria-label={t('guide.toc')} sx={{ width: { md: 240 }, flex: 'none' }}>
            <Typography variant="h4" component="h3" sx={{ mb: 1 }}>{t('guide.toc')}</Typography>
            <List dense disablePadding>
              {sections.map((s, index) => (
                <ListItemButton key={s.id} selected={s.id === section.id} onClick={() => setActive(s.id)}>
                  <ListItemText primary={`${String(index + 1).padStart(2, '0')}. ${s.title}`} />
                </ListItemButton>
              ))}
            </List>
            <Button size="small" startIcon={<TourIcon />} sx={{ mt: 1 }} onClick={() => {
              sessionStorage.removeItem(TOUR_KEY)
              sessionStorage.setItem(TOUR_OPEN_KEY, '1')
              window.dispatchEvent(new Event(TOUR_EVENT))
              onClose()
              navigate('/overview')
            }}>{t('tour.reopen')}</Button>
          </Box>
          <Box sx={{ flex: 1, minWidth: 0 }} data-testid="guide-section">
            <Typography variant="h3" component="h3" sx={{ mb: 1 }}>{section.title}</Typography>
            <Markdown text={section.introduction} />
            {section.subsections.map((sub) => (
              <Accordion key={sub.title} disableGutters variant="outlined" sx={{ mt: 1 }}>
                <AccordionSummary expandIcon={<ExpandMoreIcon />}><Typography sx={{ fontWeight: 600 }}>{sub.title}</Typography></AccordionSummary>
                <AccordionDetails><Markdown text={sub.markdown} /></AccordionDetails>
              </Accordion>
            ))}
          </Box>
        </Stack>
      )}
    </Drawer>
  )
}
