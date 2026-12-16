import { describe, expect, it } from 'vitest'
import i18n from '../i18n'
import { exportCsv } from './actionCsv'
import { causeText, shortNumber, translateRisk } from './riskText'

// Expected strings come from dashboard/risk_text.translate (Streamlit venv), so the copy stays in step.
const SAMPLES = ['28153.2 units were not fulfilled in their demand week; 2992.8 units of backlog remain at horizon end; horizon demand fulfillment is 96.7%; 314.652 HOURS of production requirement was unmet',
  'Workload factor: 0.02457 workload units per product unit', 'Priority: 2; allocation order: 5',
  'no inventory remains at horizon end', 'ending inventory of 12.04 units is at or below the watch level', 'Something unknown']
const EXPECTED: Record<string, string[]> = {
  'zh-TW': ['28,153.2 件需求未在當週滿足；規劃期末仍有 2,992.8 件欠單；整個規劃期間的需求滿足率為 96.7%；有 314.7 小時的生產需求未能排入產能',
    '每件耗用產能：每件產品用掉 0.025 個產能單位', '規劃優先順序：2；分配順序：5', '規劃期末已沒有庫存', '期末庫存 12 件，已低於或等於注意門檻', 'Something unknown'],
  en: ['28,153.2 units were not fulfilled in their demand week; 2,992.8 units of backlog remain at horizon end; horizon demand fulfillment is 96.7%; 314.7 hours of production requirement was unmet',
    'Capacity used per unit: 0.025 capacity units per product unit', 'Priority: 2; allocation order: 5',
    'no inventory remains at horizon end', 'ending inventory of 12 units is at or below the watch level', 'Something unknown'],
}

describe('risk text', () => {
  for (const locale of ['zh-TW', 'en']) {
    it(`matches dashboard/risk_text.translate in ${locale}`, async () => {
      await i18n.changeLanguage(locale)
      expect(SAMPLES.map((s) => translateRisk(s, i18n.t, locale === 'zh-TW'))).toEqual(EXPECTED[locale])
    })
  }

  it('rounds like risk_text._short_number', () => {
    expect(shortNumber('169.083')).toBe('169.1')
    expect(shortNumber('1200.02')).toBe('1,200')
    expect(shortNumber('0.0094162')).toBe('0.0094')
    expect(shortNumber('96.7%')).toBe('96.7%')
  })

  it('words action causes with the Streamlit keys', async () => {
    await i18n.changeLanguage('zh-TW')
    expect(causeText({ cause: 'MATERIAL', detail: 'Waterproof breathable membrane' }, i18n.t)).toBe('原料不足：Waterproof breathable membrane')
    expect(causeText({ cause: 'DEMAND_EXCEEDS_AVAILABLE', detail: '' }, i18n.t)).toBe('需求超過可供應量')
    expect(causeText({ cause: 'none_in_window', detail: '' }, i18n.t)).toBe('先出貨給較早的欠單（這幾週生產沒有缺口）')
  })

  it('exports one CSV with a BOM, localized headers and the done column last', async () => {
    await i18n.changeLanguage('zh-TW')
    const csv = exportCsv([
      { group: 'short', count: 1, open: 0, rows: [{ Item_ID: 'P1|1010', Product: 'Socks, blue (1010)', Plant: 'P1', Quantity: 120,
        Cause: { cause: 'LINE_CAPACITY', detail: 'P1-SK' }, Done: true }] },
    ], i18n.t)
    expect(csv.startsWith('﻿類別,產品,工廠,數量,主要原因,完成\n')).toBe(true)
    expect(csv).toContain('未來幾週會缺貨的產品,"Socks, blue (1010)",P1,120,產能不足：產線 P1-SK（含備線）已滿,True')
  })
})
