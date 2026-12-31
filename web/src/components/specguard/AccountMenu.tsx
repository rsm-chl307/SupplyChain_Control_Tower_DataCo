import LogoutRoundedIcon from '@mui/icons-material/LogoutRounded'
import TuneRoundedIcon from '@mui/icons-material/TuneRounded'
import { Alert, Avatar, Box, Button, Divider, IconButton, ListItemIcon, Menu, MenuItem, Snackbar, Tooltip, Typography, useMediaQuery, useTheme } from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { openSession, spec, SpecError, type Account } from '../../api/specguard'
import { ACCOUNT, OPTIONS, useAccount } from './account'
import { useSpecText } from './format'

interface GoogleId {
  initialize: (o: { client_id: string; nonce: string; callback: (r: { credential: string }) => void }) => void
  renderButton: (parent: HTMLElement, o: Record<string, string>) => void
  disableAutoSelect: () => void
}
declare global { interface Window { google?: { accounts: { id: GoogleId } } } }

const SCRIPT = 'https://accounts.google.com/gsi/client' // Google does not support hosting it ourselves
let loading: Promise<GoogleId> | null = null
/** Google's script is loaded only where somebody can sign in. */
function google(): Promise<GoogleId> {
  if (window.google) return Promise.resolve(window.google.accounts.id)
  loading ??= new Promise<GoogleId>((resolve, reject) => {
    const s = document.createElement('script')
    s.src = SCRIPT; s.async = true
    s.onload = () => (window.google ? resolve(window.google.accounts.id) : reject(new Error('google')))
    s.onerror = () => { s.remove(); reject(new Error('google')) }
    document.head.append(s)
  }).catch((e: unknown) => { loading = null; throw e })
  return loading
}

/** In the page header: Google's button for a visitor, a menu for the account. Nothing without accounts. */
export default function AccountMenu({ onSignedOut }: { onSignedOut: () => void }) {
  const session = useQuery({ queryKey: ['sg', 'session'], queryFn: openSession, staleTime: Infinity, gcTime: 0, retry: 1 })
  const account = useAccount(session.isSuccess)
  return account.data ? <Signed account={account.data} onSignedOut={onSignedOut} /> : null
}

function Signed({ account, onSignedOut }: { account: Account; onSignedOut: () => void }) {
  const navigate = useNavigate()
  const text = useSpecText()
  const { t, zh } = text
  const client = useQueryClient()
  const theme = useTheme()
  const small = useMediaQuery(theme.breakpoints.down('sm')), dark = theme.palette.mode === 'dark'
  const place = useRef<HTMLDivElement>(null)
  const [menu, setMenu] = useState<HTMLElement | null>(null)
  const [blocked, setBlocked] = useState(false)
  const [tries, setTries] = useState(0)
  const [message, setMessage] = useState<string | null>(null)
  const change = useMutation({
    mutationFn: (credential: string | null) => (credential === null ? spec.signOut() : spec.signIn(credential)),
    onSuccess: async (now, credential) => {
      client.setQueryData(ACCOUNT, now)
      if (credential === null) {
        window.google?.accounts.id.disableAutoSelect()
        // Back to the start; nothing that was open stays on the screen.
        void navigate('/specguard'); onSignedOut()
        for (const key of ['case', 'aiPlan', 'setup']) client.removeQueries({ queryKey: ['sg', key] })
      }
      // Other settings apply now, so everything except the workspace itself is asked again.
      await client.resetQueries({ predicate: ({ queryKey: [a, b] }) => a === 'sg' && !['session', 'account', 'case', 'aiPlan', 'options', 'setup'].includes(String(b)) })
      // Kept while it is asked again, so a draft that is open stays open after signing in.
      await client.invalidateQueries({ queryKey: OPTIONS })
    },
    onError: (e) => setMessage(text.error(e instanceof SpecError ? e.code : 'else')),
  })
  const { mutate } = change
  useEffect(() => {
    if (account.email) return
    let live = true
    google().then((id) => {
      if (!live || !place.current) return
      id.initialize({ client_id: account.client_id, nonce: account.nonce, callback: (r) => mutate(r.credential) })
      place.current.replaceChildren()
      // Google draws the button; only its theme and shape can follow the page.
      id.renderButton(place.current, { theme: dark ? 'filled_black' : 'outline', size: 'medium', locale: zh ? 'zh_TW' : 'en',
        ...(small ? { type: 'icon', shape: 'circle' } : { type: 'standard', shape: 'pill', text: 'signin' }) })
    }).catch(() => live && setBlocked(true))
    return () => { live = false }
  }, [account.client_id, account.nonce, account.email, mutate, zh, dark, small, tries])

  return <>
    {account.email ? <>
      <Tooltip title={account.email}><IconButton size="small" aria-label={t('sg.acc.menu')} aria-haspopup="menu" onClick={(e) => setMenu(e.currentTarget)}>
        <Avatar sx={{ width: 28, height: 28, fontSize: 14, fontWeight: 700, bgcolor: 'primary.main', color: 'primary.contrastText' }}>{account.email[0].toUpperCase()}</Avatar>
      </IconButton></Tooltip>
      <Menu anchorEl={menu} open={menu !== null} onClose={() => setMenu(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        slotProps={{ paper: { sx: { mt: 1, minWidth: 220, maxWidth: 320 } } }}>
        <Box component="li" sx={{ px: 2, py: 1 }}>
          <Typography variant="body2" sx={{ fontWeight: 650, overflowWrap: 'anywhere' }}>{account.email}</Typography>
          <Typography variant="caption" color="textSecondary">{t('sg.acc.saved')}</Typography>
        </Box>
        <Divider component="li" />
        <MenuItem component={Link} to="/specguard/settings" onClick={() => setMenu(null)}><ListItemIcon><TuneRoundedIcon fontSize="small" /></ListItemIcon>{t('sg.set.title')}</MenuItem>
        <MenuItem disabled={change.isPending} onClick={() => { setMenu(null); mutate(null) }}><ListItemIcon><LogoutRoundedIcon fontSize="small" /></ListItemIcon>{t('sg.acc.out')}</MenuItem>
      </Menu>
    </> : blocked ? <Button size="small" color="inherit" onClick={() => { setMessage(t('sg.acc.blocked')); setBlocked(false); setTries((n) => n + 1) }}>{t('sg.acc.signIn')}</Button>
      // A frame of Google in another colour scheme would get a white background.
      : <Box ref={place} sx={{ height: 32, minWidth: 32, display: 'flex', alignItems: 'center', colorScheme: 'light' }} />}
    <Snackbar open={message !== null} autoHideDuration={8000} onClose={(_, why) => { if (why !== 'clickaway') setMessage(null) }} anchorOrigin={{ vertical: 'top', horizontal: 'right' }}>
      <Alert severity="warning" role="alert" onClose={() => setMessage(null)}>{message}</Alert>
    </Snackbar>
  </>
}
