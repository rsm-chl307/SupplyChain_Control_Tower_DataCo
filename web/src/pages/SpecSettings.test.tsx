import { QueryClient } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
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

  it('tries a change, shows its effect and saves it as a new version with name and reason', async () => {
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
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    const save = screen.getByRole('button', { name: '儲存為新版本' })
    expect(save).toBeDisabled()
    await user.type(screen.getByLabelText(/修改人/), '小陳')
    await user.type(screen.getByLabelText(/修改原因/), '新圖面')
    await user.click(save)
    expect(await screen.findByText('已儲存第 2 版。新的檢測會採用這個版本。')).toBeInTheDocument()
    expect(sent(GLASS)).toEqual([{ expected_version: 1, items: [edit], actor: '小陳', reason: '新圖面' }])
    expect(screen.getByRole('button', { name: '恢復這一版' })).toBeInTheDocument()
  })

  it('does not offer to save a change that affects another item', async () => {
    const user = userEvent.setup()
    open({ [`POST ${GLASS}/check`]: () => Response.json({ ...effect, blocked: true }) })
    await user.click(await screen.findByRole('button', { name: '修改「厚度」' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: '試算影響' }))
    expect(await screen.findByText(/會影響沒有修改的項目，因此不能儲存/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '儲存為新版本' })).toBeNull()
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
