import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import { Button } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link, useLocation } from 'react-router-dom'
import { safeReturnPath } from '../lib/contextLinks'
import { useGoUp } from '../lib/navigation'

/** Return to where an analysis began, when that is further away than the back button of the header. */
export default function ContextBack() {
  const { t } = useTranslation()
  const { pathname, search } = useLocation()
  const { linkUp, stepsTo } = useGoUp()
  const from = safeReturnPath(new URLSearchParams(search).get('from'))
  if (!from || from.split('?')[0] === pathname) return null
  const isOrigin = (address: string) => safeReturnPath(address) === from
  if (stepsTo(isOrigin) === -1) return null
  return <Button component={Link} {...linkUp(from, isOrigin)} size="small" startIcon={<ArrowBackIcon />} sx={{ mb: 2 }}>
    {t('web.ia.back_context')}
  </Button>
}
