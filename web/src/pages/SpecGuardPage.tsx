import { useQuery } from '@tanstack/react-query'
import { Button, Chip, Tab, Tabs } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { openSession, spec } from '../api/specguard'
import PageHeader from '../components/PageHeader'
import Workspace from '../components/specguard/Workspace'

/** SpecGuard: the rules version and the AI-assisted version share one workspace. */
export default function SpecGuardPage({ method }: { method: 'rules' | 'ai' }) {
  const { t } = useTranslation()
  const session = useQuery({ queryKey: ['sg', 'session'], queryFn: openSession, staleTime: Infinity, gcTime: 0, retry: 1 })
  const admin = useQuery({ queryKey: ['sg', 'admin'], queryFn: spec.admin, enabled: session.isSuccess, staleTime: Infinity, retry: false })
  // The other version shows the same open document.
  const doc = new URLSearchParams(useLocation().search).get('doc')
  const search = doc ? `?doc=${doc}` : ''
  const label = (name: string, state: string, color: 'success' | 'warning') => <span>{t(name)} <Chip component="span" size="small" variant="outlined" color={color} label={t(state)} sx={{ ml: { xs: 'auto', sm: 0.75 }, mr: { xs: 'auto', sm: 0 }, mt: { xs: 0.5, sm: 0 }, display: { xs: color === 'warning' ? 'flex' : 'none', sm: 'inline-flex' }, width: 'fit-content' }} /></span>
  return <>
    <PageHeader id="specguard-title" title={t('sg.subtitle')} />
    <Tabs value={method} variant="scrollable" aria-label={t('sg.mode.label')} component="nav" sx={{ mb: 2.5, borderBottom: 1, borderColor: 'divider', '& .MuiTab-root': { minWidth: { xs: 0, sm: 90 }, width: { xs: '50%', sm: 'auto' }, px: { xs: 1, sm: 2 } }, '& .MuiTabs-flexContainer': { width: { xs: '100%', sm: 'auto' } } }}>
      <Tab value="rules" component={Link} to={`/specguard${search}`} aria-current={method === 'rules' ? 'page' : undefined} label={label('sg.mode.rules', 'sg.mode.ready', 'success')} />
      <Tab value="ai" component={Link} to={`/specguard/ai${search}`} aria-current={method === 'ai' ? 'page' : undefined} label={label('sg.mode.ai', 'sg.mode.dev', 'warning')} />
    </Tabs>
    {admin.data?.configured && <Button component={Link} to="/specguard/settings" size="small" sx={{ mb: 1 }}>{t('sg.set.link')}</Button>}
    <Workspace method={method} canAdd={admin.data?.configured === true} />
  </>
}
