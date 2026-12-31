import CloseIcon from '@mui/icons-material/Close'
import MyLocationIcon from '@mui/icons-material/MyLocation'
import ZoomInIcon from '@mui/icons-material/ZoomIn'
import ZoomOutIcon from '@mui/icons-material/ZoomOut'
import { Box, Button, Dialog, IconButton, Stack, Tooltip, Typography } from '@mui/material'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useOverlay } from '../../lib/navigation'
import type { Box as Place, PageImage } from '../../api/specguard'

interface Source { image: PageImage; alt: string; box?: Place | null }
const pct = (v: number, all: number) => `${(v / all) * 100}%`
const MIN = 0.5, MAX = 3, STEP = 0.25

/** The page with the cited passage marked. The mark is part of the page, so it grows with it. */
function MarkedPage({ image, alt, box, mark }: Source & { mark: React.Ref<HTMLDivElement> }) {
  return <Box sx={{ position: 'relative', aspectRatio: `${image.width} / ${image.height}`, bgcolor: '#fff' }}>
    <Box component="img" src={image.src} alt={alt} sx={{ display: 'block', width: '100%' }} />
    {box && <Box ref={mark} data-testid="sg-mark" sx={{ position: 'absolute', border: '2px solid #4f46e5', bgcolor: 'rgba(99,102,241,.18)', borderRadius: 0.5,
      left: pct(box[0] - 4, image.width), top: pct(box[1] - 3, image.height),
      width: pct(box[2] - box[0] + 8, image.width), height: pct(box[3] - box[1] + 6, image.height) }} />}
  </Box>
}

function Viewer({ image, alt, box, quote, onClose }: Source & { quote?: string | null; onClose: () => void }) {
  const { t } = useTranslation()
  const [zoom, setZoom] = useState(() => (window.innerWidth < 600 ? 2 : 1)) // on a phone the full page is as small as the preview
  const frame = useRef<HTMLDivElement>(null), mark = useRef<HTMLDivElement>(null)
  /** The marked passage in the middle; a passage wider than the window starts at its first word. */
  const center = () => {
    const f = frame.current, m = mark.current
    if (!f || !m) return
    const a = f.getBoundingClientRect(), b = m.getBoundingClientRect()
    f.scrollTop += b.top + b.height / 2 - a.top - a.height / 2
    f.scrollLeft += b.width > a.width ? b.left - a.left - 12 : b.left + b.width / 2 - a.left - a.width / 2
  }
  useEffect(center, [zoom])
  const step = (by: number) => setZoom((z) => Math.min(MAX, Math.max(MIN, z + by)))
  return <>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 1, px: 2, py: 1, borderBottom: 1, borderColor: 'divider' }}>
      <Typography id="sg-source" component="h2" variant="h4" sx={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>{alt}</Typography>
      <Tooltip title={t('sg.zoom.out')}><span><IconButton aria-label={t('sg.zoom.out')} disabled={zoom <= MIN} onClick={() => step(-STEP)}><ZoomOutIcon /></IconButton></span></Tooltip>
      <Typography variant="body2" aria-live="polite" sx={{ width: 46, textAlign: 'center' }}>{Math.round(zoom * 100)}%</Typography>
      <Tooltip title={t('sg.zoom.in')}><span><IconButton aria-label={t('sg.zoom.in')} disabled={zoom >= MAX} onClick={() => step(STEP)}><ZoomInIcon /></IconButton></span></Tooltip>
      {box && <Tooltip title={t('sg.zoom.mark')}><IconButton aria-label={t('sg.zoom.mark')} onClick={center}><MyLocationIcon /></IconButton></Tooltip>}
      <Tooltip title={t('sg.zoom.close')}><IconButton aria-label={t('sg.zoom.close')} onClick={onClose}><CloseIcon /></IconButton></Tooltip>
    </Stack>
    {quote && <Typography variant="body2" sx={{ px: 2, py: 1, borderBottom: 1, borderColor: 'divider', overflowWrap: 'anywhere' }}><b>{t('sg.quote')}</b>{t('sg.colon')}{quote}</Typography>}
    <Box ref={frame} tabIndex={0} role="region" aria-labelledby="sg-source" sx={{ flex: 1, minHeight: 0, overflow: 'auto', bgcolor: 'background.default' }}>
      <Box sx={{ width: `${zoom * 100}%`, mx: 'auto' }}><MarkedPage image={image} alt={alt} box={box} mark={mark} /></Box>
    </Box>
  </>
}

/** A small view of the source page; a click opens it large with the same mark. */
export default function SourcePage({ image, alt, box, quote }: Source & { quote?: string | null }) {
  const { t } = useTranslation()
  const [open, show, hide] = useOverlay(`source ${image.src}`)
  const frame = useRef<HTMLDivElement>(null), mark = useRef<HTMLDivElement>(null)
  useEffect(() => { if (frame.current && mark.current) frame.current.scrollTop = Math.max(0, mark.current.offsetTop - 110) }, [image.src, box])
  return <Box>
    <Box ref={frame} onClick={show} sx={{ maxHeight: 320, overflow: 'auto', border: 1, borderColor: 'divider', borderRadius: 1, cursor: 'zoom-in', '&:hover': { borderColor: 'primary.main' } }}>
      <MarkedPage image={image} alt={alt} box={box} mark={mark} />
    </Box>
    <Button size="small" startIcon={<ZoomInIcon />} onClick={show} sx={{ mt: 0.5 }}>{t('sg.zoom.open')}</Button>
    <Dialog open={open} onClose={hide} fullWidth maxWidth="lg" aria-labelledby="sg-source" slotProps={{ paper: { sx: { height: '94vh', maxHeight: '94vh', m: { xs: 1, sm: 3 }, width: { xs: 'calc(100% - 16px)' } } } }}>
      <Viewer image={image} alt={alt} box={box} quote={quote} onClose={hide} />
    </Dialog>
  </Box>
}
