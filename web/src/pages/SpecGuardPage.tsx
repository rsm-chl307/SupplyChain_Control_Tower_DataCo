import { Chip, Tab, Tabs } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import Workspace from '../components/specguard/Workspace'

/** SpecGuard: the rules version and the AI-assisted version share one workspace. */
export default function SpecGuardPage({ method }: { method: 'rules' | 'ai' }) {
  const { t } = useTranslation()
  const label = (name: string, state: string, color: 'success' | 'warning') => <span>{t(name)} <Chip component="span" size="small" variant="outlined" color={color} label={t(state)} sx={{ ml: 0.75, display: { xs: 'none', sm: 'inline-flex' } }} /></span>
  return <>
    <PageHeader id="specguard-title" title={t('sg.subtitle')} />
    <Tabs value={method} variant="scrollable" aria-label={t('sg.mode.label')} component="nav" sx={{ mb: 2.5, borderBottom: 1, borderColor: 'divider', '& .MuiTab-root': { minWidth: { xs: 0, sm: 90 }, width: { xs: '50%', sm: 'auto' }, px: { xs: 1, sm: 2 } }, '& .MuiTabs-flexContainer': { width: { xs: '100%', sm: 'auto' } } }}>
      <Tab value="rules" component={Link} to="/specguard" aria-current={method === 'rules' ? 'page' : undefined} label={label('sg.mode.rules', 'sg.mode.ready', 'success')} />
      <Tab value="ai" component={Link} to="/specguard/ai" aria-current={method === 'ai' ? 'page' : undefined} label={label('sg.mode.ai', 'sg.mode.dev', 'warning')} />
    </Tabs>
    <Workspace method={method} />
  </>
}
