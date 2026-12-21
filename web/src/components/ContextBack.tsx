import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import { Button } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { safeReturnPath } from '../lib/contextLinks'

/** Explicit return affordance for analytical hand-offs; browser Back still works. */
export default function ContextBack() {
  const { t } = useTranslation()
  const { pathname, search } = useLocation()
  const from = safeReturnPath(new URLSearchParams(search).get('from'))
  if (!from || from.split('?')[0] === pathname) return null
  return <Button component={Link} to={from} size="small" startIcon={<ArrowBackIcon />} sx={{ mb: 2 }}>
    {t('web.ia.back_context')}
  </Button>
}
