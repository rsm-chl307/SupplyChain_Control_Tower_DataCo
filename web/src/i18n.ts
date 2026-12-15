import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import baseEn from './locales/generated/en.json'
import baseZh from './locales/generated/zh-TW.json'
import webEn from './locales/web.en.json'
import webZh from './locales/web.zh-TW.json'

export const LOCALES = ['zh-TW', 'en'] as const
export type Locale = (typeof LOCALES)[number]
export const DEFAULT_LOCALE: Locale = 'zh-TW'
const STORAGE_KEY = 'ct.locale'

export function storedLocale(): Locale {
  const value = typeof localStorage === 'undefined' ? null : localStorage.getItem(STORAGE_KEY)
  return (LOCALES as readonly string[]).includes(value ?? '') ? (value as Locale) : DEFAULT_LOCALE
}

export function setLocale(locale: Locale): void {
  localStorage.setItem(STORAGE_KEY, locale)
  void i18n.changeLanguage(locale)
  document.documentElement.lang = locale === 'zh-TW' ? 'zh-Hant' : 'en'
}

// Streamlit locale strings use single-brace placeholders ("{n}") and dotted keys.
void i18n.use(initReactI18next).init({
  resources: {
    'zh-TW': { translation: { ...baseZh, ...webZh } },
    en: { translation: { ...baseEn, ...webEn } },
  },
  lng: storedLocale(),
  fallbackLng: DEFAULT_LOCALE,
  keySeparator: false,
  nsSeparator: false,
  interpolation: { escapeValue: false, prefix: '{', suffix: '}' },
  returnNull: false,
})

export default i18n
