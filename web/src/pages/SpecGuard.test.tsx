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
  render(<App queryClient={new QueryClient({ defaultOptions: { queries: { retry: false } } })} />)
  const calls = () => fetch.mock.calls.map(([url, init]) => `${init?.method ?? 'GET'} ${String(url).split('?')[0]}`)
  return { fetch, calls }
}
const failure = (status: number, code: string) => () => Response.json({ error: { code } }, { status })

beforeEach(() => setLocale('zh-TW'))

describe('SpecGuard rules version', () => {
  it('leads from a sample to the results, and extracts only after the confirmation', async () => {
    const user = userEvent.setup()
    const { fetch, calls } = open('/specguard')
    await user.click(await screen.findByRole('button', { name: /接線盒/ }))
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
    await user.click(await screen.findByRole('button', { name: /接線盒/ }))
    expect(await screen.findByText(/暫存區已過期/)).toBeInTheDocument()
    await waitFor(() => expect(calls().filter((c) => c === `GET ${S}/session`)).toHaveLength(2))
  })

  it('shows that the service is not reachable', async () => {
    open('/specguard', { [`GET ${S}/session`]: () => Response.json({ detail: 'API_ORIGIN_NOT_CONFIGURED' }, { status: 502 }) })
    expect(await screen.findByText(/連不到檢測服務/)).toBeInTheDocument()
  })
})

describe('SpecGuard AI version', () => {
  it('is a labelled preview: every control is disabled and nothing is requested', async () => {
    const { fetch } = open('/specguard/ai')
    expect(await screen.findByText('AI 輔助版尚在開發中')).toBeInTheDocument()
    expect(screen.getByLabelText('AI 存取密碼')).toBeDisabled()
    for (const name of ['解鎖', '採用', '退回', /請 AI 協助/]) expect(screen.getByRole('button', { name })).toBeDisabled()
    expect(fetch).not.toHaveBeenCalled()
  })
})

it('has every text in both languages, except material and item names that the service gives in English', () => {
  const needed = Object.keys(zh).filter((k) => !k.startsWith('sg.ctq.') && !k.startsWith('sg.family.'))
  expect(Object.keys(en).sort()).toEqual(needed.sort())
  expect(i18n.exists('sg.title')).toBe(true)
  vi.unstubAllGlobals()
})
