import { Box, Button, Typography } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

export default function NotFound() {
  const { t } = useTranslation()
  return (
    <Box sx={{ py: 6 }}>
      <Typography variant="h2" sx={{ mb: 2 }}>{t('web.notfound.title')}</Typography>
      <Button component={Link} to="/overview" variant="contained">{t('web.notfound.back')}</Button>
    </Box>
  )
}
