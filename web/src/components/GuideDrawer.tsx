import CloseIcon from '@mui/icons-material/Close'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import TourIcon from '@mui/icons-material/Tour'
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, Drawer, List, ListItemButton, ListItemText, Skeleton, Stack, Typography,
} from '@mui/material'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { Markdown } from '../lib/markdown'

interface GuideSection { id: string; title: string; introduction: string; subsections: { title: string; markdown: string }[] }

/** The same guide content is available as a page and as a quick-access drawer. */
export function GuideContent({ onClose, standalone = false }: { onClose?: () => void; standalone?: boolean }) {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const locale = i18n.language === 'en' ? 'en' : 'zh-TW'
  const guide = useQuery({
    queryKey: ['guide', locale], staleTime: Infinity,
    queryFn: () => api.get<{ sections: GuideSection[] }>(`/api/guide?locale=${locale}`),
  })
  const [params, setParams] = useSearchParams()
  const [inDrawer, setInDrawer] = useState('system_overview')
  // On the page of the guide a chapter is a step of its own; the drawer stays one step over the page below.
  const active = standalone ? params.get('chapter') ?? 'system_overview' : inDrawer
  const setActive = (id: string) => { if (standalone) setParams({ chapter: id }); else setInDrawer(id) }
  // From the drawer the page takes the place of the open drawer in the history, which also closes it.
  const openPage = (page: string) => navigate(`/${page}?intro=1`, { replace: !standalone })
  const sections = guide.data?.sections ?? []
  const section = sections.find((s) => s.id === active) ?? sections[0]

  return (
    <Box>
      <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', px: 3, pt: 2 }}>
        <Box>
          <Typography variant={standalone ? 'h1' : 'h2'} component={standalone ? 'h1' : 'h2'}>{t(standalone ? 'web.ia.guide' : 'guide.title')}</Typography>
          <Typography variant="body2" color="text.secondary">{t('guide.introduction')}</Typography>
        </Box>
        {onClose && <Button startIcon={<CloseIcon />} onClick={onClose}>{t('guide.close')}</Button>}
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
            <Button size="small" startIcon={<TourIcon />} sx={{ mt: 1 }} onClick={() => openPage('overview')}>{t('tour.reopen')}</Button>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>{t('web.ia.reopen_pages')}</Typography>
            {['overview', 'thisweek', 'risks', 'investigation', 'capacity', 'materials', 'scenarios', 'data'].map((page) =>
              <Button key={page} size="small" onClick={() => openPage(page)} sx={{ mr: 0.5, mt: 0.5 }}>
                {t(`web.ia.page.${page}`)}
              </Button>)}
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
    </Box>
  )
}

export default function GuideDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  return <Drawer anchor="right" open={open} onClose={onClose} slotProps={{ paper: { sx: { width: { xs: '100%', md: 920 } } } }}>
    {open && <GuideContent onClose={onClose} />}
  </Drawer>
}
