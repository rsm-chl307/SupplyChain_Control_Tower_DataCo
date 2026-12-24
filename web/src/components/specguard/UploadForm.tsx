import AddRoundedIcon from '@mui/icons-material/AddRounded'
import { Alert, Box, Button, Checkbox, FormControlLabel, Paper, Stack, Typography } from '@mui/material'
import { useEffect, useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import type { SpecConfig } from '../../api/specguard'
import type { SpecText } from './format'

export default function UploadForm({ config, text, idleHours, busy, error, family, file, onFile, onPick, onUpload }: {
  config: SpecConfig; text: SpecText; idleHours: number; busy: boolean; error: string | null
  family: string; file: File | null; onFile: (file: File | null) => void; onPick: () => boolean; onUpload: (file: File) => void
}) {
  const { t } = text
  const input = useRef<HTMLInputElement>(null)
  const [safe, setSafe] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)
  useEffect(() => {
    // A dropped file must never navigate away from the workspace, even outside the target.
    const prevent = (event: globalThis.DragEvent) => { if (event.dataTransfer?.types?.includes('Files') || event.dataTransfer?.files?.length) event.preventDefault() }
    window.addEventListener('dragover', prevent)
    window.addEventListener('drop', prevent)
    return () => { window.removeEventListener('dragover', prevent); window.removeEventListener('drop', prevent) }
  }, [])
  const receive = (files: FileList | File[]) => {
    setDragging(false)
    if (files.length === 0) return // dragged text or a link, not a file
    if (!family) { setLocalError('sg.chooseFirst'); return }
    onFile(null)
    setSafe(false)
    if (files.length !== 1) { setLocalError('sg.uploadMultiple'); return }
    const next = files[0]
    if (!/\.(pdf|docx|xlsx|csv)$/i.test(next.name)) { setLocalError('sg.err.unsupported_type'); return }
    if (next.size > config.max_mb * 1024 * 1024) { setLocalError('sg.uploadLarge'); return }
    if (next.size === 0) { setLocalError('sg.err.empty_file'); return }
    setLocalError(null)
    onFile(next)
    setSafe(false)
  }
  const changed = (event: ChangeEvent<HTMLInputElement>) => {
    if (event.target.files?.length) receive(event.target.files)
    event.target.value = ''
  }
  const dropped = (event: DragEvent) => {
    event.preventDefault()
    event.stopPropagation()
    receive(event.dataTransfer.files)
  }
  const activate = () => {
    if (!family) { setLocalError('sg.chooseFirst'); return }
    if (onPick()) input.current?.click()
  }
  return <Paper component="form" aria-label={t('sg.upload')} sx={{ p: { xs: 2, sm: 3 }, minWidth: 0, position: 'relative' }}
    onSubmit={(event) => { event.preventDefault(); if (file && safe && !busy && family) onUpload(file) }}>
    <Typography variant="h3" component="h2" sx={{ mb: 1.5 }}>{t('sg.upload')}</Typography>
    <Box role="button" tabIndex={0} aria-label={t('sg.dropZone')} onClick={activate}
      onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); activate() } }}
      onDragEnter={(event) => { event.preventDefault(); setDragging(true) }}
      onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
      onDragLeave={(event) => { event.preventDefault(); if (!event.currentTarget.contains(event.relatedTarget as Node)) setDragging(false) }}
      onDrop={dropped}
      sx={{ minHeight: { xs: 180, sm: 230 }, border: 2, borderStyle: 'dashed', borderRadius: 2,
        borderColor: dragging ? 'primary.main' : 'divider', bgcolor: dragging ? 'action.selected' : 'action.hover',
        cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
        textAlign: 'center', px: 2, gap: 1, '&:focus-visible': { outline: 3, outlineColor: 'primary.main', outlineOffset: 3 } }}>
      <AddRoundedIcon sx={{ fontSize: 52, color: 'primary.main' }} aria-hidden />
      <Typography sx={{ fontWeight: 700 }}>{t('sg.dropZone')}</Typography>
      <Typography variant="body2" color="textSecondary">{t('sg.uploadHint', { mb: config.max_mb, pages: config.max_pages })}</Typography>
    </Box>
    <Box component="input" ref={input} type="file" accept=".pdf,.docx,.xlsx,.csv" multiple tabIndex={-1} aria-label={t('sg.file')}
      onChange={changed} sx={{ position: 'absolute', left: 0, top: 0, width: 1, height: 1, opacity: 0, overflow: 'hidden' }} />
    {file && <Stack spacing={1.5} sx={{ mt: 2 }}>
      <Typography sx={{ overflowWrap: 'anywhere', fontWeight: 650 }}>{file.name}</Typography>
      <Stack direction="row" spacing={1}>
        <Button size="small" onClick={activate}>{t('sg.replaceFile')}</Button>
        <Button size="small" color="inherit" onClick={() => { onFile(null); setSafe(false) }}>{t('sg.removeFile')}</Button>
      </Stack>
      <Typography variant="body2" color="textSecondary">{t('sg.keep', { hours: idleHours })}</Typography>
      <FormControlLabel control={<Checkbox checked={safe} onChange={(event) => setSafe(event.target.checked)} />}
        label={t('sg.safe')} />
      <Button type="submit" variant="contained" disabled={!safe || busy}>{busy ? t('sg.busy') : t('sg.go')}</Button>
    </Stack>}
    {(localError || error) && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{localError ? t(localError, { mb: config.max_mb }) : text.error(error!)}</Alert>}
  </Paper>
}
