import { QueryClient } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { setLocale } from '../i18n'
import { mockFetch } from '../test/fetchMock'

const A = '/api/spec/admin', GLASS = `${A}/materials/SOLAR_GLASS`
const first = { version: 1, reason: 'Imported from the shipped register', changed_by: 'SpecGuard', changed_at: '2026-12-24T08:00:00+00:00', restored_from: null }
const second = { version: 2, reason: '新圖面', changed_by: '小陳', changed_at: '2026-12-24T09:00:00+00:00', restored_from: null }
const glass = {
  code: 'SOLAR_GLASS', label: 'Solar glass', label_zh: '光伏玻璃', variants: { FRONT_AR: 'Front glass', REAR: 'Rear glass' }, version: 1, versions: [first],
  items: [
    { ctq_id: 'GL.THICKNESS', name: 'Thickness', name_zh: '厚度', critical: true, shape: 'NOMINAL_TOL', unit: 'mm', names_en: ['Thickness'], names_zh: ['厚度'], limits: { FRONT_AR: { nominal: '2.0', tol: '0.15' }, REAR: { nominal: '2.0', tol: '0.15' } } },
    { ctq_id: 'GL.IRON', name: 'Iron oxide content', name_zh: '铁含量', critical: false, shape: 'MAX', unit: 'ppm', names_en: ['Fe2O3'], names_zh: [], limits: { FRONT_AR: { upper: '120' }, REAR: { upper: '120' } } },
  ],
}
const effect = { changed: ['GL.THICKNESS'], documents: 2, blocked: false, effects: [{ file: 'glass.pdf', ctq_id: 'GL.THICKNESS', before: 'PASS', after: 'FAIL', edited: true }] }
const failure = (status: number, code: string) => () => Response.json({ error: { code } }, { status })

function open(overrides: Record<string, () => Response> = {}, unlocked = true, path = '/specguard/settings') {
  const fetch = mockFetch({
    'GET /api/spec/session': () => Response.json({ csrf_token: 't', new: false, idle_hours: 4 }),
    [`GET ${A}`]: () => Response.json({ configured: true, unlocked, until: null }),
    [`POST ${A}/unlock`]: () => Response.json({ configured: true, unlocked: true, until: 1 }),
    [`GET ${A}/materials`]: () => Response.json([{ ...first, code: 'SOLAR_GLASS', label: 'Solar glass', label_zh: '光伏玻璃', items: 2 }]),
    [`GET ${GLASS}`]: () => Response.json(glass),
    [`POST ${GLASS}/check`]: () => Response.json(effect),
    [`POST ${GLASS}`]: () => Response.json({ ...glass, version: 2, versions: [second, first] }),
    ...overrides,
  })
  window.history.pushState({}, '', path)
  render(<App queryClient={new QueryClient({ defaultOptions: { queries: { retry: false } } })} />)
  const sent = (url: string) => fetch.mock.calls.filter(([u, i]) => String(u) === url && i?.method === 'POST').map(([, i]) => JSON.parse(String(i!.body)))
  return { sent }
}

beforeEach(() => setLocale('zh-TW'))

describe('material settings', () => {
  it('asks for the administrator password first', async () => {
    const user = userEvent.setup()
    const { sent } = open({}, false)
    await user.type(await screen.findByLabelText(/管理員密碼/), 'secret')
    expect(screen.queryByText('買方要求')).toBeNull()
    await user.click(screen.getByRole('button', { name: '進入設定' }))
    expect(await screen.findByRole('button', { name: '修改「厚度」' })).toBeInTheDocument()
    expect(sent(`${A}/unlock`)).toEqual([{ password: 'secret' }])
  })

  it('takes a different tolerance for each side', async () => {
    const user = userEvent.setup()
    const { sent } = open()
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    const dialog = await screen.findByRole('dialog')
    const front = within(within(dialog).getByRole('group', { name: 'Front glass' }))
    await user.click(front.getByRole('checkbox', { name: /上下誤差不同/ }))
    await user.clear(front.getByLabelText(/上誤差/))
    await user.type(front.getByLabelText(/上誤差/), '0.3')
    await user.click(within(dialog).getByRole('button', { name: '試算影響' }))
    await waitFor(() => expect(sent(`${GLASS}/check`)).toMatchObject([{ items: [{ limits: { FRONT_AR: { tol_plus: '0.3', tol_minus: '0.15' }, REAR: { tol: '0.15' } } }] }]))
  })

  it('shows the effect of a change on request, saves it with Done and says so', async () => {
    const user = userEvent.setup()
    const { sent } = open()
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    const dialog = await screen.findByRole('dialog')
    const front = within(within(dialog).getByRole('group', { name: 'Front glass' })).getByLabelText(/標準值/)
    await user.clear(front)
    await user.type(front, '3.2')
    await user.type(within(dialog).getByLabelText('中文名稱'), '玻璃厚度') // leaving the field adds the name
    await user.click(within(dialog).getByRole('button', { name: '試算影響' }))
    expect(await screen.findByText('glass.pdf，厚度：合格 → 不合格')).toBeInTheDocument()
    const edit = { ctq_id: 'GL.THICKNESS', critical: true, names_en: ['Thickness'], names_zh: ['厚度', '玻璃厚度'], unusual_ok: false,
      limits: { FRONT_AR: { nominal: '3.2', tol: '0.15' }, REAR: { nominal: '2.0', tol: '0.15' } } }
    expect(sent(`${GLASS}/check`)).toEqual([{ expected_version: 1, items: [edit] }])
    expect(within(dialog).getByText(/目前只是試算/)).toBeInTheDocument()
    expect(sent(GLASS)).toEqual([])
    const save = within(dialog).getByRole('button', { name: '完成' })
    expect(save).toBeDisabled()
    await user.type(screen.getByLabelText(/修改人/), '小陳')
    await user.type(screen.getByLabelText(/修改原因/), '新圖面')
    await user.click(save)
    expect(await screen.findByText('✓ 設定已完成')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(sent(GLASS)).toEqual([{ expected_version: 1, items: [edit], actor: '小陳', reason: '新圖面' }])
    expect(screen.getByRole('button', { name: '恢復這一版' })).toBeInTheDocument()
  })

  it('does not offer to save a change that affects another item', async () => {
    const user = userEvent.setup()
    open({ [`POST ${GLASS}/check`]: () => Response.json({ ...effect, blocked: true }) })
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: '試算影響' }))
    expect(await screen.findByText(/會影響沒有修改的項目，因此不能儲存/)).toBeInTheDocument()
    await user.type(screen.getByLabelText(/修改人/), '小陳')
    expect(screen.getByRole('button', { name: '完成' })).toBeDisabled()
    await user.type(screen.getAllByLabelText(/標準值/)[0], '1') // another value: no longer blocked
    expect(screen.getByRole('button', { name: '完成' })).toBeEnabled()
  })

  it('changes nothing on Cancel', async () => {
    const user = userEvent.setup()
    const { sent } = open()
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: '取消' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(sent(GLASS)).toEqual([])
    expect(screen.queryByText(/設定已完成/)).toBeNull()
  })

  it('explains an unusual limit in the dialog and lets the person confirm it', async () => {
    const user = userEvent.setup()
    open({ [`POST ${GLASS}/check`]: failure(422, 'setting_unusual') })
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).queryByLabelText('我確認這個數值沒有寫錯')).toBeNull()
    await user.click(within(dialog).getByRole('button', { name: '試算影響' }))
    expect(await within(dialog).findByLabelText('我確認這個數值沒有寫錯')).not.toBeChecked()
  })

  it('is hidden when the service has no settings', async () => {
    open({ [`GET ${A}`]: failure(404, 'not_found') })
    expect(await screen.findByText('材料設定目前沒有開放。')).toBeInTheDocument()
  })
})

describe('accounts', () => {
  const visitor = { client_id: 'c1', nonce: 'n1', email: null }
  const accounts = (now: () => object) => ({
    'GET /api/spec/account': () => Response.json(now()),
    [`GET ${A}`]: () => Response.json({ configured: true, unlocked: true, until: null }),
  })

  it('starts blank for a visitor, loads the examples on request and asks for no name', async () => {
    const user = userEvent.setup()
    let loaded = false
    const { sent } = open({
      ...accounts(() => visitor),
      [`GET ${A}/materials`]: () => Response.json(loaded ? [{ ...first, code: 'SOLAR_GLASS', label: 'Solar glass', label_zh: '光伏玻璃', items: 2 }] : []),
      [`GET ${A}/setup-options`]: () => Response.json({ units: ['mm'], ai: false, ai_after_sign_in: true }),
      [`GET ${A}/setups`]: () => Response.json([]),
      [`GET ${A}/questions`]: () => Response.json([]),
      [`POST ${A}/examples`]: () => { loaded = true; return Response.json([]) },
    })
    expect(await screen.findByText(/您尚未登入，這裡的設定閒置 4 小時後會刪除/)).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: '載入範例材料' }))
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).queryByLabelText(/修改人/)).toBeNull()
    await user.click(within(dialog).getByRole('button', { name: '完成' }))
    await screen.findByText('✓ 設定已完成')
    expect(sent(GLASS)[0]).toMatchObject({ actor: '訪客', reason: '未填寫原因' })
  })

  it('signs in with the answer of Google, and says when the account is refused', async () => {
    let answer: (r: { credential: string }) => void = () => {}
    const initialize = vi.fn((o: { callback: typeof answer }) => { answer = o.callback })
    vi.stubGlobal('google', { accounts: { id: { initialize, renderButton: vi.fn(), disableAutoSelect: vi.fn() } } })
    let email: string | null = null, allowed = false
    const { sent } = open({
      ...accounts(() => ({ ...visitor, email })),
      'POST /api/spec/account/sign-in': () => { if (!allowed) return failure(403, 'account_not_allowed')(); email = 'me@example.com'; return Response.json({ ...visitor, email }) },
    })
    await waitFor(() => expect(initialize).toHaveBeenCalledWith(expect.objectContaining({ client_id: 'c1', nonce: 'n1' })))
    answer({ credential: 'token-1' })
    expect(await screen.findByText(/這個帳號不能登入/)).toBeInTheDocument()
    allowed = true
    answer({ credential: 'token-2' })
    await userEvent.setup().click(await screen.findByRole('button', { name: '帳號選單' }))
    expect(await screen.findByText('me@example.com')).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: '登出' })).toBeInTheDocument()
    expect(sent('/api/spec/account/sign-in')).toEqual([{ credential: 'token-1' }, { credential: 'token-2' }])
    vi.unstubAllGlobals()
  })

  it('goes back to the start after signing out, also from an open draft', async () => {
    vi.stubGlobal('google', { accounts: { id: { initialize: vi.fn(), renderButton: vi.fn(), disableAutoSelect: vi.fn() } } })
    const user = userEvent.setup()
    let email: string | null = 'me@example.com'
    const draft = { id: 's1', name: '背板', name_en: '', name_zh: '背板', created_at: first.changed_at, files: [], items: [], dropped: [], ai: null }
    open({
      ...accounts(() => ({ ...visitor, email })),
      'POST /api/spec/account/sign-out': () => { email = null; return Response.json(visitor) },
      'GET /api/spec/config': () => Response.json({ families: {}, samples: [], genres: [], max_mb: 10, max_pages: 60 }),
      'GET /api/spec/cases': () => Response.json([]),
      [`GET ${A}/materials`]: () => Response.json([]),
      [`GET ${A}/setup-options`]: () => Response.json({ units: ['mm'], ai: email !== null, ai_after_sign_in: email === null }),
      [`GET ${A}/setups`]: () => Response.json(email ? [draft] : []),
      [`GET ${A}/setups/s1`]: () => Response.json(draft),
      [`GET ${A}/questions`]: () => Response.json([]),
    })
    await user.click(await screen.findByRole('button', { name: '繼續設定' }))
    expect(await screen.findByRole('heading', { name: /新增材料：背板/ })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '帳號選單' }))
    await user.click(await screen.findByRole('menuitem', { name: '登出' }))
    expect(await screen.findByText('還沒有材料設定')).toBeInTheDocument()
    expect(window.location.pathname).toBe('/specguard')
    expect(screen.queryByText(/背板/)).toBeNull()
    await user.click(await screen.findByRole('link', { name: '材料設定（新增或修改材料）' }))
    expect(await screen.findByRole('button', { name: '載入範例材料' })).toBeInTheDocument()
    expect(screen.queryByText(/背板/)).toBeNull()
    vi.unstubAllGlobals()
  })
})
