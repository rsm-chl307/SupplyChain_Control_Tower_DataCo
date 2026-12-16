import { describe, expect, it } from 'vitest'
import baseEn from './generated/en.json'
import baseZh from './generated/zh-TW.json'
import overridesEn from './overrides.en.json'
import overridesZh from './overrides.zh-TW.json'
import webEn from './web.en.json'
import webZh from './web.zh-TW.json'
import { PAGES, navKey, titleKey } from '../pages/pages'

describe('locales', () => {
  it('web-only keys never override Streamlit keys and exist in both languages', () => {
    for (const key of Object.keys(webZh)) {
      expect(key.startsWith('web.')).toBe(true)
      expect(key in baseZh).toBe(false)
    }
    expect(Object.keys(webEn).sort()).toEqual(Object.keys(webZh).sort())
  })

  it('overrides only reword existing Streamlit keys, in both languages, keeping placeholders', () => {
    const zhBase = baseZh as Record<string, string>
    const enBase = baseEn as Record<string, string>
    expect(Object.keys(overridesEn).sort()).toEqual(Object.keys(overridesZh).sort())
    const slots = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort()
    for (const [key, value] of Object.entries(overridesZh as Record<string, string>)) {
      expect(key in zhBase, key).toBe(true)
      expect(slots(value), key).toEqual(slots(zhBase[key]))
      expect(slots((overridesEn as Record<string, string>)[key]), key).toEqual(slots(enBase[key]))
    }
  })

  it('every page has nav, title and subtitle text in both languages', () => {
    const zh = { ...baseZh, ...webZh } as Record<string, string>
    const en = { ...baseEn, ...webEn } as Record<string, string>
    for (const page of PAGES) {
      for (const key of [navKey(page.id), titleKey(page.id), page.subtitleKey]) {
        expect(zh[key], key).toBeTruthy()
        expect(en[key], key).toBeTruthy()
      }
    }
  })
})
