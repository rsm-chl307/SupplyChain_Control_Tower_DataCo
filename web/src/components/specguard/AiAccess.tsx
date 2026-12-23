import LockIcon from '@mui/icons-material/Lock'
import LockOpenIcon from '@mui/icons-material/LockOpen'
import { Alert, Box, Button, Paper, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { AiStatus } from '../../api/specguard'
import type { SpecText } from './format'

/** Password for the AI version. In replay mode nothing is sent and nothing costs money. */
export default function AiAccess({ ai, text, busy, error, onUnlock, onLock }: {
  ai: AiStatus; text: SpecText; busy: boolean; error: string | null; onUnlock: (password: string) => void; onLock: () => void
}) {
  const { t, zh } = text
  const [password, setPassword] = useState('')
  const replay = ai.mode === 'replay'
  return <Stack spacing={1.5} sx={{ mb: 2.5 }}>
    {replay && <Alert severity="info">{t('sg.ai.replay')}</Alert>}
    {ai.unlocked ? <Stack direction="row" sx={{ alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
      <LockOpenIcon fontSize="small" color="success" aria-hidden />
      <Typography variant="body2">{t('sg.ai.unlocked', { time: new Date((ai.until ?? 0) * 1000).toLocaleTimeString(zh ? 'zh-TW' : 'en', { hour: '2-digit', minute: '2-digit' }) })}</Typography>
      <Button size="small" color="inherit" disabled={busy} onClick={onLock}>{t('sg.ai.lock')}</Button>
    </Stack> : <Paper component="form" aria-label={t('sg.ai.unlockTitle')} sx={{ p: 2 }} onSubmit={(e) => { e.preventDefault(); onUnlock(password); setPassword('') }}>
      <Typography variant="h4" component="h2" sx={{ display: 'flex', alignItems: 'center', gap: 1 }}><LockIcon fontSize="small" aria-hidden />{t('sg.ai.unlockTitle')}</Typography>
      <Typography variant="body2" color="textSecondary" sx={{ mb: 1.5 }}>{t('sg.ai.unlockText')}</Typography>
      <Stack direction="row" sx={{ gap: 1, flexWrap: 'wrap' }}>
        <TextField type="password" size="small" required label={t('sg.ai.password')} autoComplete="off" value={password} onChange={(e) => setPassword(e.target.value)} slotProps={{ htmlInput: { maxLength: 200 } }} />
        <Button type="submit" variant="contained" disabled={busy || !password}>{t('sg.ai.unlock')}</Button>
      </Stack>
      {error && <Box role="alert" sx={{ mt: 1, color: 'warning.main' }}><Typography variant="body2">{text.error(error)}</Typography></Box>}
    </Paper>}
  </Stack>
}
