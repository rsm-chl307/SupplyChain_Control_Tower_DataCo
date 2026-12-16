import { Box, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from '@mui/material'
import type { ReactNode } from 'react'

/** Inline Markdown used by the user guide: **bold** and `code`; everything else is plain text (no HTML). */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter(Boolean).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) return <strong key={i}>{part.slice(2, -2)}</strong>
    if (part.startsWith('`') && part.endsWith('`')) {
      return <Box key={i} component="code" sx={{ fontFamily: 'monospace', fontSize: '0.85em', px: 0.5, borderRadius: 0.5, bgcolor: 'action.hover' }}>{part.slice(1, -1)}</Box>
    }
    return part
  })
}

const cells = (line: string) => line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())

/** Block Markdown of the guide files: paragraphs, bullet and numbered lists, and pipe tables. */
export function Markdown({ text }: { text: string }) {
  const lines = text.split('\n')
  const blocks: ReactNode[] = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    if (!line.trim()) { i += 1; continue }
    if (line.trim().startsWith('|') && /^\s*\|?\s*-{3,}/.test(lines[i + 1] ?? '')) {
      const head = cells(line)
      const rows: string[][] = []
      i += 2
      while (i < lines.length && lines[i].trim().startsWith('|')) { rows.push(cells(lines[i])); i += 1 }
      blocks.push(
        <TableContainer key={blocks.length} sx={{ my: 1.5 }}>
          <Table size="small">
            <TableHead><TableRow>{head.map((h, k) => <TableCell key={k} sx={{ fontWeight: 600 }}>{inline(h)}</TableCell>)}</TableRow></TableHead>
            <TableBody>{rows.map((r, k) => <TableRow key={k}>{r.map((c, j) => <TableCell key={j}>{inline(c)}</TableCell>)}</TableRow>)}</TableBody>
          </Table>
        </TableContainer>)
      continue
    }
    const bullet = /^\s*[-*]\s+/, numbered = /^\s*\d+\.\s+/
    if (bullet.test(line) || numbered.test(line)) {
      const pattern = bullet.test(line) ? bullet : numbered
      const items: string[] = []
      while (i < lines.length && pattern.test(lines[i])) { items.push(lines[i].replace(pattern, '')); i += 1 }
      blocks.push(
        <Box key={blocks.length} component={pattern === bullet ? 'ul' : 'ol'} sx={{ my: 1, pl: 3 }}>
          {items.map((item, k) => <Typography key={k} component="li" variant="body2" sx={{ mb: 0.5 }}>{inline(item)}</Typography>)}
        </Box>)
      continue
    }
    const paragraph: string[] = []
    while (i < lines.length && lines[i].trim() && !bullet.test(lines[i]) && !numbered.test(lines[i]) && !lines[i].trim().startsWith('|')) {
      paragraph.push(lines[i].trim()); i += 1
    }
    blocks.push(<Typography key={blocks.length} variant="body2" sx={{ my: 1 }}>{inline(paragraph.join(' '))}</Typography>)
  }
  return <>{blocks}</>
}
