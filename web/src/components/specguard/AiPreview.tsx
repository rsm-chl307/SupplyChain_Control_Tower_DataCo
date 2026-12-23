import BlockIcon from '@mui/icons-material/Block'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutlined'
import LockIcon from '@mui/icons-material/Lock'
import SearchOffIcon from '@mui/icons-material/SearchOff'
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import { Alert, AlertTitle, Box, Button, Chip, Paper, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import Card from '../Card'

const ROWS = [
  { id: 'r1', value: '≥ 205 MPa', check: 'ok', icon: CheckCircleOutlineIcon, color: 'success.main' },
  { id: 'r2', value: '15 µm', check: 'blocked', icon: BlockIcon, color: 'error.main' },
  { id: 'r3', value: '—', check: 'none', icon: SearchOffIcon, color: 'text.secondary' },
] as const

/** Design preview only: static content, every control disabled, no request to any service. */
export default function AiPreview() {
  const { t } = useTranslation()
  return <Stack spacing={2.5}>
    <Typography color="textSecondary" sx={{ maxWidth: 900 }}>{t('sg.ai.intro')}</Typography>
    <Alert severity="warning">
      <AlertTitle>{t('sg.ai.dev')}</AlertTitle>{t('sg.ai.devText')}
      <Button component={Link} to="/specguard" color="inherit" size="small" sx={{ display: 'block', mt: 0.5, px: 0 }}>{t('sg.ai.backRules')}</Button>
    </Alert>
    <Card title={t('sg.ai.flow')}>
      <Box component="ol" sx={{ listStyle: 'none', m: 0, p: 0, display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', lg: 'repeat(4, 1fr)' }, gap: 2 }}>
        {[1, 2, 3, 4].map((n) => <Box component="li" key={n} sx={{ borderTop: 2, borderColor: n === 2 ? 'primary.main' : 'divider', pt: 1 }}>
          <Typography sx={{ fontWeight: 650 }}>{n}. {t(`sg.ai.step${n}`)}</Typography>
          <Typography variant="body2" color="textSecondary">{t(`sg.ai.step${n}d`)}</Typography>
        </Box>)}
      </Box>
    </Card>
    <Paper component="section" aria-labelledby="sg-ai-preview" sx={{ p: 2, borderStyle: 'dashed' }}>
      <Stack direction="row" sx={{ alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
        <Typography variant="h4" component="h2" id="sg-ai-preview">{t('sg.ai.preview')}</Typography>
        <Chip size="small" label={t('sg.mode.dev')} color="warning" variant="outlined" />
      </Stack>
      <Typography variant="body2" color="textSecondary" sx={{ mb: 2 }}>{t('sg.ai.previewNote')}</Typography>
      <Stack direction="row" sx={{ gap: 1.5, alignItems: 'center', flexWrap: 'wrap', mb: 1.5 }}>
        <Typography sx={{ fontWeight: 650, flex: 1, minWidth: 200 }}>{t('sg.ai.previewDoc')}</Typography>
        <Typography variant="body2" color="textSecondary">{t('sg.ai.cost')}</Typography>
        <Button size="small" variant="contained" disabled startIcon={<SmartToyOutlinedIcon />}>{t('sg.ai.run')}</Button>
      </Stack>
      <Box sx={{ display: { xs: 'none', sm: 'block' }, overflowX: 'auto' }}>
        <Table size="small" sx={{ minWidth: 760, '& td': { verticalAlign: 'top', py: 1.25 } }}>
          <TableHead><TableRow>{['item', 'value', 'quote', 'check', 'action'].map((k) => <TableCell key={k} sx={{ color: 'text.secondary' }}>{t(`sg.ai.col.${k}`)}</TableCell>)}</TableRow></TableHead>
          <TableBody>{ROWS.map(({ id, value, check, icon: Icon, color }) => <TableRow key={id}>
            <TableCell sx={{ fontWeight: 600 }}>{t(`sg.ai.${id}.item`)}</TableCell>
            <TableCell>{value}</TableCell>
            <TableCell>{t(`sg.ai.${id}.quote`)}{check !== 'none' && <Typography variant="caption" color="textSecondary" component="div">{t(`sg.ai.${id}.where`)}</Typography>}</TableCell>
            <TableCell><Box component="span" sx={{ display: 'inline-flex', gap: 0.75, alignItems: 'center' }}><Icon sx={{ fontSize: 18, color }} aria-hidden />{t(`sg.ai.${check}`)}</Box>
              <Typography variant="caption" color="textSecondary" component="div">{t(`sg.ai.${id}.check`)}</Typography></TableCell>
            <TableCell>{check === 'ok' && <Stack direction="row" spacing={1}><Button size="small" variant="outlined" disabled>{t('sg.ai.use')}</Button><Button size="small" disabled>{t('sg.ai.reject')}</Button></Stack>}</TableCell>
          </TableRow>)}</TableBody>
        </Table>
      </Box>
      <Box sx={{ display: { xs: 'block', sm: 'none' } }}>
        {ROWS.map(({ id, value, check, icon: Icon, color }) => <Box key={id} sx={{ py: 1.5, borderTop: 1, borderColor: 'divider' }}>
          <Typography sx={{ fontWeight: 650 }}>{t(`sg.ai.${id}.item`)}</Typography>
          <Typography variant="body2" sx={{ my: 0.75 }}>{t('sg.ai.col.value')}{t('sg.colon')}{value}</Typography>
          <Typography variant="body2">{t(`sg.ai.${id}.quote`)}</Typography>
          {check !== 'none' && <Typography variant="caption" color="textSecondary">{t(`sg.ai.${id}.where`)}</Typography>}
          <Typography variant="body2" sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mt: 1 }}>
            <Icon sx={{ fontSize: 18, color }} aria-hidden />{t(`sg.ai.${check}`)} · {t(`sg.ai.${id}.check`)}
          </Typography>
          {check === 'ok' && <Stack direction="row" spacing={1} sx={{ mt: 1 }}><Button size="small" variant="outlined" disabled>{t('sg.ai.use')}</Button><Button size="small" disabled>{t('sg.ai.reject')}</Button></Stack>}
        </Box>)}
      </Box>
    </Paper>
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0,1fr)', md: '1fr 1fr' }, gap: 2.5 }}>
      <Card title={t('sg.ai.sentTitle')}>
        <Typography variant="body2">{t('sg.ai.sent')}</Typography>
        <Typography variant="body2" color="textSecondary" sx={{ mt: 1.5 }}><b>{t('sg.ai.notSentTitle')}</b>{t('sg.colon')}{t('sg.ai.notSent')}</Typography>
      </Card>
      <Card title={<Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 1 }}><LockIcon fontSize="small" />{t('sg.ai.unlockTitle')}</Box>} caption={t('sg.ai.unlockText')}>
        <Stack direction="row" sx={{ gap: 1, flexWrap: 'wrap' }}>
          <TextField type="password" size="small" disabled label={t('sg.ai.password')} autoComplete="off" />
          <Button variant="contained" disabled>{t('sg.ai.unlock')}</Button>
        </Stack>
      </Card>
    </Box>
  </Stack>
}
