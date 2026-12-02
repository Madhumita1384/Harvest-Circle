import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import en from './en'
import ta from './ta'

export const LANGUAGES = [
  { code: 'en', label: 'English' },
  { code: 'ta', label: 'தமிழ்' },
] as const

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ta: { translation: ta } },
  lng: localStorage.getItem('hc_lang') ?? 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
})

i18n.on('languageChanged', (lng) => {
  localStorage.setItem('hc_lang', lng)
  document.documentElement.lang = lng
})
document.documentElement.lang = i18n.language

export default i18n
