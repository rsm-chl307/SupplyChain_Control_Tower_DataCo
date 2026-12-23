import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import baseEn from './locales/generated/en.json'
import baseZh from './locales/generated/zh-TW.json'
import overridesEn from './locales/overrides.en.json'
import overridesZh from './locales/overrides.zh-TW.json'
import specguardEn from './locales/specguard.en.json'
import specguardZh from './locales/specguard.zh-TW.json'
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

// Overrides reword a few Streamlit strings for the web app only (Owner W1 review); dashboard/locales is untouched.
// Streamlit locale strings use single-brace placeholders ("{n}") and dotted keys.
void i18n.use(initReactI18next).init({
  resources: {
    'zh-TW': { translation: { ...baseZh, ...overridesZh, ...webZh, ...specguardZh } },
    en: { translation: { ...baseEn, ...overridesEn, ...webEn, ...specguardEn } },
  },
  lng: storedLocale(),
  fallbackLng: DEFAULT_LOCALE,
  keySeparator: false,
  nsSeparator: false,
  interpolation: { escapeValue: false, prefix: '{', suffix: '}' },
  returnNull: false,
})

export default i18n
