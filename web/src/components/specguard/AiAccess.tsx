import LockIcon from '@mui/icons-material/Lock'
import LockOpenIcon from '@mui/icons-material/LockOpen'
import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, Checkbox, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import type { AiStatus } from '../../api/specguard'
import type { SpecText } from './format'

/** A compact access status; the password is requested when the visitor starts an upload. */
export default function AiAccess({ ai, text, busy, error, open, onOpen, onClose, onUnlock, onLock }: {
  ai: AiStatus; text: SpecText; busy: boolean; error: string | null; open: boolean
  onOpen: () => void; onClose: () => void; onUnlock: (password: string) => void; onLock: () => void
}) {
  const { t, zh } = text
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  return <>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 1, flexWrap: 'wrap', mb: 2 }}>
      {ai.unlocked ? <LockOpenIcon fontSize="small" color="success" aria-hidden /> : <LockIcon fontSize="small" color="action" aria-hidden />}
      <Typography variant="body2">{ai.unlocked
        ? t('sg.ai.unlocked', { time: new Date((ai.until ?? 0) * 1000).toLocaleTimeString(zh ? 'zh-TW' : 'en', { hour: '2-digit', minute: '2-digit' }) })
        : t('sg.ai.locked')}</Typography>
      {!ai.unlocked && <Button size="small" disabled={busy} onClick={onOpen}>{t('sg.ai.unlock')}</Button>}
      {ai.unlocked && <Button size="small" color="inherit" disabled={busy} onClick={onLock}>{t('sg.ai.lock')}</Button>}
    </Stack>
    <Dialog open={open} onClose={onClose} aria-labelledby="sg-unlock-title" fullWidth maxWidth="xs"
      slotProps={{ transition: { onExited: () => { setPassword(''); setVisible(false) } } }}>
      <form onSubmit={(event) => { event.preventDefault(); onUnlock(password.trim()) }}>
        <DialogTitle id="sg-unlock-title">{t('sg.ai.unlockTitle')}</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="textSecondary" sx={{ mb: 2 }}>{t('sg.ai.unlockText')}</Typography>
          <TextField autoFocus fullWidth type={visible ? 'text' : 'password'} required label={t('sg.ai.password')} autoComplete="off" value={password}
            onChange={(event) => setPassword(event.target.value)} slotProps={{ htmlInput: { maxLength: 200 } }} />
          <FormControlLabel control={<Checkbox size="small" checked={visible} onChange={(event) => setVisible(event.target.checked)} />} label={t('sg.ai.showPassword')} />
          {error && <Alert severity="warning" role="alert" sx={{ mt: 2 }}>{text.error(error)}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button color="inherit" onClick={onClose}>{t('sg.cancel')}</Button>
          <Button type="submit" variant="contained" disabled={busy || !password.trim()}>{t('sg.ai.unlock')}</Button>
        </DialogActions>
      </form>
    </Dialog>
  </>
}
