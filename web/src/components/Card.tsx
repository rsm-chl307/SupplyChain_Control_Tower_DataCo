import { Paper, Typography, type PaperProps } from '@mui/material'
import type { ReactNode } from 'react'

/** Bordered section with a bold title and an optional caption, like the Streamlit containers. */
export default function Card({ title, caption, children, sx, ...rest }: { title?: ReactNode; caption?: ReactNode; children: ReactNode } & Omit<PaperProps, 'title'>) {
  return (
    <Paper {...rest} sx={[{ p: 2.5 }, ...(Array.isArray(sx) ? sx : [sx])]}>
      {title && <Typography variant="h4" component="h2" sx={{ mb: caption ? 0.25 : 1.5 }}>{title}</Typography>}
      {caption && <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>{caption}</Typography>}
      {children}
    </Paper>
  )
}
