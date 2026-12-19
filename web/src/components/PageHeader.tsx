import { Box, Stack, Typography } from '@mui/material'
import type { ReactNode } from 'react'

/** Shared heading and optional controls for each application page. */
export default function PageHeader({ id, title, subtitle, aside }: {
  id: string; title: string; subtitle?: string; aside?: ReactNode
}) {
  return <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ justifyContent: 'space-between', alignItems: { md: 'end' }, mb: 2.5 }}>
    <Box>
      <Typography id={id} component="h1" variant="h1" sx={{ letterSpacing: '-.035em', mb: subtitle ? 0.5 : 0 }}>{title}</Typography>
      {subtitle && <Typography color="text.secondary" variant="body2">{subtitle}</Typography>}
    </Box>
    {aside}
  </Stack>
}
