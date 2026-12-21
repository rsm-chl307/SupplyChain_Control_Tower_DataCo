import { Box } from '@mui/material'
import { GuideContent } from '../components/GuideDrawer'

/** Full-width destination for the existing user guide. */
export default function GuidePage() {
  return <Box component="section" sx={{ maxWidth: 1080, mx: 'auto' }}><GuideContent standalone /></Box>
}
