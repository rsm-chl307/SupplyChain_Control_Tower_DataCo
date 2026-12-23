import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutlined'
import HighlightOffIcon from '@mui/icons-material/HighlightOff'
import HelpOutlineIcon from '@mui/icons-material/HelpOutlined'
import SearchOffIcon from '@mui/icons-material/SearchOff'
import { Box } from '@mui/material'
import type { Outcome } from '../../api/specguard'

const LOOK = {
  PASS: [CheckCircleOutlineIcon, 'success.main'], FAIL: [HighlightOffIcon, 'error.main'],
  NEEDS_REVIEW: [HelpOutlineIcon, 'warning.main'], UNKNOWN: [SearchOffIcon, 'text.secondary'],
} as const

/** Icon and text, so the result never depends on colour alone. */
export default function OutcomeLabel({ outcome, text }: { outcome: Outcome; text: string }) {
  const [Icon, color] = LOOK[outcome]
  return <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, whiteSpace: 'nowrap' }}>
    <Icon sx={{ fontSize: 18, color }} aria-hidden />{text}
  </Box>
}
