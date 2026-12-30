import { QueryClient } from '@tanstack/react-query'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import App from '../App'
import { setLocale } from '../i18n'
import { mockFetch } from '../test/fetchMock'

const A = '/api/spec/admin', S = `${A}/setups/s1`
const version = { version: 1, reason: '新材料', changed_by: '小陳', changed_at: '2026-12-24T08:00:00+00:00', restored_from: null }
const needed = { documents: 10, suppliers: 3, readings: 50, critical: 5 }
const sheet = {
  code: 'BACKSHEET', label: 'Backsheet', label_zh: '背板', variants: { STANDARD: 'Backsheet' }, version: 1, versions: [version],
  items: [{ ctq_id: 'BA.THICKNESS', name: 'Thickness', name_zh: '厚度', critical: true, shape: 'NOMINAL_TOL', unit: 'mm', names_en: ['Thickness'], names_zh: ['厚度'], limits: { STANDARD: { nominal: '0.3', tol: '0.03' } } }],
  trial: { documents: 1, suppliers: 1, readings: 2, critical: 0, wrong: 0, needed, can_finish: false },
}
const item = { name_en: 'Thickness', name_zh: '厚度', shape: 'NOMINAL_TOL', unit: 'mm', other_unit: '', critical: false, unusual_ok: false, limit_confirmed: false,
  limits: { nominal: '0.3', tol: '0.03' }, limit_source: { file: 'own.pdf', page: 2, quote: 'Thickness 0.30 ± 0.03 mm' },
  names: [{ text: 'Overall gauge', source: { file: 'bs.pdf', page: 1, quote: 'Overall gauge 0.30' }, answer: null }, { text: 'Caliper', source: null, answer: null }] }
const peel = { ...item, name_en: 'Peel strength', name_zh: '剝離強度', shape: 'MIN', unit: 'N/cm', limits: null, limit_source: null, names: [] }
const draft = { id: 's1', name: '背板', name_en: '', name_zh: '背板', created_at: version.changed_at, files: [], items: [], dropped: [], ai: null }
const file = { name: 'bs.pdf', kind: 'SUPPLIER_DATASHEET', stored: 'f1.pdf', readable: true }
const proposed = { ...draft, name_en: 'Backsheet', files: [file], items: [item, peel], ai: { model: 'm', usd: 0.001, documents: 1 } }
const question = { id: 'q1', material: 'BACKSHEET', label: 'Backsheet', label_zh: '背板', item: 'Thickness', item_zh: '厚度', name: 'Film thickness', file: 'x.pdf', quote: 'Film thickness 0.3' }

function open(overrides: Record<string, () => Response> = {}) {
  const fetch = mockFetch({
    'GET /api/spec/session': () => Response.json({ csrf_token: 't', new: false, idle_hours: 4 }),
    [`GET ${A}`]: () => Response.json({ configured: true, unlocked: true, until: null }),
    [`GET ${A}/materials`]: () => Response.json([{ ...version, code: 'BACKSHEET', label: 'Backsheet', label_zh: '背板', items: 1 }]),
    [`GET ${A}/materials/BACKSHEET`]: () => Response.json(sheet),
    [`GET ${A}/setup-options`]: () => Response.json({ units: ['mm', 'N/cm', '1'], ai: true }),
    [`GET ${A}/setups`]: () => Response.json([]),
    [`GET ${A}/questions`]: () => Response.json([]),
    [`POST ${A}/setups`]: () => Response.json(draft, { status: 201 }),
    [`PUT ${S}`]: () => Response.json(draft),
    [`POST ${S}/propose`]: () => Response.json(proposed),
    ...overrides,
  })
  window.history.pushState({}, '', '/specguard/settings')
  render(<App queryClient={new QueryClient({ defaultOptions: { queries: { retry: false } } })} />)
  const sent = (method: string, url: string) => fetch.mock.calls.filter(([u, i]) => String(u) === url && i?.method === method).map(([, i]) => (i?.body ? JSON.parse(String(i.body)) : null))
  return { sent }
}

beforeEach(() => setLocale('zh-TW'))

describe('a new material', () => {
  it('leads from a name to the trial, with every answer given by a person', async () => {
    const user = userEvent.setup()
    const { sent } = open({
      [`POST ${S}/check`]: () => Response.json({ code: 'BACKSHEET', items: 2, blocked: false, read: 1, documents: [{ file: 'bs.pdf', read: 1, unclear: [{ ctq_id: 'BA.PEEL', name: 'Peel strength', name_zh: '剝離強度' }], missing: [{ ctq_id: 'BA.X', name: 'Shrinkage', name_zh: '熱收縮率' }] }], readings: [{ file: 'bs.pdf', ctq_id: 'BA.THICKNESS', name: 'Thickness', name_zh: '厚度', unit: 'mm', value: { comparator: 'NOMINAL_TOL', nominal: '0.3', tol_plus: '0.02', tol_minus: '0.02' }, page: 1, quote: 'Overall gauge 0.30 ± 0.02' }] }),
      [`POST ${S}/start`]: () => Response.json(sheet),
    })
    await user.click(await screen.findByRole('button', { name: '新增材料' }))
    await user.type(screen.getByLabelText(/材料名稱/), '背板')
    await user.click(screen.getByRole('button', { name: '開始設定' }))
    const askAi = await screen.findByRole('button', { name: '由 AI 建議檢測項目' })
    expect(screen.getByText('如果沒有上傳文件，AI 會依一般知識建議。')).toBeInTheDocument()
    await user.click(askAi)

    const next = async () => user.click(screen.getByRole('button', { name: '下一步' }))
    const thickness = await screen.findByRole('group', { name: '厚度' })
    expect(within(thickness).getByText('own.pdf 第 2 頁「Thickness 0.30 ± 0.03 mm」')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '下一步' })).toBeDisabled()
    await user.click(within(thickness).getByLabelText('我已核對，要求正確'))
    const second = screen.getByRole('group', { name: '剝離強度' })
    expect(within(second).getByText(/AI 不會提供要求數值/)).toBeInTheDocument()
    await user.type(within(second).getByLabelText(/至少/), '40')
    await next()

    const gauge = await screen.findByRole('radiogroup', { name: '「Overall gauge」就是「厚度」嗎？' })
    expect(screen.getByText('由 AI 建議，您提供的文件中沒有出現。')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '下一步' })).toBeDisabled()
    await user.click(within(gauge).getByLabelText('是'))
    await user.type(screen.getByLabelText('補充「厚度」的其他名稱'), '厚さ{Enter}')
    await user.click(within(screen.getByRole('radiogroup', { name: /Caliper/ })).getByLabelText('不確定'))
    await next()

    await user.type(await screen.findByLabelText('產品型號（bs.pdf）'), 'BS-100')
    await user.click(screen.getByRole('button', { name: '檢查設定' }))
    expect(await screen.findByText('0.3 ± 0.02 mm', { exact: false })).toBeInTheDocument()
    expect(screen.getByText(/找到但無法確定數值.*剝離強度/)).toBeInTheDocument()
    expect(screen.getByText(/沒有找到.*熱收縮率/)).toBeInTheDocument()
    expect(sent('POST', `${S}/check`)).toEqual([{ products: { 'f1.pdf': 'BS-100' } }])
    await user.type(screen.getByLabelText(/修改人/), '小陳')
    await user.type(screen.getByLabelText(/新增原因/), '新材料')
    const start = screen.getByRole('button', { name: '完成並啟用' })
    expect(start).toBeDisabled()
    await user.click(screen.getByLabelText('我已對照文件，以上讀取結果正確'))
    await user.click(start)
    expect(await screen.findByText('新材料的確認進度')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '改為自動判定' })).toBeNull()
    expect(screen.getByText(/✓ 設定已完成/)).toBeInTheDocument()
    expect(screen.getByText(/小陳：新材料/)).toBeInTheDocument()
    const saved = sent('PUT', S).at(-1)
    expect(saved.items[0].names.map((n: { answer: string }) => n.answer)).toEqual(['YES', 'LATER', 'YES'])
    expect(saved.items[1]).toMatchObject({ limits: { lower: '40' }, limit_confirmed: true })
  })

  it('sends documents to the AI only after consent, and names the item of an error', async () => {
    const user = userEvent.setup()
    open({
      [`GET ${A}/setups`]: () => Response.json([{ id: 's1', name: '背板', created_at: version.changed_at }]),
      [`GET ${S}`]: () => Response.json({ ...draft, files: [file] }),
      [`PUT ${S}`]: () => Response.json({ error: { code: 'setup_unit', details: [{ item: '厚度' }] } }, { status: 422 }),
    })
    await user.click(await screen.findByRole('button', { name: '繼續設定' }))
    const ask = await screen.findByRole('button', { name: '由 AI 建議檢測項目' })
    expect(ask).toBeDisabled()
    await user.click(screen.getByLabelText(/我同意把文件文字送給 OpenAI/))
    expect(ask).toBeEnabled()
    await user.click(screen.getByRole('button', { name: '自行填寫' }))
    expect(await screen.findByText('厚度：系統還無法讀取這個單位。')).toBeInTheDocument()
  })

  it('says what is missing, and lets a person confirm a typed limit again after a new unit', async () => {
    const user = userEvent.setup()
    open({
      [`GET ${A}/setups`]: () => Response.json([{ id: 's1', name: '背板', created_at: version.changed_at }]),
      [`GET ${S}`]: () => Response.json({ ...draft, items: [item, { ...peel, unit: '' }, { ...peel, name_zh: '厚度範圍', shape: 'RANGE', unit: 'mm' }] }),
    })
    await user.click(await screen.findByRole('button', { name: '繼續設定' }))
    const next = await screen.findByRole('button', { name: '下一步' })
    expect(screen.getByText('填寫材料英文名稱')).toBeInTheDocument()
    await user.type(screen.getByLabelText(/材料英文名稱/), 'Backsheet')
    expect(screen.queryByText('填寫材料英文名稱')).toBeNull()

    expect(screen.getByText('1. 厚度：勾選「我已核對，要求正確」')).toBeInTheDocument()
    await user.click(within(screen.getByRole('group', { name: '厚度' })).getByLabelText('我已核對，要求正確'))
    expect(screen.queryByText(/^1\. 厚度：/)).toBeNull()

    // One of two fields is not enough.
    const range = screen.getByRole('group', { name: '厚度範圍' })
    const [low, high] = within(range).getAllByRole('textbox').slice(-2)
    await user.type(low, '1')
    expect(screen.getByText('3. 厚度範圍：填寫公司的要求')).toBeInTheDocument()
    await user.type(high, '2')
    expect(screen.queryByText(/^3\. 厚度範圍：/)).toBeNull()

    // The limit first, then the unit: the box must be there to go on.
    const second = screen.getByRole('group', { name: '剝離強度' })
    expect(screen.getByText('2. 剝離強度：選擇單位，填寫公司的要求')).toBeInTheDocument()
    await user.type(within(second).getByLabelText(/至少/), '40')
    expect(within(second).getByText('還需要：選擇單位')).toBeInTheDocument()
    await user.click(within(second).getByRole('combobox', { name: /單位/ }))
    await user.click(await screen.findByRole('option', { name: 'N/cm' }))
    expect(within(second).getByText('還需要：勾選「我已核對，要求正確」')).toBeInTheDocument()
    expect(next).toBeDisabled()
    await user.click(within(second).getByLabelText('我已核對，要求正確'))
    expect(screen.queryByText('完成以下項目後才能進行下一步：')).toBeNull()
    expect(next).toBeEnabled()
  })

  it('goes back step by step, saves typed answers and ends at the settings', async () => {
    const user = userEvent.setup()
    const ready = { ...proposed, items: [{ ...item, limit_confirmed: true, names: [] }] }
    const { sent } = open({ [`POST ${S}/propose`]: () => Response.json(ready) })
    await user.click(await screen.findByRole('button', { name: '新增材料' }))
    await user.type(screen.getByLabelText(/材料名稱/), '背板')
    await user.click(screen.getByRole('button', { name: '開始設定' }))
    await user.click(await screen.findByRole('button', { name: '由 AI 建議檢測項目' }))
    await user.type(await screen.findByLabelText('材料中文名稱'), '料')
    act(() => window.history.back())
    expect(await screen.findByRole('button', { name: '由 AI 建議檢測項目' })).toBeInTheDocument()
    await waitFor(() => expect(sent('PUT', S).at(-1)).toMatchObject({ name_zh: '背板料' }))
    act(() => window.history.forward())
    expect(await screen.findByLabelText('材料中文名稱')).toHaveValue('背板料')
    await user.click(screen.getByRole('button', { name: '下一步' }))
    expect(await screen.findByRole('button', { name: '上一步' })).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: '回到材料設定' }))
    await waitFor(() => expect(window.location.search).not.toContain('setup'))
    await waitFor(() => expect(screen.queryByRole('heading', { name: /新增材料：背板/ })).not.toBeInTheDocument())
  })

  it('works without the AI', async () => {
    const user = userEvent.setup()
    open({ [`GET ${A}/setup-options`]: () => Response.json({ units: ['mm'], ai: false }) })
    await user.click(await screen.findByRole('button', { name: '新增材料' }))
    await user.type(screen.getByLabelText(/材料名稱/), '背板')
    await user.click(screen.getByRole('button', { name: '開始設定' }))
    expect(await screen.findByText(/AI 建議目前沒有開放/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '自行填寫' }))
    await user.click(await screen.findByRole('button', { name: '新增項目' }))
    expect(screen.getByRole('group', { name: '未命名項目' })).toBeInTheDocument()
  })
})

describe('names and the end of a trial', () => {
  it('adds a name only after a person said yes', async () => {
    const user = userEvent.setup()
    const { sent } = open({ [`GET ${A}/questions`]: () => Response.json([question]), [`POST ${A}/questions/q1`]: () => Response.json([]) })
    const yes = await screen.findByRole('button', { name: 'Film thickness：是' })
    expect(yes).toBeDisabled()
    await user.type(screen.getByLabelText(/確認人/), '小陳')
    await user.click(yes)
    await waitFor(() => expect(screen.queryByText(/待確認的名稱/)).toBeNull())
    expect(sent('POST', `${A}/questions/q1`)).toEqual([{ yes: true, actor: '小陳' }])
  })

  it('ends a trial with a name and a reason', async () => {
    const user = userEvent.setup()
    const url = `${A}/materials/BACKSHEET`
    const { sent } = open({
      [`GET ${url}`]: () => Response.json({ ...sheet, trial: { ...sheet.trial, can_finish: true } }),
      [`POST ${url}/finish-trial`]: () => Response.json({ ...sheet, version: 2, trial: null, versions: [{ ...version, version: 2 }, version] }),
    })
    await user.click(await screen.findByRole('button', { name: '改為自動判定' }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(/修改人/), '小陳')
    await user.type(within(dialog).getByLabelText(/修改原因/), '已核對')
    await user.click(within(dialog).getByRole('button', { name: '改為自動判定' }))
    await waitFor(() => expect(screen.queryByText('新材料的確認進度')).toBeNull())
    expect(sent('POST', `${url}/finish-trial`)).toEqual([{ expected_version: 1, actor: '小陳', reason: '已核對' }])
  })
})
