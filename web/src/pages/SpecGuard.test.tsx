import { QueryClient } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import i18n, { setLocale } from '../i18n'
import en from '../locales/specguard.en.json'
import zh from '../locales/specguard.zh-TW.json'
import { mockFetch } from '../test/fetchMock'
import fixture from '../test/fixtures/specguard.json' // answers of the real service for one SYNTHETIC sample

const { waiting, result } = fixture
const S = '/api/spec'

function open(path: string, overrides: Record<string, () => Response> = {}) {
  let added = false
  const fetch = mockFetch({
    [`GET ${S}/session`]: () => Response.json(fixture.session),
    [`GET ${S}/config`]: () => Response.json(fixture.config),
    [`GET ${S}/cases`]: () => Response.json(added ? [waiting] : []),
    [`POST ${S}/samples/junction-box-data-sheet`]: () => { added = true; return Response.json(waiting, { status: 201 }) },
    [`POST ${S}/cases/${waiting.case_id}/material`]: () => Response.json(result),
    ...overrides,
  })
  window.history.pushState({}, '', path)
  const { unmount } = render(<App queryClient={new QueryClient({ defaultOptions: { queries: { retry: false } } })} />)
  const calls = () => fetch.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${String(url).split('?')[0]}`)
  return { fetch, calls, unmount }
}
const failure = (status: number, code: string) => () => Response.json({ error: { code } }, { status })

beforeEach(() => {
  setLocale('zh-TW')
  Element.prototype.scrollIntoView = vi.fn() // not in jsdom
})

describe('SpecGuard rules version', () => {
  it('leads from a sample to the results, and extracts only after the confirmation', async () => {
    const user = userEvent.setup()
    const { fetch, calls } = open('/specguard')
    await user.click(await screen.findByRole('button', { name: /接線盒.*產品規格書.*1 頁/ }))
    expect(await screen.findByText('這份文件是哪一種原物料？')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '確認材料' }))
    const table = await screen.findByRole('table')
    expect(within(table).getAllByRole('row')).toHaveLength(result.findings.length + 1)
    expect(within(within(table).getAllByRole('row')[1]).getAllByText('不合格').length).toBeGreaterThan(0) // failures first
    const sent = fetch.mock.calls.find(([url]) => String(url).endsWith('/material'))![1]!
    expect(new Headers(sent.headers).get('X-CSRF-Token')).toBe('tok')
    expect(JSON.parse(String(sent.body))).toMatchObject({ expected_seq: waiting.seq, product: waiting.suggested.product })
    expect(calls().filter((c) => !c.includes(S))).toEqual([]) // the planning API is not needed
  })

  it('needs the confirmation that a file is not confidential before it is sent', async () => {
    const user = userEvent.setup()
    const { fetch, calls } = open('/specguard', { [`POST ${S}/cases`]: failure(422, 'too_complex') })
    const form = await screen.findByRole('form', { name: '上傳文件' })
    expect(within(form).queryByRole('combobox')).not.toBeInTheDocument()
    await user.upload(within(form).getByLabelText('選擇檔案'), new File(['a'], 'a.csv'))
    const send = within(form).getByRole('button', { name: '上傳' })
    expect(send).toBeDisabled()
    await user.click(within(form).getByRole('checkbox'))
    await user.click(send)
    expect(await screen.findByText(/讀取太久/)).toBeInTheDocument()
    expect(calls()).toContain(`POST ${S}/cases`)
    expect(String(fetch.mock.calls.find(([url]) => String(url).includes('/cases?'))?.[0])).not.toContain('data_origin')
  })

  it('opens a new workspace and says so when the old one was deleted', async () => {
    const user = userEvent.setup()
    const { calls } = open('/specguard', { [`POST ${S}/samples/junction-box-data-sheet`]: failure(401, 'session_required') })
    await user.click(await screen.findByRole('button', { name: /接線盒.*產品規格書.*1 頁/ }))
    expect(await screen.findByText(/暫存區已過期/)).toBeInTheDocument()
    await waitFor(() => expect(calls().filter((c) => c === `GET ${S}/session`)).toHaveLength(2))
  })

  it('shows that the service is not reachable', async () => {
    open('/specguard', { [`GET ${S}/session`]: () => Response.json({ detail: 'API_ORIGIN_NOT_CONFIGURED' }, { status: 502 }) })
    expect(await screen.findByText(/連不到檢測服務/)).toBeInTheDocument()
  })
})

describe('SpecGuard AI version', () => {
  const { ai } = fixture, id = ai.waiting.case_id
  const routes = (more: Record<string, () => Response> = {}) => ({
    [`GET ${S}/ai`]: () => Response.json(ai.locked),
    [`POST ${S}/ai/unlock`]: () => Response.json(ai.unlocked),
    [`POST ${S}/samples/frame-standard`]: () => Response.json(ai.waiting, { status: 201 }),
    [`POST ${S}/cases/${id}/material`]: () => Response.json(ai.result),
    [`GET ${S}/cases/${id}/ai`]: () => Response.json(ai.plan),
    [`POST ${S}/cases/${id}/ai`]: () => Response.json(ai.reply),
    [`POST ${S}/cases/${id}/ai/accept`]: () => Response.json(ai.accepted),
    ...more,
  })
  const openDocument = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.type(await screen.findByLabelText(/AI 存取密碼/), 'local-demo')
    await user.click(screen.getByRole('button', { name: '解鎖' }))
    await user.click(await screen.findByRole('button', { name: /鋁框.*產品型錄.*8 頁/ }))
    await user.click(await screen.findByRole('button', { name: '確認材料' }))
  }

  it('leads from the password to a value that a person accepted, warning by warning', async () => {
    const user = userEvent.setup()
    const { fetch, calls } = open('/specguard/ai', routes())
    await openDocument(user)
    const run = await screen.findByRole('button', { name: '請 AI 找這些項目' })
    expect(screen.getByText(/不產生費用/)).toBeInTheDocument()
    expect(calls()).not.toContain(`POST ${S}/cases/${id}/ai`) // nothing runs by itself
    await user.click(run)
    expect(await screen.findByText('AI 建議 9 項，擋下 1 項，未找到 1 項')).toBeInTheDocument()
    await user.click(within(screen.getByRole('table')).getByRole('button', { name: '韋氏硬度' }))
    const form = await screen.findByRole('form', { name: 'AI 建議' })
    expect(within(form).getByText('≥ 9')).toBeInTheDocument()
    expect(within(form).getByLabelText('AI 引用的原文')).toHaveTextContent('We ship goods with 9 min.')
    // The page opens large, with the same mark and quote, and closes again.
    await user.click(within(form).getByRole('button', { name: '放大原文' }))
    const large = await screen.findByRole('dialog', { name: /第 2 頁/ })
    expect(within(large).getByTestId('sg-mark')).toBeInTheDocument()
    expect(within(large).getByText(/We ship goods with 9 min\./)).toBeInTheDocument()
    await user.click(within(large).getByRole('button', { name: '放大' }))
    expect(within(large).getByText('125%')).toBeInTheDocument()
    await user.click(within(large).getByRole('button', { name: '關閉' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    const boxes = within(form).getAllByRole('checkbox')
    expect(boxes).toHaveLength(4)
    expect(boxes.at(-1)).toHaveAccessibleName(/程式不認得的字/) // the weak ones are last
    const accept = within(form).getByRole('button', { name: '採用這個數值' })
    for (const box of boxes) { expect(accept).toBeDisabled(); await user.click(box) }
    await user.type(within(form).getByLabelText(/覆核理由/), '已看原文')
    await user.click(accept)
    expect(await screen.findByText(/只用規則 0／12，加上已採用的 AI 建議 1／12/)).toBeInTheDocument()
    expect((await screen.findAllByText(/採用 AI 建議/)).length).toBeGreaterThan(0)
    expect(screen.getByLabelText('AI 引用的原文')).toBeInTheDocument() // the source stays visible
    const sent = JSON.parse(String(fetch.mock.calls.find(([url]) => String(url).endsWith('/accept'))![1]!.body))
    expect(sent).toMatchObject({ ctq_id: 'AF.HARDNESS', reason: '已看原文', expected_seq: ai.result.seq })
    expect(sent.confirmed_warnings.sort()).toEqual(ai.reply.items.find((i) => i.ctq_id === 'AF.HARDNESS')!.warnings.map((w) => w.code).sort())
  })

  it('shows a refused answer with its reason and without a way to accept it', async () => {
    const user = userEvent.setup()
    open('/specguard/ai', routes({ [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, result: ai.reply }) }))
    await openDocument(user)
    await user.click(within(await screen.findByRole('table')).getByRole('button', { name: '陽極氧化膜厚' }))
    expect(await screen.findByText('AI 回答「16 μm min.」，但程式沒有接受。')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '採用這個數值' })).not.toBeInTheDocument()
  })

  it('names the maximum cost and the receiver before a paid run', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: true }
    open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live), [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 1, max_usd: 0.0123 }),
      [`POST ${S}/cases/${id}/ai`]: failure(429, 'ai_budget') }))
    await openDocument(user)
    expect(await screen.findByText(/送到 OpenAI（gpt-6-luna），費用最多 US\$0.0123/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '請 AI 找這些項目' }))
    expect(await screen.findByText(/已達費用上限/)).toBeInTheDocument()
  })

  it('sends an own document only after the visitor agreed', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: true }
    const { fetch, calls } = open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live),
      [`POST ${S}/cases`]: () => Response.json(ai.waiting, { status: 201 }),
      [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 1, max_usd: 0.004, consent_required: true }) }))
    await user.type(await screen.findByLabelText(/AI 存取密碼/), 'local-demo')
    await user.click(screen.getByRole('button', { name: '解鎖' }))
    const form = await screen.findByRole('form', { name: '上傳文件' })
    await user.upload(within(form).getByLabelText('選擇檔案'), new File(['a'], 'a.csv'))
    await user.click(within(form).getByRole('checkbox'))
    await user.click(within(form).getByRole('button', { name: '上傳' }))
    await user.click(await screen.findByRole('button', { name: '確認材料' }))
    const run = await screen.findByRole('button', { name: '請 AI 找這些項目' })
    expect(run).toBeDisabled()
    await user.click(screen.getByRole('checkbox', { name: /同意把文件文字送給 OpenAI/ }))
    expect(calls()).not.toContain(`POST ${S}/cases/${id}/ai`)
    await user.click(run)
    expect(await screen.findByText('AI 建議 9 項，擋下 1 項，未找到 1 項')).toBeInTheDocument()
    const sent = fetch.mock.calls.find(([url, init]) => String(url).endsWith(`/cases/${id}/ai`) && init?.method === 'POST')![1]!
    expect(JSON.parse(String(sent.body))).toMatchObject({ consent: true })
  })

  it('says when a sample shows a stored reply because the AI could not answer', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: false }
    open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live),
      [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 1, stored_sample: true }),
      [`POST ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.reply, stored_because: 'BUDGET_EXCEEDED' }) }))
    await openDocument(user)
    await user.click(await screen.findByRole('button', { name: '請 AI 找這些項目' }))
    expect(await screen.findByText(/額度已用完，以下是這份範例先前存好的真實回答/)).toBeInTheDocument()
  })

  it('says why a document is not sent, and that a password is wrong', async () => {
    const user = userEvent.setup()
    const first = open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: failure(401, 'ai_wrong_password') }))
    await user.type(await screen.findByLabelText(/AI 存取密碼/), 'x')
    await user.click(screen.getByRole('button', { name: '解鎖' }))
    expect(await screen.findByText('密碼不正確。')).toBeInTheDocument()
    first.unmount()
    open('/specguard/ai', routes({ [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, open_items: 0, not_sent: 'ORIGIN_NOT_APPROVED' }) }))
    await openDocument(user)
    expect(await screen.findByText(/來源未經確認，不會送給 AI。/, { selector: '.MuiAlert-message' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '請 AI 找這些項目' })).not.toBeInTheDocument()
  })

  it('offers the same standard documents in both versions', async () => {
    const names = async (path: string) => {
      const view = open(path, routes())
      const found = within(await screen.findByRole('region', { name: '標準範例' })).getAllByRole('button').map((b) => b.textContent)
      view.unmount()
      return found
    }
    const rules = await names('/specguard')
    expect(rules).toHaveLength(5) // one per material
    expect(await names('/specguard/ai')).toEqual(rules)
  })

  it('says that it is not available when the service has no AI', async () => {
    open('/specguard/ai', routes({ [`GET ${S}/ai`]: () => Response.json({ ...ai.locked, configured: false, mode: null }) }))
    expect(await screen.findByText('AI 輔助版目前沒有開放。')).toBeInTheDocument()
    expect(screen.queryByLabelText(/AI 存取密碼/)).not.toBeInTheDocument()
  })
})

it('has every text in both languages, except material and item names that the service gives in English', () => {
  const needed = Object.keys(zh).filter((k) => !k.startsWith('sg.ctq.') && !k.startsWith('sg.family.'))
  expect(Object.keys(en).sort()).toEqual(needed.sort())
  expect(i18n.exists('sg.title')).toBe(true)
  vi.unstubAllGlobals()
})
