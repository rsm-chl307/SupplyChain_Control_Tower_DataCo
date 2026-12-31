import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutlined'
import HighlightOffIcon from '@mui/icons-material/HighlightOff'
import HelpOutlineIcon from '@mui/icons-material/HelpOutlined'
import SearchOffIcon from '@mui/icons-material/SearchOff'
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import { Box } from '@mui/material'
import type { Shown } from './format'

const LOOK = {
  PASS: [CheckCircleOutlineIcon, 'success.main'], FAIL: [HighlightOffIcon, 'error.main'],
  NEEDS_REVIEW: [HelpOutlineIcon, 'warning.main'], UNKNOWN: [SearchOffIcon, 'text.secondary'],
  AI_READ: [SmartToyOutlinedIcon, 'primary.main'], BOTH_MISSED: [SearchOffIcon, 'text.secondary'],
} as const

/** Icon and text, so the result never depends on colour alone. */
export default function OutcomeLabel({ outcome, text }: { outcome: Shown; text: string }) {
  const [Icon, color] = LOOK[outcome]
  return <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, whiteSpace: 'nowrap' }}>
    <Icon sx={{ fontSize: 18, color }} aria-hidden />{text}
  </Box>
}
