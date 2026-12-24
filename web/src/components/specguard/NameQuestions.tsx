import { Alert, Box, Button, Paper, Stack, TextField, Typography } from '@mui/material'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { spec, SpecError } from '../../api/specguard'
import type { NameQuestion } from '../../api/specguard'
import { useSpecText } from './format'

/** Names met during reviews. Only "yes" changes the settings, as a new version. */
export default function NameQuestions({ rows, me, onAnswered }: { rows: NameQuestion[]; me: string | null; onAnswered: (left: NameQuestion[], yes: boolean) => void }) {
  const text = useSpecText()
  const { t, zh } = text
  const [who, setWho] = useState(me ?? '')
  const answer = useMutation({ mutationFn: ({ id, yes }: { id: string; yes: boolean }) => spec.answer(id, yes, who.trim()), onSuccess: (left, { yes }) => onAnswered(left, yes) })
  if (!rows.length) return null
  return <Paper variant="outlined" component="section" aria-label={t('sg.ask.title', { n: rows.length })} sx={{ p: 2, mb: 3 }}>
    <Typography variant="h3">{t('sg.ask.title', { n: rows.length })}</Typography>
    <Typography variant="body2" color="textSecondary" sx={{ mb: 1.5 }}>{t('sg.ask.p')}</Typography>
    {me === null && <TextField size="small" required label={t('sg.ask.who')} value={who} onChange={(e) => setWho(e.target.value)} slotProps={{ htmlInput: { maxLength: 40 } }} />}
    {answer.error && <Alert severity="warning" role="alert" sx={{ mt: 1.5 }}>{text.error(answer.error instanceof SpecError ? answer.error.code : 'else')}</Alert>}
    <Stack component="ul" sx={{ listStyle: 'none', p: 0, mb: 0, gap: 1.5 }}>{rows.map((q) => {
      const item = text.item({ ctq_id: '', name: q.item, name_zh: q.item_zh })
      return <Stack component="li" key={q.id} direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1.5, alignItems: { sm: 'center' } }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography>{text.family(q.material, q)}：{t('sg.new.same', { name: q.name, item })}</Typography>
          {q.quote && <Typography variant="body2" color="textSecondary" sx={{ overflowWrap: 'anywhere' }}>{q.file}{zh ? '，' : ', '}「{q.quote}」</Typography>}
        </Box>
        <Stack direction="row" sx={{ gap: 1 }}>{[true, false].map((yes) => <Button key={String(yes)} size="small" variant="outlined" disabled={!who.trim() || answer.isPending}
          aria-label={`${q.name}：${t(yes ? 'sg.new.a.YES' : 'sg.new.a.NO')}`} onClick={() => answer.mutate({ id: q.id, yes })}>{t(yes ? 'sg.new.a.YES' : 'sg.new.a.NO')}</Button>)}</Stack>
      </Stack>
    })}</Stack>
  </Paper>
}
