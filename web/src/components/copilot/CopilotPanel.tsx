import HelpOutlineIcon from '@mui/icons-material/HelpOutlineOutlined'
import LockIcon from '@mui/icons-material/Lock'
import RefreshIcon from '@mui/icons-material/Refresh'
import SendIcon from '@mui/icons-material/Send'
import SmartToyOutlinedIcon from '@mui/icons-material/SmartToyOutlined'
import PersonOutlineIcon from '@mui/icons-material/PersonOutlineOutlined'
import {
  Alert, Box, Button, Chip, LinearProgress, Paper, Stack, TextField, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import { useRef, useState } from 'react'
import type { TFunction } from 'i18next'
import { ApiError } from '../../api/client'
import { useAsk, useCopilotAction, useCopilotStatus, type Clarify, type Locale, type Role } from '../../api/copilot'
import { useLabels } from '../../lib/labels'
import Card from '../Card'
import AnswerView from './AnswerView'
import RefusalView from './RefusalView'

function errorText(t: TFunction, error: unknown, maxTurns: number): string {
  const code = error instanceof ApiError ? error.code : 'JOB_FAILED'
  if (code === 'CHAT_FULL') return t('web.copilot.ai_chat_full', { n: maxTurns })
  const own = `web.copilot.${code}`
  if (t(own) !== own) return t(own)
  return t('web.copilot.error')
}

/** Password form (Streamlit `_ai_access`): the password is sent once and never kept in the page. */
function UnlockForm() {
  const { t } = useLabels()
  const action = useCopilotAction()
  const [password, setPassword] = useState('')
  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    if (!password) return
    action.mutate({ kind: 'unlock', password })
    setPassword('')
  }
  const code = action.error instanceof ApiError ? action.error.code : null
  return (
    <Box component="form" onSubmit={submit} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', flexWrap: 'wrap' }}>
      {code && <Alert severity="warning" sx={{ width: '100%' }}>{t(`web.copilot.${code === 'ai_denied' || code === 'ai_locked' || code === 'ai_unconfigured' ? code : 'ai_denied'}`)}</Alert>}
      <TextField type="password" size="small" label={t('web.copilot.ai_password')} value={password}
        onChange={(e) => setPassword(e.target.value)} autoComplete="off" slotProps={{ htmlInput: { maxLength: 1024 } }} />
      <Button type="submit" variant="contained" disabled={!password || action.isPending}>{t('web.copilot.ai_unlock')}</Button>
    </Box>
  )
}

/** Decision Copilot panel on the Overview page (Streamlit dashboard/copilot_view.render). */
export default function CopilotPanel({ scenario }: { scenario: string }) {
  const { t, scenario: scenarioLabel, zh } = useLabels()
  const locale: Locale = zh ? 'zh-TW' : 'en'
  const [role, setRole] = useState<Role>('PLANNER')
  const [question, setQuestion] = useState('')
  const [clarify, setClarify] = useState<(Clarify & { question: string }) | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const status = useCopilotStatus(role, scenario, locale)
  const action = useCopilotAction()
  const ask = useAsk()
  const data = status.data

  const send = (choice?: { term_id: string; option_id: string }) => {
    const text = clarify && !choice ? clarify.question : question
    if (!text.trim()) return
    // A pending clarification: pressing Ask again chooses the default (both meanings).
    const chosen = choice ?? (clarify ? { term_id: clarify.term_id, option_id: clarify.default } : undefined)
    setNotice(null)
    ask.mutate({ role, scenario, question: text, locale, clarify: chosen }, {
      onSuccess: (outcome) => {
        if (outcome.status === 'clarify') { setClarify({ ...outcome.clarify, question: text }); return }
        setClarify(null)
        if (outcome.result.kind === 'not_sent') setNotice(outcome.result.message)
        else setQuestion('')
      },
    })
  }

  const chat = data?.chat ?? []
  const full = data ? chat.length >= data.max_turns : false
  const busy = ask.isPending || Boolean(data?.job)

  return (
    <Card title={t('web.copilot.title')} caption={t('web.copilot.scope')} sx={{ mb: 3 }} aria-label={t('web.copilot.title')}>
      <Alert severity="info" sx={{ mb: 2 }}>{t('web.copilot.ai_may_err')}</Alert>
      {!data ? <LinearProgress /> : !data.configured ? (
        <Alert severity="warning">{t('web.copilot.ai_unconfigured')}</Alert>
      ) : data.locked ? (
        <Alert severity="warning">{t('web.copilot.ai_locked')}</Alert>
      ) : !data.unlocked ? <UnlockForm /> : (
        <Stack spacing={2}>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ alignItems: { sm: 'center' } }}>
            <Box>
              <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{t('web.copilot.tool_role')}</Typography>
              <ToggleButtonGroup size="small" exclusive value={role} onChange={(_, value: Role | null) => { if (value) { setRole(value); setClarify(null) } }}>
                <ToggleButton value="PLANNER">{t('web.copilot.role_planner')}</ToggleButton>
                <ToggleButton value="BUYER">{t('web.copilot.role_buyer')}</ToggleButton>
              </ToggleButtonGroup>
            </Box>
            <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>
              {t('web.copilot.scenario_follows', { scenario: scenarioLabel(scenario) })}
            </Typography>
            <Button size="small" startIcon={<LockIcon />} onClick={() => action.mutate({ kind: 'lock' })}>{t('web.copilot.lock')}</Button>
          </Stack>
          <Typography variant="body2" color="text.secondary">{t('web.copilot.ai_real_scope')}</Typography>
          {/* O8 (Owner 2026-12-16): say up front what the Copilot can answer. */}
          <Alert severity="info" variant="outlined" data-testid="copilot-can-answer">{t('web.copilot.can_answer')}</Alert>

          {chat.length > 0 && (
            <Box>
              <Stack direction="row" sx={{ alignItems: 'center', mb: 1 }}>
                <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>{t('web.copilot.ai_chat_count', { n: chat.length, max: data.max_turns })}</Typography>
                <Button size="small" startIcon={<RefreshIcon />} onClick={() => { setClarify(null); action.mutate({ kind: 'new', role, scenario }) }}>{t('web.copilot.ai_chat_new')}</Button>
              </Stack>
              <Stack spacing={1.5} role="log" aria-live="polite">
                {chat.map((entry, i) => (
                  <Box key={i}>
                    <Stack direction="row" spacing={1} sx={{ mb: 1 }}>
                      <PersonOutlineIcon color="action" />
                      <Paper variant="outlined" sx={{ px: 1.5, py: 1, bgcolor: 'action.hover', whiteSpace: 'pre-wrap' }}>{entry.question}</Paper>
                    </Stack>
                    <Stack direction="row" spacing={1}>
                      <SmartToyOutlinedIcon color="primary" />
                      <Box sx={{ flex: 1, minWidth: 0 }}>
                        {entry.answer ? <AnswerView answer={entry.answer} />
                          : <RefusalView entry={entry} latest={i === chat.length - 1} onSuggest={(text) => { setQuestion(text); setClarify(null) }}
                              onEdit={(text) => { setQuestion(text); setClarify(null); input.current?.focus() }} />}
                      </Box>
                    </Stack>
                  </Box>
                ))}
              </Stack>
            </Box>
          )}

          <Box>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 0.5 }}>{t('web.copilot.suggested')}</Typography>
            <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
              {data.suggestions.map((text) => (
                <Chip key={text} label={text} variant="outlined" onClick={() => { setQuestion(text); setClarify(null) }} />
              ))}
            </Stack>
          </Box>
          <TextField multiline minRows={2} label={t('web.copilot.ai_question')} placeholder={t('web.copilot.ai_question_hint')}
            value={question} onChange={(e) => { setQuestion(e.target.value); setClarify(null) }} inputRef={input}
            slotProps={{ htmlInput: { maxLength: 500 } }} helperText={`${question.length} / 500`} />
          {data.history_count > 0 && <Typography variant="body2" color="text.secondary">{t('web.copilot.ai_history_note', { n: data.history_count })}</Typography>}
          {full && <Alert severity="warning">{t('web.copilot.ai_chat_full', { n: data.max_turns })}</Alert>}
          {clarify && (
            <Alert severity="info" icon={<HelpOutlineIcon />}>
              <Typography sx={{ mb: 1 }}>{clarify.prompt}</Typography>
              <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1 }}>
                {clarify.options.map((option) => (
                  <Button key={option.id} size="small" variant="outlined" disabled={busy}
                    onClick={() => send({ term_id: clarify.term_id, option_id: option.id })}>{option.label}</Button>
                ))}
              </Stack>
            </Alert>
          )}
          <Box>
            <Button variant="contained" startIcon={<SendIcon />} disabled={full || busy || !question.trim()} onClick={() => send()}>
              {t('web.copilot.ai_ask_live')}
            </Button>
          </Box>
          {busy && <Box><LinearProgress /><Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>{t('web.copilot.thinking')}</Typography></Box>}
          {notice && <Alert severity="error">{notice}</Alert>}
          {ask.isError && <Alert severity="error">{errorText(t, ask.error, data.max_turns)}</Alert>}
        </Stack>
      )}
    </Card>
  )
}
