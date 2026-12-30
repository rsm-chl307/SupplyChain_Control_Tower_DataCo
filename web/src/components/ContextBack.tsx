import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import { Button } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { safeReturnPath } from '../lib/contextLinks'
import { useGoUp } from '../lib/navigation'

/** Explicit return affordance for analytical hand-offs; the same step back as browser Back. */
export default function ContextBack() {
  const { t } = useTranslation()
  const { pathname, search } = useLocation()
  const { linkUp } = useGoUp()
  const from = safeReturnPath(new URLSearchParams(search).get('from'))
  if (!from || from.split('?')[0] === pathname) return null
  return <Button component={Link} {...linkUp(from, (address) => safeReturnPath(address) === from)} size="small" startIcon={<ArrowBackIcon />} sx={{ mb: 2 }}>
    {t('web.ia.back_context')}
  </Button>
}
