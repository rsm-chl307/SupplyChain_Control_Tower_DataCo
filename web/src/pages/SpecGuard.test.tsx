import { QueryClient } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AiItem, Finding, SpecCase } from '../api/specguard'
import App from '../App'
import EvidencePanel from '../components/specguard/EvidencePanel'
import Results from '../components/specguard/Results'
import ReviewForm from '../components/specguard/ReviewForm'
import { shownAs, useSpecText, type Shown, type SpecText } from '../components/specguard/format'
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
/** Brings a document in by upload; the service answers with the prepared case. */
async function upload(user: ReturnType<typeof userEvent.setup>) {
  const form = await screen.findByRole('form', { name: '上傳文件' })
  await user.upload(within(form).getByLabelText('選擇檔案'), new File(['a'], 'own.pdf'))
  await user.click(within(form).getByRole('checkbox'))
  await user.click(within(form).getByRole('button', { name: '上傳' }))
}
const failure = (status: number, code: string) => () => Response.json({ error: { code } }, { status })

beforeEach(() => {
  setLocale('zh-TW')
  Element.prototype.scrollIntoView = vi.fn() // not in jsdom
})

describe('SpecGuard rules version', () => {
  it('starts with the examples and the upload, without a list of materials or samples', async () => {
    open('/specguard')
    expect(await screen.findByRole('region', { name: '範例' })).toBeInTheDocument()
    expect(screen.getByRole('form', { name: '上傳文件' })).toBeInTheDocument()
    expect(screen.queryByText(/選擇原物料|試用範例|示範/)).not.toBeInTheDocument()
  })

  it('leads back from an example to the start page, not out of SpecGuard', async () => {
    const user = userEvent.setup()
    window.history.pushState({}, '', '/')
    open('/specguard', { [`GET ${S}/cases/${waiting.case_id}`]: () => Response.json(result) })
    const example = { name: /接線盒規格書/ }
    await user.click(await screen.findByRole('button', example))
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(window.location.search).toBe(`?doc=${waiting.case_id}`)
    act(() => window.history.back())
    expect(await screen.findByRole('button', example)).toBeInTheDocument()
    expect(window.location.pathname + window.location.search).toBe('/specguard')
    act(() => window.history.forward())
    expect(await screen.findByRole('table')).toBeInTheDocument()
    // The arrow of the header goes one level up as well and adds no step of its own.
    const steps = window.history.length
    await user.click(screen.getByRole('link', { name: '回到規格檢測' }))
    expect(await screen.findByRole('button', example)).toBeInTheDocument()
    expect(window.history.length).toBe(steps)
    expect(screen.getByRole('link', { name: '回到產品組合' })).toHaveAttribute('href', '/')
  })

  it('leads from a document that no longer exists to the start page', async () => {
    const user = userEvent.setup()
    open('/specguard?doc=gone', { [`GET ${S}/cases/gone`]: failure(404, 'case_not_found') })
    const message = (await screen.findByText('這份文件已不存在。')).closest('[role=alert]') as HTMLElement
    await user.click(within(message).getByRole('link', { name: '回到規格檢測' }))
    expect(await screen.findByRole('form', { name: '上傳文件' })).toBeInTheDocument()
  })

  it('leads from an empty start page to the results of a demo with one click', async () => {
    const user = userEvent.setup()
    let loaded = false
    const { calls } = open('/specguard', {
      [`GET ${S}/config`]: () => Response.json(loaded ? fixture.config : { ...fixture.config, families: {}, samples: [] }),
      [`POST ${S}/admin/examples`]: () => { loaded = true; return Response.json([]) },
    })
    const demos = await screen.findByRole('region', { name: '範例' })
    expect(within(demos).getAllByRole('button')).toHaveLength(3)
    await user.click(within(demos).getByRole('button', { name: /接線盒規格書.*有不合格的項目/ }))
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: '範例' })).not.toBeInTheDocument()
    const posts = calls().filter((c) => c.startsWith('POST'))
    expect(posts).toEqual([`POST ${S}/admin/examples`, `POST ${S}/samples/junction-box-data-sheet`, `POST ${S}/cases/${waiting.case_id}/material`])
  })

  it('says so when a demo cannot be opened, and offers none without example materials', async () => {
    const user = userEvent.setup()
    const first = open('/specguard', { [`POST ${S}/samples/junction-box-data-sheet`]: failure(503, 'busy') })
    await user.click(await screen.findByRole('button', { name: /接線盒規格書/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('目前使用人數較多')
    expect(first.calls()).not.toContain(`POST ${S}/admin/examples`) // the materials are there already
    first.unmount()
    open('/specguard', { [`GET ${S}/config`]: () => Response.json({ ...fixture.config, samples: [] }) })
    expect(await screen.findByRole('form', { name: '上傳文件' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: '範例' })).not.toBeInTheDocument()
  })

  it('accepts one dragged file, prevents stray drops, and requires the safety check', async () => {
    const user = userEvent.setup()
    const { calls } = open('/specguard', { [`POST ${S}/cases`]: failure(422, 'too_complex') })
    const zone = await screen.findByRole('button', { name: /拖曳文件到這裡/ })
    const stray = new Event('drop', { bubbles: true, cancelable: true })
    Object.defineProperty(stray, 'dataTransfer', { value: { types: ['Files'] } })
    window.dispatchEvent(stray)
    expect(stray.defaultPrevented).toBe(true)
    fireEvent.dragOver(zone, { dataTransfer: { files: [] } })
    expect(zone).toHaveStyle({ borderColor: 'primary.main' })
    fireEvent.drop(zone, { dataTransfer: { files: [new File(['a'], 'own.csv')] } })
    const form = screen.getByRole('form', { name: '上傳文件' })
    expect(within(form).getByText('own.csv')).toBeInTheDocument()
    expect(within(form).getByRole('button', { name: '上傳' })).toBeDisabled()
    expect(calls()).not.toContain(`POST ${S}/cases`)
    await user.click(within(form).getByRole('checkbox'))
    await user.click(within(form).getByRole('button', { name: '上傳' }))
    expect(calls()).toContain(`POST ${S}/cases`)
  })

  it('rejects multiple files, unsupported formats, and files over the limit', async () => {
    open('/specguard')
    const zone = await screen.findByRole('button', { name: /拖曳文件到這裡/ })
    fireEvent.drop(zone, { dataTransfer: { files: [new File(['a'], 'a.csv'), new File(['b'], 'b.csv')] } })
    expect(screen.getByText('一次只能上傳一份文件。')).toBeInTheDocument()
    fireEvent.drop(zone, { dataTransfer: { files: [new File(['a'], 'bad.txt')] } })
    expect(screen.getByText(/不支援這種檔案/)).toBeInTheDocument()
    fireEvent.drop(zone, { dataTransfer: { files: [new File([new Uint8Array((fixture.config.max_mb + 1) * 1024 * 1024)], 'large.pdf')] } })
    expect(screen.getByText(/檔案超過 10 MB/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '上傳' })).not.toBeInTheDocument()
  })

  it('ignores dragged text and keeps the large area as the one keyboard stop', async () => {
    open('/specguard')
    const form = await screen.findByRole('form', { name: '上傳文件' })
    expect(within(form).getByLabelText('選擇檔案')).toHaveAttribute('tabindex', '-1')
    fireEvent.drop(screen.getByRole('button', { name: /拖曳文件到這裡/ }), { dataTransfer: { files: [] } })
    expect(screen.queryByText('一次只能上傳一份文件。')).not.toBeInTheDocument()
  })

  it('suggests the material of an uploaded file and lets the person choose another one', async () => {
    const user = userEvent.setup()
    const { calls } = open('/specguard', { [`POST ${S}/cases`]: () => Response.json({ ...waiting, suggested: null }, { status: 201 }) })
    await upload(user)
    expect(await screen.findByRole('radio', { name: /接線盒/ })).toBeChecked()
    await user.click(screen.getByRole('radio', { name: /鋁框/ }))
    expect(screen.getByRole('radio', { name: /鋁框/ })).toBeChecked()
    expect(calls()).not.toContain(`POST ${S}/cases/${waiting.case_id}/material`) // nothing is read before the confirmation
  })

  it('leads from an upload to the results, and extracts only after the confirmation', async () => {
    const user = userEvent.setup()
    const { fetch, calls } = open('/specguard', { [`POST ${S}/cases`]: () => Response.json(waiting, { status: 201 }) })
    await upload(user)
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
    await user.click(await screen.findByRole('button', { name: /接線盒規格書/ }))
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
  const unlock = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.click(await screen.findByRole('button', { name: /拖曳文件到這裡/ }))
    await user.type(await screen.findByLabelText(/AI 存取密碼/), 'local-demo')
    await user.click(screen.getByRole('button', { name: '解鎖' }))
  }
  const openDocument = async (user: ReturnType<typeof userEvent.setup>) => {
    await unlock(user)
    await user.click(await screen.findByRole('button', { name: /鋁框型錄/ }))
  }

  it('keeps a dropped file through password unlock and never speaks of replay', async () => {
    const user = userEvent.setup()
    open('/specguard/ai', routes())
    fireEvent.drop(await screen.findByRole('button', { name: /拖曳文件到這裡/ }), { dataTransfer: { files: [new File(['a'], 'own.csv')] } })
    expect(await screen.findByRole('dialog', { name: /AI/ })).toBeInTheDocument()
    expect(screen.queryByText('own.csv')).not.toBeInTheDocument()
    expect(document.body).not.toHaveTextContent(/重播|預存/)
    await user.type(screen.getByLabelText(/AI 存取密碼/), ' local-demo ') // pasted with spaces
    await user.click(screen.getByLabelText('顯示密碼'))
    expect(screen.getByLabelText(/AI 存取密碼/)).toHaveAttribute('type', 'text')
    await user.click(screen.getByRole('button', { name: '解鎖' }))
    expect(await screen.findByText('own.csv')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: '上傳' })).toBeDisabled()
  })

  it('lets a visitor unlock after opening an example', async () => {
    const user = userEvent.setup()
    open('/specguard/ai', routes())
    await user.click(await screen.findByRole('button', { name: /鋁框型錄/ }))
    expect(await screen.findByText('AI 功能尚未解鎖')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '解鎖' }))
    await user.type(await screen.findByLabelText(/AI 存取密碼/), 'local-demo')
    await user.click(screen.getByRole('dialog', { name: /AI/ }).querySelector('button[type=submit]')!)
    expect(await screen.findByRole('button', { name: '執行 AI 判讀' })).toBeInTheDocument()
  })

  it('leads from the password to a value that a person accepted, warning by warning', async () => {
    const user = userEvent.setup()
    const { fetch, calls } = open('/specguard/ai', routes())
    expect(await screen.findByRole('button', { name: /拖曳文件到這裡/ })).toBeInTheDocument()
    await user.click(screen.getByText('AI 流程與資料傳送說明'))
    expect(screen.getByText('會送給 AI 的內容')).toBeInTheDocument()
    await openDocument(user)
    const run = await screen.findByRole('button', { name: '執行 AI 判讀' })
    expect(screen.getByText('待處理 12 項，其中 11 項關鍵字搜尋沒有讀到，可由 AI 輔助判讀')).toBeInTheDocument()
    expect(screen.queryByText(/只用關鍵字搜尋 0／12，加上已採用的 AI 建議 0／12/)).not.toBeInTheDocument()
    expect(screen.getByText(/不產生費用/)).toBeInTheDocument()
    expect(calls()).not.toContain(`POST ${S}/cases/${id}/ai`) // nothing runs by itself
    await user.click(run)
    expect(await screen.findByText('AI 建議 9 項，擋下 1 項，未找到 1 項')).toBeInTheDocument()
    expect(screen.queryByText(/只用關鍵字搜尋 0／12，加上已採用的 AI 建議 0／12/)).not.toBeInTheDocument()
    await user.click(within(screen.getByRole('table')).getByRole('button', { name: '韋氏硬度' }))
    const form = await screen.findByRole('region', { name: 'AI 建議' })
    expect(screen.getByRole('region', { name: '韋氏硬度' })).toHaveTextContent('AI 讀到≥ 9（尚未採用）') // not "no value"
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
    const questions = within(form).getAllByRole('radiogroup')
    expect(questions).toHaveLength(4)
    expect(questions.at(-1)).toHaveAccessibleName(/「ship」這個字不影響「≥ 9」的意思/) // the weak ones are last
    expect(within(form).getByText(/文件其他地方也有這個項目的數值。 文件寫著：「3」/)).toBeInTheDocument()
    expect(within(form).queryByText(/程式注意到|R42/)).not.toBeInTheDocument()
    for (const q of questions) {
      expect(within(form).queryByRole('form', { name: '步驟 2：你的決定' })).not.toBeInTheDocument()
      await user.click(within(q).getByRole('radio', { name: '對' }))
    }
    await user.type(within(form).getByLabelText(/覆核理由/), '已看原文')
    await user.click(within(form).getByRole('button', { name: '採用這個數值' }))
    expect(await screen.findByText(/只用關鍵字搜尋 0／12，加上已採用的 AI 建議 1／12/)).toBeInTheDocument()
    expect((await screen.findAllByText(/採用 AI 建議/)).length).toBeGreaterThan(0)
    expect(screen.getByLabelText('AI 引用的原文')).toBeInTheDocument() // the source stays visible
    const sent = JSON.parse(String(fetch.mock.calls.find(([url]) => String(url).endsWith('/accept'))![1]!.body))
    expect(sent).toMatchObject({ ctq_id: 'AF.HARDNESS', reason: '已看原文', expected_seq: ai.result.seq })
    expect(sent.confirmed_warnings.sort()).toEqual(ai.reply.items.find((i) => i.ctq_id === 'AF.HARDNESS')!.warnings.map((w) => w.code).sort())
  })

  describe('a value whose worth the document does not say', () => {
    const item = ai.reply.items.find((i) => i.ctq_id === 'AF.HARDNESS')!
    const start = async (change: object) => {
      const user = userEvent.setup()
      const reply = { ...ai.reply, items: ai.reply.items.map((i) => (i === item ? { ...i, ...change } : i)) }
      const { fetch } = open('/specguard/ai', routes({ [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, result: reply }) }))
      await openDocument(user)
      expect(await screen.findByText(/其中 1 項需要您判斷數值的性質/)).toBeInTheDocument()
      await user.click(within(screen.getByRole('table')).getByRole('button', { name: '韋氏硬度' }))
      const form = await screen.findByRole('region', { name: 'AI 建議' })
      const sent = () => JSON.parse(String(fetch.mock.calls.find(([url]) => String(url).endsWith('/accept'))![1]!.body))
      return { user, form, sent }
    }

    it('is accepted as a specification only after that choice and every warning', async () => {
      const { user, form, sent } = await start({ result: 'BASIS_OPEN', may_be_spec: true })
      expect(within(form).queryByRole('button', { name: /採用這個數值|記為參考值/ })).not.toBeInTheDocument()
      expect(within(form).getAllByRole('radiogroup')).toHaveLength(1) // only the question about its worth
      await user.click(within(form).getByRole('radio', { name: /不適用/ }))
      expect(within(form).getByRole('radio', { name: '更正數值' })).toBeChecked() // a person enters the value instead
      expect(within(form).queryByRole('button', { name: /採用這個數值|記為參考值/ })).not.toBeInTheDocument()
      await user.click(within(form).getByRole('radio', { name: /供應商規格/ }))
      expect(within(form).queryByRole('button', { name: '採用這個數值' })).not.toBeInTheDocument()
      for (const yes of within(form).getAllByRole('radio', { name: '對' })) await user.click(yes)
      await user.type(within(form).getByLabelText(/覆核理由/), '已看原文')
      await user.click(within(form).getByRole('button', { name: '採用這個數值' }))
      await waitFor(() => expect(sent()).toMatchObject({ ctq_id: 'AF.HARDNESS', basis: 'SUPPLIER_SPEC' }))
      expect(sent().confirmed_warnings).toHaveLength(item.warnings.length)
    })

    it('is recorded as a reference value and called not guaranteed', async () => {
      const { user, form, sent } = await start({ result: 'REFERENCE', may_be_spec: false })
      expect(within(form).getByText(/不是保證值，不能作為合格依據/)).toBeInTheDocument()
      expect(within(form).queryByRole('radio', { name: /供應商規格/ })).not.toBeInTheDocument()
      await user.click(within(form).getByRole('radio', { name: /參考值（非保證值）/ }))
      await user.type(within(form).getByLabelText(/覆核理由/), '型錄寫 typical')
      await user.click(within(form).getByRole('button', { name: '記為參考值' }))
      await waitFor(() => expect(sent()).toMatchObject({ basis: 'REFERENCE', confirmed_warnings: [] }))
    })
  })

  it('shows text it could not turn into a value, with the reason and without a way to accept it', async () => {
    const user = userEvent.setup()
    const items = ai.reply.items.map((i) => (i.ctq_id === 'AF.HARDNESS' ? { ctq_id: i.ctq_id, result: 'AS_WRITTEN', check: 'VALUE_HAS_OTHER_TEXT', warnings: [], quote: 'Hardness: up to 12 HW', said: 'up to 12 HW', page: 1, cell: null } : i))
    open('/specguard/ai', routes({ [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, result: { ...ai.reply, items } }) }))
    await openDocument(user)
    expect(await screen.findByText(/另有 1 項只顯示原文/)).toBeInTheDocument()
    await user.click(within(screen.getByRole('table')).getByRole('button', { name: '韋氏硬度' }))
    expect(await screen.findByText('up to 12 HW')).toBeInTheDocument()
    expect(screen.getByText(/系統沒有把它當成數值.*數值旁邊還有其他文字/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '採用這個數值' })).not.toBeInTheDocument()
  })

  describe('the design in which the AI reads every item', () => {
    const old = ai.reply.items.find((i) => i.ctq_id === 'AF.HARDNESS')!
    const words = { name: 'Shore hardness', limit: 'min.', worth: null, condition: null }
    const start = async (item: object, seq = ai.result.seq) => {
      const user = userEvent.setup()
      const reply = { ...ai.reply, design: 'fields', seq, items: ai.reply.items.map((i) => (i === old ? { ctq_id: i.ctq_id, check: '', quote: null, warnings: [], ...words, ...item } : i)) }
      const { fetch, calls } = open('/specguard/ai', routes({
        [`GET ${S}/ai`]: () => Response.json({ ...ai.locked, design: 'fields' }),
        [`POST ${S}/ai/unlock`]: () => Response.json({ ...ai.unlocked, design: 'fields' }),
        [`POST ${S}/cases/${id}/ai`]: () => Response.json(reply),
        [`GET ${S}/cases/${id}`]: () => Response.json({ ...ai.result, seq }) }))
      await openDocument(user)
      await user.click(await screen.findByRole('button', { name: '執行 AI 判讀' }))
      await screen.findByText(/與關鍵字搜尋一致/)
      await user.click(within(screen.getByRole('table')).getByRole('button', { name: '韋氏硬度' }))
      const sent = () => JSON.parse(String(fetch.mock.calls.find(([url]) => String(url).endsWith('/accept'))![1]!.body))
      return { user, sent, calls }
    }
    const place = { page: old.page, cell: old.cell, box: old.box }

    it('puts the name in the document beside the value and asks whether it is the item', async () => {
      const warnings = [{ code: 'NAME_BY_MODEL', detail: 'Shore hardness ≥ 9' }, { code: 'RULES_DOUBT', detail: 'UNEXPLAINED: NUMBER: Value: 12' }]
      const { user, sent } = await start({ ...old, ...words, result: 'WARNED', warnings })
      const form = await screen.findByRole('region', { name: 'AI 建議' })
      expect(within(form).getByLabelText('文件上的原字')).toHaveTextContent('項目名稱Shore hardness上下限寫法min.')
      expect(within(form).getByRole('radiogroup', { name: '「Shore hardness」就是「韋氏硬度」，對嗎？' })).toBeInTheDocument()
      expect(within(form).getByText(/文件寫著：「Value: 12」/)).toBeInTheDocument()
      expect(form).not.toHaveTextContent(/UNEXPLAINED|_/) // no internal codes
      expect(form).not.toHaveTextContent(/安全|輕|嚴重/) // no levels: they proved unreliable
      for (const yes of within(form).getAllByRole('radio', { name: '對' })) await user.click(yes)
      await user.type(within(form).getByLabelText(/覆核理由/), '已看原文')
      await user.click(within(form).getByRole('button', { name: '採用這個數值' }))
      await waitFor(() => expect(sent()).toMatchObject({ confirmed_warnings: ['NAME_BY_MODEL', 'RULES_DOUBT'] }))
      expect(sent()).not.toHaveProperty('reading')
    })

    it.each([
      ['Newton je mm² = MPa', 'Newton je mm²', /是 AI 認為它是「MPa」/],
      ['ksi = MPa?', 'ksi', /AI 認為文件上的單位是「MPa」，和系統讀到的不同/],
      ['Shore = –', 'Shore', /這個項目沒有單位/],
    ])('asks about the unit the AI chose: %s', async (detail, word, hint) => {
      await start({ ...old, ...words, result: 'WARNED', warnings: [{ code: 'UNIT_BY_MODEL', detail }] })
      const form = await screen.findByRole('region', { name: 'AI 建議' })
      expect(within(form).getByRole('radiogroup', { name: new RegExp(`的單位和換算正確（文件寫「${word}」），對嗎？`) })).toBeInTheDocument()
      expect(within(form).getByText(hint)).toBeInTheDocument()
      expect(form).not.toHaveTextContent(/UNIT_BY_MODEL|\{/) // no internal codes, no empty place
    })

    it('shows both readings side by side and takes over the one a person chooses', async () => {
      const readings = [
        { by: 'RULES', result: 'CHECKED', value: '≥ 8 HW', quote: 'Hardness min. 8 HW', warnings: [], may_be_spec: false, ...place },
        { by: 'AI', result: 'REFERENCE', value: '≥ 9 HW', quote: 'Average hardness 9 HW', warnings: [{ code: 'SECOND_VALUE', detail: '3' }], may_be_spec: false, ...place }]
      const { user, sent, calls } = await start({ result: 'TWO_VALUES', readings }, ai.result.seq + 1)
      expect(calls()).toContain(`GET ${S}/cases/${id}`) // the withdrawn result is fetched again
      const both = await screen.findByRole('region', { name: '關鍵字搜尋和 AI 讀到的不同' })
      expect(both).toHaveTextContent(/關鍵字搜尋讀到的數值≥ 8 HW規格限值/)
      expect(both).toHaveTextContent(/AI 讀到的數值≥ 9 HW參考值（非保證值）/)
      expect(within(both).getByText('Average hardness 9 HW')).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: '採用這個數值' })).not.toBeInTheDocument()
      await user.click(within(both).getByRole('radio', { name: /AI 讀到的數值/ }))
      expect(screen.getByRole('radio', { name: /參考值（非保證值）.*只留下紀錄/ })).toBeInTheDocument()
      await user.click(within(both).getByRole('radio', { name: /關鍵字搜尋讀到的數值/ }))
      const form = screen.getByRole('region', { name: '關鍵字搜尋讀到的數值' })
      expect(within(form).getAllByRole('radiogroup')).toHaveLength(1) // the doubts are about the other one
      await user.click(within(form).getByRole('radio', { name: '對' }))
      await user.type(within(form).getByLabelText(/覆核理由/), '已看原文')
      await user.click(within(form).getByRole('button', { name: '採用這個數值' }))
      await waitFor(() => expect(sent()).toMatchObject({ reading: 'RULES', confirmed_warnings: [], expected_seq: ai.result.seq + 1 }))
    })

    it('no longer says "not found" where the AI has read something', async () => {
      const finding = ai.result.findings.find((f) => f.ctq_id === 'AF.HARDNESS')!
      expect(finding.outcome).toBe('UNKNOWN')
      const { user } = await start({ ...old, result: 'CHECKED', warnings: [] })
      const row = () => within(screen.getByRole('table')).getByRole('button', { name: '韋氏硬度' }).closest('tr')!
      expect(row()).toHaveTextContent('AI 已讀到，等待確認')
      expect(row()).not.toHaveTextContent('沒找到')
      const panel = screen.getByRole('region', { name: '韋氏硬度' })
      expect(within(panel).getByText('請看下方的原文，確認 AI 有沒有讀對。')).toBeInTheDocument()
      expect(panel).not.toHaveTextContent(/關鍵字搜尋(沒有)?找到/) // how it was found does not help the person
      expect(screen.queryByText(/因此沒有出處可以顯示/)).not.toBeInTheDocument()
      const missed = ai.reply.items.find((i) => i.result === 'NOT_STATED')!
      const name = (zh as Record<string, string>)[`sg.ctq.${missed.ctq_id}`]
      expect(within(screen.getByRole('table')).getByRole('button', { name }).closest('tr')).toHaveTextContent('關鍵字和 AI 都沒找到')
      await user.click(screen.getByRole('button', { name: /關鍵字和 AI 都沒找到/ })) // also a filter
      expect(within(screen.getByRole('table')).queryByRole('button', { name: '韋氏硬度' })).not.toBeInTheDocument()
      expect(within(screen.getByRole('table')).getByRole('button', { name })).toBeInTheDocument()
    })

    it('labels an open item by what the person has to do next', () => {
      const item = (x: object) => ({ ...old, value: null, warnings: [], ...x }) as unknown as AiItem
      const c = { ...ai.result, reviews: {} } as unknown as SpecCase
      const finding = (outcome: string) => ({ ...ai.result.findings.find((f) => f.ctq_id === 'AF.HARDNESS')!, outcome }) as unknown as Finding
      for (const open of ['NEEDS_REVIEW', 'UNKNOWN']) {
        const f = finding(open)
        expect(shownAs(c, f, item({ result: 'WARNED', value: '≥ 9 HW' }))).toBe('AI_READ')
        expect(shownAs(c, f, item({ result: 'AS_WRITTEN' }))).toBe('AI_READ')
        expect(shownAs(c, f, item({ result: 'TWO_VALUES', readings: [] }))).toBe('NEEDS_REVIEW')
        expect(shownAs(c, f, item({ result: 'CHECKED', by: 'RULES', value: '≥ 9 HW' }))).toBe('NEEDS_REVIEW')
        expect(shownAs(c, f, item({ result: 'REJECTED' }))).toBe('NEEDS_REVIEW')
        expect(shownAs(c, f)).toBe(open)
      }
      expect(shownAs(c, finding('NEEDS_REVIEW'), item({ result: 'AGREED', value: '≥ 9 HW' }))).toBe('NEEDS_REVIEW') // partly inside the limits
      expect(shownAs(c, finding('NEEDS_REVIEW'), item({ result: 'NOT_STATED' }))).toBe('NEEDS_REVIEW')
      expect(shownAs(c, finding('UNKNOWN'), item({ result: 'NOT_STATED' }))).toBe('BOTH_MISSED')
      expect(shownAs(c, finding('PASS'), item({ result: 'AGREED', value: '≥ 9 HW' }))).toBe('PASS')
    })

    it('shows the page once, beside the suggestion of the AI', () => {
      const f = result.findings.find((x) => x.extraction?.citation?.box) as unknown as Finding
      const cited = f.extraction!.citation!, c = { ...result, reviews: {} } as unknown as SpecCase
      const item = { ...old, page: cited.pages![0], cell: null, box: cited.box } as unknown as AiItem
      const text = { t: (k: string) => k, item: () => 'x', why: () => '', stated: () => '', authority: (a: string) => a } as unknown as SpecText
      const show = (shown: Shown, ai?: AiItem) => {
        const { container, unmount } = render(<EvidencePanel c={c} f={f} text={text} shown={shown} label="" ai={ai} />, { wrapper: MemoryRouter })
        const seen = [container.querySelectorAll('img').length, container.querySelectorAll('blockquote').length]
        unmount()
        return seen
      }
      expect(show('NEEDS_REVIEW', item)).toEqual([1, 1])
      expect(show('AI_READ', item)).toEqual([0, 0])
      const [x0, , x1, y1] = cited.box!
      expect(show('AI_READ', { ...item, box: [x0, y1 + 50, x1, y1 + 60] })).toEqual([0, 1]) // another passage: its words stay
    })

    describe('after the person has confirmed the reading', () => {
      const decide = async (preview: object) => {
        const { user, sent } = await start({ ...old, result: 'CHECKED', warnings: [], preview })
        const panel = await screen.findByRole('region', { name: 'AI 建議' })
        expect(panel).not.toHaveTextContent(/符合買方要求/) // not before the comparison with the document
        await user.click(within(panel).getByRole('radio', { name: '對' }))
        return { user, sent, form: within(panel).getByRole('form', { name: '步驟 2：你的決定' }) }
      }

      it('lets a person say fail where only a part meets the requirement', async () => {
        const { user, sent, form } = await decide({ outcome: 'NEEDS_REVIEW', reason: 'PARTIAL_OVERLAP' })
        expect(form).toHaveTextContent(/只有一部分符合買方要求/)
        expect(within(form).queryByRole('radio', { name: '合格' })).not.toBeInTheDocument() // never a plain pass
        const record = within(form).getByRole('button', { name: '記錄決定' })
        expect(record).toBeDisabled()
        expect(within(form).getByRole('radio', { name: '請供應商補件' })).toBeInTheDocument()
        await user.click(within(form).getByRole('radio', { name: '不合格' }))
        await user.type(within(form).getByLabelText(/覆核理由（必填）/), '保證值太低')
        await user.click(record)
        await waitFor(() => expect(sent()).toMatchObject({ decision: 'NOT_MET', reason: '保證值太低' }))
      })

      it('lets a person accept it, but only as different from the specification and with a reason', async () => {
        const { user, sent, form } = await decide({ outcome: 'NEEDS_REVIEW', reason: 'PARTIAL_OVERLAP' })
        await user.click(within(form).getByRole('radio', { name: '合格（與預設規格不同）' }))
        await user.type(within(form).getByLabelText(/覆核理由（必填）/), '長度差 5 mm 不影響安裝')
        await user.click(within(form).getByRole('button', { name: '記錄決定' }))
        await waitFor(() => expect(sent()).toMatchObject({ decision: 'MET', reason: '長度差 5 mm 不影響安裝' }))
      })

      it('needs one click and no reason for a value that meets the requirement', async () => {
        const { user, sent, form } = await decide({ outcome: 'PASS', reason: 'WITHIN_LIMITS' })
        expect(within(form).getByLabelText('備註（選填）')).toBeInTheDocument()
        await user.click(within(form).getByRole('button', { name: '確認，記為合格' }))
        await waitFor(() => expect(sent().reason).toMatch(/系統自動填寫/)) // the history says who wrote it
        expect(sent()).not.toHaveProperty('decision')
      })

      it('names a value that does not meet the requirement before it is recorded', async () => {
        const { form } = await decide({ outcome: 'FAIL', reason: 'BELOW_LOWER' })
        expect(form).toHaveTextContent(/不符合買方要求/)
        expect(within(form).getByRole('button', { name: '確認，記為不合格' })).toBeInTheDocument()
      })
    })

    it('opens the form for the right value when the AI read it wrong', async () => {
      const { user } = await start({ ...old, result: 'CHECKED', warnings: [], preview: { outcome: 'PASS', reason: 'WITHIN_LIMITS' } })
      const panel = await screen.findByRole('region', { name: 'AI 建議' })
      expect(screen.queryByRole('button', { name: '記錄覆核' })).not.toBeInTheDocument() // one form at a time
      await user.click(within(panel).getByRole('radio', { name: '不對，我來更正' }))
      expect(within(panel).getByRole('radio', { name: '更正數值' })).toBeChecked()
      expect(within(panel).getByRole('button', { name: '記錄覆核' })).toBeInTheDocument()
      // What the AI read is filled in, to be corrected instead of typed again.
      expect(within(panel).getByLabelText(/正確數值與單位/)).toHaveValue(old.value)
      expect(within(panel).getByText('已帶入 AI 讀到的數值，請與文件核對後再儲存。')).toBeInTheDocument()
      expect(within(panel).queryByRole('form', { name: '步驟 2：你的決定' })).not.toBeInTheDocument()
    })

    it('fills in a value that is shown as text', async () => {
      await start({ result: 'AS_WRITTEN', check: 'UNIT_NOT_WRITTEN', said: '300 (-10 / +30)', page: 1, warnings: [] })
      expect(await screen.findByLabelText(/正確數值與單位/)).toHaveValue('300 (-10 / +30)')
    })

    it('offers a refused value only on request', async () => {
      const { user } = await start({ result: 'REJECTED', check: 'NUMBER_NOT_IN_ROW', said: '≥ 77 MPa', warnings: [] })
      await user.click(await screen.findByRole('radio', { name: '更正數值' }))
      expect(screen.getByLabelText(/正確數值與單位/)).toHaveValue('')
      await user.click(screen.getByRole('button', { name: '帶入 AI 讀到的數值：≥ 77 MPa' }))
      expect(screen.getByLabelText(/正確數值與單位/)).toHaveValue('≥ 77 MPa')
    })

    it('says so when both read the same value', async () => {
      await start({ result: 'AGREED' })
      expect(await screen.findByText('關鍵字搜尋和 AI 讀到相同的數值。')).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: '採用這個數值' })).not.toBeInTheDocument()
    })

    it('asks for a person when the AI did not confirm the value of the rules', async () => {
      await start({ ...old, result: 'CHECKED', by: 'RULES', warnings: [] })
      const form = await screen.findByRole('region', { name: '關鍵字搜尋讀到的數值' })
      expect(within(form).getByText(/AI 沒有讀到相同的數值/)).toBeInTheDocument()
      expect(within(form).queryByLabelText('文件上的原字')).not.toBeInTheDocument()
    })
  })

  it('has a text in both languages for every doubt and refusal of the service', () => {
    const doubts = ['COLUMN_NOT_CERTAIN', 'LIMIT_BY_MODEL', 'NAME_BY_MODEL', 'NUMBER_AMBIGUOUS', 'RULES_DOUBT', 'SEVERAL_COLUMNS', 'UNIT_BY_MODEL', 'WORTH_BY_MODEL']
    const refusals = ['LIMIT_LEFT_OUT', 'LIMIT_NOT_WRITTEN', 'LIMIT_OF_OTHER_COLUMN', 'LIMIT_CONTRADICTED', 'EVIDENCE_NOT_FOUND', 'NUMBER_NOT_IN_ROW', 'ANSWER_INCOMPLETE', 'UNIT_CONTRADICTED', 'ROW_NOT_FOUND']
    for (const texts of [zh, en] as Record<string, string>[]) {
      for (const d of doubts) expect(texts[`sg.ai.w.${d}`] && texts[`sg.ai.y.${d}`], d).toBeTruthy()
      for (const r of refusals) expect(texts[`sg.ai.no.${r}`], r).toBeTruthy()
    }
  })

  it('shows a refused answer with its reason and without a way to accept it', async () => {
    const user = userEvent.setup()
    open('/specguard/ai', routes({ [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, result: ai.reply }) }))
    await openDocument(user)
    await user.click(within(await screen.findByRole('table')).getByRole('button', { name: '陽極氧化膜厚' }))
    expect(await screen.findByText('AI 回答「16 μm min.」，但程式沒有接受。')).toBeInTheDocument()
    expect(screen.getByText(/AI 也沒有可以採用的答案/)).toBeInTheDocument()
    expect(within(screen.getByRole('table')).getByRole('button', { name: '陽極氧化膜厚' }).closest('tr')).toHaveTextContent('無法判定，需使用者自行判斷')
    expect(screen.queryByRole('button', { name: '採用這個數值' })).not.toBeInTheDocument()
  })

  it('names the maximum cost and the receiver before a paid run', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: true }
    open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live), [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 1, max_usd: 0.0123 }),
      [`POST ${S}/cases/${id}/ai`]: failure(429, 'ai_budget') }))
    await openDocument(user)
    expect(await screen.findByText(/送到 OpenAI（gpt-6-luna），費用最多 US\$0.0123/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '執行 AI 判讀' }))
    expect(await screen.findByText(/已達費用上限/)).toBeInTheDocument()
  })

  it('sends an own document only after the visitor agreed', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: true }
    const { fetch, calls } = open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live),
      [`POST ${S}/cases`]: () => Response.json(ai.waiting, { status: 201 }),
      [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 1, max_usd: 0.004, consent_required: true }) }))
    await unlock(user)
    const form = await screen.findByRole('form', { name: '上傳文件' })
    await user.upload(within(form).getByLabelText('選擇檔案'), new File(['a'], 'a.csv'))
    await user.click(within(form).getByRole('checkbox'))
    await user.click(within(form).getByRole('button', { name: '上傳' }))
    await user.click(await screen.findByRole('button', { name: '確認材料' }))
    const run = await screen.findByRole('button', { name: '執行 AI 判讀' })
    expect(run).toBeDisabled()
    await user.click(screen.getByRole('checkbox', { name: /同意把文件文字送給 OpenAI/ }))
    expect(calls()).not.toContain(`POST ${S}/cases/${id}/ai`)
    await user.click(run)
    expect(await screen.findByText('AI 建議 9 項，擋下 1 項，未找到 1 項')).toBeInTheDocument()
    const sent = fetch.mock.calls.find(([url, init]) => String(url).endsWith(`/cases/${id}/ai`) && init?.method === 'POST')![1]!
    expect(JSON.parse(String(sent.body))).toMatchObject({ consent: true })
  })

  it('keeps the box when the service asks for the agreement', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: true }
    const { fetch } = open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live),
      [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 0, consent_required: false }),
      [`POST ${S}/cases/${id}/ai`]: failure(403, 'ai_consent_required') }))
    await openDocument(user)
    await user.click(await screen.findByRole('button', { name: '執行 AI 判讀' }))
    expect(await screen.findByText('請先勾選同意，才能把文件文字送給 AI。')).toBeInTheDocument()
    await user.click(screen.getByRole('checkbox', { name: /同意把文件文字送給 OpenAI/ }))
    await user.click(screen.getByRole('button', { name: '執行 AI 判讀' }))
    await waitFor(() => expect(fetch.mock.calls.filter(([url, init]) => String(url).endsWith(`/cases/${id}/ai`) && init?.method === 'POST').map(([, init]) => JSON.parse(String(init!.body)).consent)).toEqual([false, true]))
  })

  it('reads a document again on request and says what that costs', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: true }, again = { max_usd: 0.0042, consent_required: false }
    const { fetch } = open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live),
      [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 0, result: { ...ai.reply, runs: 1, again } }),
      [`POST ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.reply, runs: 2, again }) }))
    await openDocument(user)
    expect(await screen.findByText(/費用最多 US\$0.0042，回答可能不同。您已確認的項目不會改變/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '再判讀一次' }))
    expect(await screen.findByText(/目前是第 2 次判讀的結果/)).toBeInTheDocument()
    const sent = fetch.mock.calls.find(([url, init]) => String(url).endsWith(`/cases/${id}/ai`) && init?.method === 'POST')![1]!
    expect(JSON.parse(String(sent.body))).toMatchObject({ again: true })
  })

  it('says when a sample shows a stored reply because the AI could not answer', async () => {
    const user = userEvent.setup()
    const live = { ...ai.unlocked, mode: 'live', available: false }
    open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: () => Response.json(live),
      [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, calls: 1, stored_sample: true }),
      [`POST ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.reply, stored_because: 'BUDGET_EXCEEDED' }) }))
    await openDocument(user)
    await user.click(await screen.findByRole('button', { name: '執行 AI 判讀' }))
    expect(await screen.findByText(/額度已用完，以下是這份範例先前存好的真實回答/)).toBeInTheDocument()
  })

  it('says why a document is not sent, and that a password is wrong', async () => {
    const user = userEvent.setup()
    const first = open('/specguard/ai', routes({ [`POST ${S}/ai/unlock`]: failure(401, 'ai_wrong_password') }))
    await user.click(await screen.findByRole('button', { name: /拖曳文件到這裡/ }))
    await user.type(await screen.findByLabelText(/AI 存取密碼/), 'x')
    await user.click(screen.getByRole('button', { name: '解鎖' }))
    expect(await screen.findByText(/密碼不正確。連續錯 5 次會鎖定/)).toBeInTheDocument()
    first.unmount()
    open('/specguard/ai', routes({ [`GET ${S}/cases/${id}/ai`]: () => Response.json({ ...ai.plan, open_items: 0, not_sent: 'ORIGIN_NOT_APPROVED' }) }))
    await openDocument(user)
    expect(await screen.findByText(/來源未經確認，不會送給 AI。/, { selector: '.MuiAlert-message' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '執行 AI 判讀' })).not.toBeInTheDocument()
  })

  it('keeps the open document when the person changes the version, and Back returns to the first one', async () => {
    const user = userEvent.setup()
    open('/specguard/ai', routes({ [`GET ${S}/cases/${id}`]: () => Response.json(ai.result) }))
    await user.click(await screen.findByRole('button', { name: /鋁框型錄/ }))
    expect(await screen.findByRole('table')).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: /^規格比對/ }))
    await waitFor(() => expect(window.location.pathname + window.location.search).toBe(`/specguard?doc=${id}`))
    expect(await screen.findByRole('table')).toBeInTheDocument()
    act(() => window.history.back())
    await waitFor(() => expect(window.location.pathname + window.location.search).toBe(`/specguard/ai?doc=${id}`))
  })

  it('says that it is not available when the service has no AI', async () => {
    open('/specguard/ai', routes({ [`GET ${S}/ai`]: () => Response.json({ ...ai.locked, configured: false, mode: null }) }))
    expect(await screen.findByText('AI 輔助版目前沒有開放。')).toBeInTheDocument()
    expect(screen.queryByLabelText(/AI 存取密碼/)).not.toBeInTheDocument()
  })
})

describe('the review form', () => {
  const f = result.findings.find((x) => x.actions.includes('CONFIRM')) as unknown as Finding
  const text = { t: (k: string) => k, acted: () => 'done', stated: () => '' } as unknown as SpecText
  const show = (change: object, reviews: object = {}) => {
    const onReview = vi.fn()
    render(<ReviewForm c={{ ...result, reviews } as unknown as SpecCase} f={{ ...f, ...change }} text={text} busy={false} error={null} onReview={onReview} />)
    return onReview
  }

  it('offers fail for a value that keyword search read and that is only partly inside', async () => {
    const user = userEvent.setup(), onReview = show({ outcome: 'NEEDS_REVIEW', reason: 'PARTIAL_OVERLAP' })
    expect(screen.queryByRole('radio', { name: 'sg.act.CONFIRM' })).not.toBeInTheDocument() // would decide nothing
    await user.click(screen.getByRole('radio', { name: 'sg.act.NOT_MET' }))
    await user.type(screen.getByLabelText(/sg\.reason/), 'too low')
    await user.click(screen.getByRole('button', { name: 'sg.save' }))
    expect(onReview).toHaveBeenCalledWith(expect.objectContaining({ action: 'CONFIRM', meets: false, value: null, reason: 'too low' }))
  })

  it('offers to accept it as different from the specification, also after another decision', async () => {
    const user = userEvent.setup(), onReview = show({ outcome: 'FAIL', reason: 'JUDGED_NOT_MET' }, { [f.ctq_id]: { action: 'CONFIRM', actor: 'Lin', reason: 'r', meets: false } })
    await user.click(screen.getByRole('button', { name: 'sg.changeDec' }))
    await user.click(screen.getByRole('radio', { name: 'sg.act.MET' }))
    await user.type(screen.getByLabelText(/sg\.reason/), 'fits')
    await user.click(screen.getByRole('button', { name: 'sg.save' }))
    expect(onReview).toHaveBeenCalledWith(expect.objectContaining({ action: 'CONFIRM', meets: true, reason: 'fits' }))
  })

  it('does not offer it where the rules decide', () => {
    show({ outcome: 'PASS', reason: 'WITHIN_LIMITS' })
    expect(screen.queryByRole('radio', { name: 'sg.act.MET' })).not.toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: 'sg.act.NOT_MET' })).not.toBeInTheDocument()
  })

  it('stays closed after a decision, but open while a typed value is still undecided', async () => {
    const user = userEvent.setup(), done = { [f.ctq_id]: { action: 'CORRECT', actor: 'Lin', reason: 'r', value: '1' } }
    show({ outcome: 'PASS', reason: 'WITHIN_LIMITS' }, done)
    expect(screen.queryByRole('radio')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'sg.changeDec' }))
    expect(screen.queryByRole('radio', { name: 'sg.act.CONFIRM' })).not.toBeInTheDocument() // it would drop the typed value
    show({ outcome: 'NEEDS_REVIEW', reason: 'PARTIAL_OVERLAP' }, done)
    expect(screen.getByRole('radio', { name: 'sg.act.NOT_MET' })).toBeInTheDocument()
  })
})

it('never shows an accepted deviation as a plain pass', () => {
  const [one, ...others] = result.findings as unknown as Finding[]
  const c = { ...result, outcome: 'PASS', findings: [{ ...one, outcome: 'PASS', reason: 'JUDGED_MET' }, ...others.map((x) => ({ ...x, outcome: 'PASS', reason: 'WITHIN_LIMITS' }))] } as unknown as SpecCase
  const Page = () => <Results c={c} config={{ families: {} } as never} text={useSpecText()} busy={false} error={null} onReview={vi.fn()} onSignOff={vi.fn()} onRematerial={vi.fn()} />
  render(<Page />, { wrapper: MemoryRouter })
  expect(screen.getByText('全部合格（其中 1 項與預設規格不同）')).toBeInTheDocument()
  expect(screen.getAllByText('合格（與預設規格不同）').length).toBeGreaterThan(0)
})

it('has every text in both languages, except material and item names that the service gives in English', () => {
  const needed = Object.keys(zh).filter((k) => !k.startsWith('sg.ctq.') && !k.startsWith('sg.family.'))
  expect(Object.keys(en).sort()).toEqual(needed.sort())
  expect(i18n.exists('sg.title')).toBe(true)
  vi.unstubAllGlobals()
})
