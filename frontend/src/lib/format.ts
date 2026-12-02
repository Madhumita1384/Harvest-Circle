import i18n from '../i18n'

const IST = 'Asia/Kolkata'

export const rupee = (v: number | null | undefined, digits = 0) =>
  v == null ? '—' : `₹${Number(v).toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: 0 })}`

export const qty = (v: number, unit: string) => `${Number(v).toLocaleString('en-IN', { maximumFractionDigits: 2 })} ${unit}`

/** API datetimes are UTC ISO strings ending in Z; display in IST. */
export function dateTime(iso?: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString(i18n.language === 'ta' ? 'ta-IN' : 'en-IN', {
    timeZone: IST, day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit',
  })
}

/** Plain dates (YYYY-MM-DD) are already local IST dates. */
export function dateOnly(d?: string | null): string {
  if (!d) return '—'
  const [y, m, day] = d.split('-').map(Number)
  const otherYear = y !== new Date().getFullYear()
  return new Date(Date.UTC(y, m - 1, day)).toLocaleDateString(i18n.language === 'ta' ? 'ta-IN' : 'en-IN', {
    timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short', ...(otherYear ? { year: 'numeric' } : {}),
  })
}

export function timeOnly(t?: string | null): string {
  if (!t) return ''
  const [h, m] = t.split(':').map(Number)
  const d = new Date(Date.UTC(2000, 0, 1, h, m))
  return d.toLocaleTimeString('en-IN', { timeZone: 'UTC', hour: 'numeric', minute: '2-digit' })
}

export function windowText(start?: string | null, end?: string | null): string {
  if (start && end) return `${timeOnly(start)} – ${timeOnly(end)}`
  if (end) return `${i18n.t('before')} ${timeOnly(end)}`
  if (start) return `${i18n.t('after')} ${timeOnly(start)}`
  return i18n.t('anyTime')
}

export function relative(iso: string): string {
  const diff = (new Date(iso).getTime() - Date.now()) / 60000
  const abs = Math.abs(diff)
  const rtf = new Intl.RelativeTimeFormat(i18n.language === 'ta' ? 'ta' : 'en', { numeric: 'auto' })
  if (abs < 60) return rtf.format(Math.round(diff), 'minute')
  if (abs < 60 * 24) return rtf.format(Math.round(diff / 60), 'hour')
  return rtf.format(Math.round(diff / 1440), 'day')
}

/** today / tomorrow in IST as YYYY-MM-DD */
export function istDate(offsetDays = 0): string {
  const d = new Date(Date.now() + offsetDays * 86400000)
  return d.toLocaleDateString('en-CA', { timeZone: IST })
}

export function cropName(c: { name: string; name_ta?: string | null }): string {
  return i18n.language === 'ta' && c.name_ta ? `${c.name_ta} (${c.name})` : c.name
}

/** Convert an IST local date + time ("HH:MM") to a UTC ISO string for the API. */
export function istToUtcIso(date: string, time: string): string {
  return new Date(`${date}T${time}:00+05:30`).toISOString()
}
