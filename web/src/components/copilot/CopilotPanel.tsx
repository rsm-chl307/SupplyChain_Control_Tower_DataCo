import AddCommentOutlinedIcon from '@mui/icons-material/AddCommentOutlined'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome'
import CloseIcon from '@mui/icons-material/Close'
import HelpOutlineIcon from '@mui/icons-material/HelpOutlineOutlined'
import LockIcon from '@mui/icons-material/Lock'
import SendIcon from '@mui/icons-material/Send'
import {
  Alert, Box, Button, Chip, FormControlLabel, IconButton, LinearProgress, MenuItem, Select, Stack, Switch, TextField,
  ToggleButton, ToggleButtonGroup, Tooltip, Typography,
} from '@mui/material'
import { useEffect, useRef, useState } from 'react'
import type { TFunction } from 'i18next'
import { ApiError } from '../../api/client'
import { prepareCopilot, useAsk, useCopilotAction, useCopilotStatus, type Clarify, type Locale, type Role, type ViewLink } from '../../api/copilot'
import { useLabels } from '../../lib/labels'
import AnswerView from './AnswerView'
import RefusalView from './RefusalView'
import { useCopilotNavigation, useViewLabel } from './useCopilotNavigation'
import ViewTargetCard from './ViewTargetCard'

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

function UserBubble({ text }: { text: string }) {
  return <Box data-question className="copilot-turn" sx={{ alignSelf: 'flex-end', maxWidth: '88%', px: 1.5, py: 1, borderRadius: '14px 14px 4px 14px',
    bgcolor: 'primary.main', color: 'primary.contrastText', fontSize: '.875rem', lineHeight: 1.6, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{text}</Box>
}

/**
 * Decision Copilot beside every plan page. It stays mounted while the user moves through the app, so the conversation,
 * a running question and typed text are kept. `docked` is the wide layout with the page next to it; otherwise the
 * panel covers the page and folds into a bar when it has opened one.
 */
export default function CopilotPanel({ runId, scenarios, pageScenario, docked, open, onClose }: {
  runId?: string; scenarios: string[]; pageScenario: string; docked: boolean; open: boolean; onClose: () => void
}) {
  const { t, scenario: scenarioLabel, zh } = useLabels()
  const locale: Locale = zh ? 'zh-TW' : 'en'
  const [role, setRole] = useState<Role>('PLANNER')
  const [question, setQuestion] = useState('')
  const [asked, setAsked] = useState<{ text: string; after: number } | null>(null)
  const [chosenScenario, setChosenScenario] = useState<string | null>(null)
  const [clarify, setClarify] = useState<(Clarify & { question: string }) | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [folded, setFolded] = useState(false)
  const input = useRef<HTMLTextAreaElement>(null)
  const log = useRef<HTMLDivElement>(null)
  const typed = useRef('')
  const status = useCopilotStatus(role, runId, locale)
  const action = useCopilotAction()
  const ask = useAsk()
  const navigation = useCopilotNavigation()
  const viewLabel = useViewLabel()
  const data = status.data
  const chat = data?.chat ?? []
  const last = chat[chat.length - 1]
  const full = data ? chat.length >= data.max_turns : false
  const busy = ask.isPending || Boolean(data?.job)
  // The scenario for questions that name none. It follows the page until the first question and then stays with the
  // conversation: a page the Copilot opens in another scenario must not change what the next question means.
  const wanted = chosenScenario ?? last?.scenario ?? pageScenario
  const scenario = scenarios.includes(wanted) ? wanted : pageScenario

  const ready = Boolean(data?.configured && !data.locked && data.unlocked)
  // Checking the plan takes several seconds: it starts when the panel is ready and again when a question is begun.
  const begun = Boolean(question)
  useEffect(() => { if (ready && open && !busy) prepareCopilot(role, scenario) }, [ready, open, begun, role, scenario]) // eslint-disable-line react-hooks/exhaustive-deps

  const write = (text: string) => { typed.current = text; setQuestion(text); setClarify(null) }
  const suggest = (text: string) => { write(text); input.current?.focus() }
  const openView = (link: ViewLink) => {
    navigation.open(link)
    if (!docked) setFolded(true)
  }

  const send = (choice?: { term_id: string; option_id: string }) => {
    const text = clarify ? clarify.question : question
    if (!text.trim() || busy || full) return
    // A pending clarification: pressing Ask again chooses the default (both meanings).
    const chosen = choice ?? (clarify ? { term_id: clarify.term_id, option_id: clarify.default } : undefined)
    const page = navigation.currentPage()
    setNotice(null)
    setAsked({ text, after: chat.length })
    write('')
    ask.mutate({ role, scenario, question: text, locale, clarify: chosen }, {
      onSuccess: (outcome) => {
        if (outcome.status === 'clarify') { setClarify({ ...outcome.clarify, question: text }); return }
        if (outcome.result.kind === 'not_sent') {
          setNotice(outcome.result.message)
          if (!typed.current) write(text)
          return
        }
        // The page changes only when the user is still where the question was asked and has not begun the next one.
        const target = outcome.result.entry.view_target
        if (target?.open && navigation.opensPages() && navigation.currentPage() === page && !typed.current) openView(target)
      },
      onError: () => { if (!typed.current) write(text) },
      onSettled: () => setAsked(null),
    })
  }

  // The newest question is at the top, so that a long answer is read from its beginning.
  useEffect(() => {
    if (!open || folded) return
    const questions = log.current?.querySelectorAll<HTMLElement>('[data-question]')
    const newest = questions?.[questions.length - 1]
    if (newest && log.current) log.current.scrollTo?.({ top: newest.offsetTop - 14, behavior: 'smooth' })
  }, [chat.length, asked, clarify, notice, open, folded])
  useEffect(() => { if (open && docked) input.current?.focus() }, [open, docked])

  const target = last?.view_target
  // Back in the browser may have left the opened page: then the bar offers it instead of calling it the page on screen.
  const shown = target && [target, ...target.others].find((link) => navigation.isHere(link))
  if (folded && !docked && target && open) {
    return (
      <Box role="region" aria-label={t('web.copilot.title')} className="copilot-turn" sx={{ position: 'fixed', left: 12, right: 12,
        bottom: 'calc(12px + env(safe-area-inset-bottom))', zIndex: 1250, maxWidth: 560, mx: 'auto', p: 1.25, borderRadius: 3, border: 1, borderColor: 'primary.main', bgcolor: 'background.paper', boxShadow: 8 }}>
        {shown ? <>
          <Typography variant="caption" color="text.secondary" component="div" role="status" sx={{ px: 0.5 }}>{t('web.copilot.view.on_screen')}</Typography>
          <Typography variant="body2" sx={{ fontWeight: 600, px: 0.5, mb: 0.75 }}>{viewLabel(shown)}</Typography>
        </> : <Button fullWidth size="small" onClick={() => openView(target)} sx={{ justifyContent: 'flex-start', textAlign: 'left', mb: 0.75 }}>
          {t('web.copilot.view.open', { view: viewLabel(target) })}</Button>}
        <Stack direction="row" spacing={1}>
          {shown && navigation.back && <Button size="small" startIcon={<ArrowBackIcon />} onClick={() => { navigation.goBack(); setFolded(false); onClose() }}>{t('web.copilot.view.back')}</Button>}
          <Box sx={{ flex: 1 }} />
          <Button size="small" onClick={() => { setFolded(false); onClose() }}>{t('web.copilot.panel.close')}</Button>
          <Button size="small" variant="contained" startIcon={<AutoAwesomeIcon />} onClick={() => setFolded(false)}>{t('web.copilot.view.answer')}</Button>
        </Stack>
      </Box>
    )
  }

  return (
    <Box component="aside" aria-label={t('web.copilot.title')} sx={{ height: '100%', display: 'flex', flexDirection: 'column', bgcolor: 'background.paper' }}>
      <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center', minHeight: 66, px: 2, borderBottom: 1, borderColor: 'divider', flexShrink: 0 }}>
        <AutoAwesomeIcon color="primary" fontSize="small" />
        <Typography component="h2" sx={{ flex: 1, pl: 0.75, fontWeight: 700, fontSize: '.95rem' }}>{t('web.copilot.panel.title')}</Typography>
        {ready && chat.length > 0 && <Tooltip title={t('web.copilot.ai_chat_new')}><span><IconButton size="small" disabled={busy} aria-label={t('web.copilot.ai_chat_new')}
          onClick={() => { write(''); setChosenScenario(null); action.mutate({ kind: 'new', role, scenario }) }}><AddCommentOutlinedIcon fontSize="small" /></IconButton></span></Tooltip>}
        {ready && <Tooltip title={t('web.copilot.lock')}><IconButton size="small" aria-label={t('web.copilot.lock')} onClick={() => action.mutate({ kind: 'lock' })}>
          <LockIcon fontSize="small" /></IconButton></Tooltip>}
        <Tooltip title={t('web.copilot.panel.close')}><IconButton size="small" aria-label={t('web.copilot.panel.close')} onClick={onClose}><CloseIcon fontSize="small" /></IconButton></Tooltip>
      </Stack>

      <Box ref={log} sx={{ position: 'relative', flex: 1, overflowY: 'auto', px: 2, py: 2, overscrollBehavior: 'contain' }}>
        {!data ? (status.isError ? <Alert severity="error">{errorText(t, status.error, 10)}</Alert> : <LinearProgress />) : !data.configured ? (
          <Alert severity="warning">{t('web.copilot.ai_unconfigured')}</Alert>
        ) : data.locked ? (
          <Alert severity="warning">{t('web.copilot.ai_locked')}</Alert>
        ) : !data.unlocked ? (
          <Stack spacing={2}>
            <Typography variant="body2" color="text.secondary">{t('web.copilot.scope')}</Typography>
            <UnlockForm />
          </Stack>
        ) : (
          <Stack spacing={1.75}>
            {chat.length === 0 && !asked && (
              <Box className="copilot-turn">
                <Typography sx={{ fontWeight: 650, fontSize: '1.05rem', mb: 0.5 }}>{t('web.copilot.panel.welcome')}</Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>{t('web.copilot.panel.welcome_body')}</Typography>
                <Stack direction="row" sx={{ alignItems: 'center', gap: 1, mb: 1 }}>
                  <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>{t('web.copilot.suggested')}</Typography>
                  <ToggleButtonGroup size="small" exclusive value={role} aria-label={t('web.copilot.tool_role')}
                    onChange={(_, value: Role | null) => { if (value) { setRole(value); setClarify(null) } }}>
                    <ToggleButton value="PLANNER" sx={{ py: 0.25 }}>{t('web.copilot.role_planner')}</ToggleButton>
                    <ToggleButton value="BUYER" sx={{ py: 0.25 }}>{t('web.copilot.role_buyer')}</ToggleButton>
                  </ToggleButtonGroup>
                </Stack>
                <Stack spacing={0.75} sx={{ mb: 2 }}>
                  {data.suggestions.map((text) => (
                    <Button key={text} variant="outlined" color="inherit" onClick={() => suggest(text)}
                      sx={{ justifyContent: 'flex-start', textAlign: 'left', fontWeight: 500, borderColor: 'divider', px: 1.5, py: 1 }}>{text}</Button>
                  ))}
                </Stack>
                {/* O8 (Owner 2026-12-16): say up front what the Copilot can answer. */}
                <Typography variant="caption" component="div" color="text.secondary" data-testid="copilot-can-answer" sx={{ lineHeight: 1.6 }}>
                  {t('web.copilot.can_answer')} {t('web.copilot.scope')}</Typography>
              </Box>
            )}
            <Stack spacing={1.75} role="log" aria-live="polite">
              {chat.map((entry, i) => (
                <Stack key={`${i}-${entry.question}`} spacing={1.25}>
                  <UserBubble text={entry.question} />
                  <Box className="copilot-turn">
                    {entry.view_target && <ViewTargetCard target={entry.view_target} latest={i === chat.length - 1} navigation={navigation} onOpen={openView} />}
                    {entry.answer ? <AnswerView answer={entry.answer} />
                      : <RefusalView entry={entry} latest={i === chat.length - 1} onSuggest={suggest} onEdit={suggest} />}
                  </Box>
                </Stack>
              ))}
              {asked && chat.length === asked.after && <UserBubble text={asked.text} />}
              {clarify && !asked && <UserBubble text={clarify.question} />}
            </Stack>
            {busy && (
              <Stack direction="row" spacing={1.25} role="status" sx={{ alignItems: 'center' }}>
                <Stack direction="row" spacing={0.5} aria-hidden>{[0, 1, 2].map((n) => <Box key={n} className="copilot-dot"
                  sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: 'primary.main', animationDelay: `${n * 0.16}s` }} />)}</Stack>
                <Typography variant="caption" color="text.secondary">{t('web.copilot.thinking')}</Typography>
              </Stack>
            )}
            {clarify && !busy && (
              <Alert severity="info" icon={<HelpOutlineIcon />} className="copilot-turn">
                <Typography variant="body2" sx={{ mb: 1 }}>{clarify.prompt}</Typography>
                <Stack sx={{ gap: 0.75, alignItems: 'flex-start' }}>
                  {clarify.options.map((option) => (
                    <Button key={option.id} size="small" variant="outlined" sx={{ textAlign: 'left' }}
                      onClick={() => send({ term_id: clarify.term_id, option_id: option.id })}>{option.label}</Button>
                  ))}
                </Stack>
              </Alert>
            )}
            {notice && <Alert severity="error">{notice}</Alert>}
            {ask.isError && <Alert severity="error">{errorText(t, ask.error, data.max_turns)}</Alert>}
            {full && <Alert severity="warning">{t('web.copilot.ai_chat_full', { n: data.max_turns })}</Alert>}
          </Stack>
        )}
      </Box>

      {ready && data && (
        <Box sx={{ borderTop: 1, borderColor: 'divider', px: 2, pt: 1.25, pb: 'calc(10px + env(safe-area-inset-bottom))', flexShrink: 0 }}>
          <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', gap: 1, mb: 1 }}>
            <Tooltip title={t('web.copilot.panel.scenario_help')} placement="top-start">
              <Select size="small" variant="standard" disableUnderline value={scenario} disabled={busy} onChange={(event) => setChosenScenario(event.target.value)}
                inputProps={{ 'aria-label': t('web.copilot.panel.scenario') }} sx={{ fontSize: '.78rem', color: 'text.secondary', minWidth: 0 }}
                renderValue={(value) => t('web.copilot.panel.scenario_value', { scenario: scenarioLabel(value) })}>
                {scenarios.map((id) => <MenuItem key={id} value={id}>{scenarioLabel(id)}</MenuItem>)}
              </Select>
            </Tooltip>
            <FormControlLabel sx={{ mr: 0, '& .MuiFormControlLabel-label': { fontSize: '.78rem', color: 'text.secondary' } }}
              control={<Switch size="small" checked={navigation.auto} onChange={(_, on) => navigation.setAuto(on)} />} label={t('web.copilot.view.auto')} />
          </Stack>
          {pageScenario !== scenario && !(target && navigation.isHere(target)) && (
            <Chip size="small" variant="outlined" sx={{ mb: 1 }} onClick={() => setChosenScenario(pageScenario)}
              label={t('web.copilot.panel.use_page', { scenario: scenarioLabel(pageScenario) })} />
          )}
          <Box component="form" onSubmit={(event) => { event.preventDefault(); send() }}>
            <TextField multiline fullWidth maxRows={5} size="small" placeholder={t('web.copilot.panel.placeholder')}
              value={question} onChange={(event) => write(event.target.value)} inputRef={input}
              onKeyDown={(event) => {
                // Enter also confirms a word of a Chinese input method; only a plain Enter sends.
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send() }
              }}
              slotProps={{ htmlInput: { maxLength: 500, 'aria-label': t('web.copilot.ai_question') },
                input: { sx: { borderRadius: 3, pr: 0.75, alignItems: 'flex-end', fontSize: { xs: '1rem', lg: '.875rem' } }, endAdornment: (
                  <IconButton type="submit" color="primary" size="small" aria-label={t('web.copilot.ai_ask_live')}
                    disabled={full || busy || !(question.trim() || clarify)}><SendIcon fontSize="small" /></IconButton>) } }} />
          </Box>
          <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.75, fontSize: '.68rem', lineHeight: 1.45 }}>
            {chat.length > 0 && `${t('web.copilot.panel.count', { n: chat.length, max: data.max_turns })} · `}{t('web.copilot.panel.may_err')}
          </Typography>
        </Box>
      )}
    </Box>
  )
}
