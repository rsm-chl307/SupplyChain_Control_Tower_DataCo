import HelpOutlineIcon from '@mui/icons-material/HelpOutlined'
import { IconButton, Popover, Tooltip, Typography } from '@mui/material'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLabels } from '../lib/labels'

/** Hover/focus help with an equivalent tap or click popover. */
export default function MetricHelp({ metric, helpKey, text }: { metric?: string; helpKey?: string; text?: string }) {
  const { t } = useTranslation()
  const { metricHelp } = useLabels()
  const help = text ?? (helpKey ? t(helpKey) : metric ? metricHelp(metric) : undefined)
  const [anchor, setAnchor] = useState<HTMLElement | null>(null)
  if (!help) return null
  return <>
    <Tooltip title={help} disableHoverListener={Boolean(anchor)}>
      <IconButton size="small" aria-label={t('web.ia.metric_help')} onClick={(event) => setAnchor(event.currentTarget)}
        sx={{ ml: 0.25, width: 36, height: 36, verticalAlign: 'middle' }}><HelpOutlineIcon sx={{ fontSize: 15 }} /></IconButton>
    </Tooltip>
    <Popover open={Boolean(anchor)} anchorEl={anchor} onClose={() => setAnchor(null)}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}>
      <Typography sx={{ p: 1.5, maxWidth: 310, fontSize: '.83rem' }}>{help}</Typography>
    </Popover>
  </>
}
