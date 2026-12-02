import { useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { LocationPicker, type FoundAddress, type PickedLocation } from '../../components/Maps'
import { Alert, Button, Field, Input, Select } from '../../components/ui'
import { ApiError } from '../../lib/api'
import { homeFor, useAuth } from '../../lib/auth'
import { AuthShell } from './Login'

const ROLES = ['consumer', 'farmer', 'agent'] as const
type Errors = Record<string, string>

/** Same rule as the server: accepts +91, spaces, dashes and a leading 0. */
export function normalizePhone(v: string): string {
  let d = v.replace(/\D/g, '')
  if (d.length === 12 && d.startsWith('91')) d = d.slice(2)
  else if (d.length === 11 && d.startsWith('0')) d = d.slice(1)
  return d
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/

export default function Register() {
  const { role } = useParams<{ role: (typeof ROLES)[number] }>()
  const { t, i18n } = useTranslation()
  const { register } = useAuth()
  const nav = useNavigate()
  const [f, setF] = useState<Record<string, string>>({ state: 'Tamil Nadu', vehicle_type: 'two_wheeler' })
  const [loc, setLoc] = useState<PickedLocation | null>(null)
  const [errors, setErrors] = useState<Errors>({})
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const autoFilled = useRef<Record<string, string>>({})
  const [filledFromMap, setFilledFromMap] = useState(false)
  if (!role || !ROLES.includes(role)) return <Navigate to="/register/consumer" replace />

  const set = (k: string) => (e: { target: { value: string } }) => {
    setF((s) => ({ ...s, [k]: e.target.value }))
    setErrors((x) => ({ ...x, [k]: '' }))
  }

  /** Fill address fields from the chosen map point — only fields the user left empty or that we filled before. */
  const fillFromMap = (a: FoundAddress) => {
    const map: Record<string, string | null | undefined> = role === 'farmer'
      ? { village: a.village, district: a.district, state: a.state, pincode: a.pincode, farm_address: a.label }
      : role === 'consumer'
        ? { address_line: a.label, neighbourhood: a.village, pincode: a.pincode }
        : { operating_area: a.city ?? a.district ?? a.village }
    setF((s) => {
      const next = { ...s }
      for (const [k, v] of Object.entries(map)) {
        if (!v) continue
        const val = k === 'pincode' ? v.replace(/\s/g, '') : v
        if (!s[k] || s[k] === autoFilled.current[k]) {
          next[k] = val
          autoFilled.current[k] = val
        }
      }
      return next
    })
    setFilledFromMap(Object.values(map).some(Boolean))
  }

  const validate = (): Errors => {
    const e: Errors = {}
    if (!f.name || f.name.trim().length < 2) e.name = 'Enter your full name'
    if (!/^[6-9]\d{9}$/.test(normalizePhone(f.phone ?? ''))) e.phone = 'Enter a 10-digit mobile number, e.g. 98765 43210'
    if (!EMAIL_RE.test((f.email ?? '').trim())) e.email = 'Enter a valid email, e.g. name@gmail.com'
    if (!f.password || f.password.length < 8) e.password = 'At least 8 characters'
    else if (!/[a-zA-Z]/.test(f.password) || !/\d/.test(f.password)) e.password = 'Use both letters and numbers'
    if (f.password !== f.password2) e.password2 = 'Passwords do not match'
    if (f.pincode && !/^\d{6}$/.test(f.pincode.trim())) e.pincode = 'PIN code must be 6 digits'
    if (role === 'farmer') {
      for (const k of ['farm_address', 'village', 'district', 'state']) if (!f[k]?.trim()) e[k] = 'Required'
      if (!loc) e.location = 'Set your farm location: search your village, use GPS, or tap the map'
    }
    if (role === 'consumer' && f.address_line?.trim() && !loc) e.location = 'Set the delivery point on the map, or clear the address'
    if (role === 'agent') {
      if (!f.vehicle_reg_no?.trim()) e.vehicle_reg_no = 'Required'
      if (!f.operating_area?.trim()) e.operating_area = 'Required'
    }
    return e
  }

  const submit = async (ev: FormEvent) => {
    ev.preventDefault()
    setErr(null)
    const e = validate()
    setErrors(e)
    if (Object.values(e).some(Boolean)) {
      setErr('Please fix the highlighted fields.')
      return
    }
    const base = { name: f.name.trim(), phone: normalizePhone(f.phone), email: f.email.trim().toLowerCase(), password: f.password,
      preferred_language: i18n.language }
    const pin = f.pincode?.trim() || null
    let body: Record<string, unknown>
    if (role === 'farmer') {
      body = { ...base, farm_name: f.farm_name?.trim() || null, farm_address: f.farm_address.trim(), village: f.village.trim(),
        district: f.district.trim(), state: f.state.trim(), pincode: pin, land_size_acres: f.land ? Number(f.land) : null, ...loc }
    } else if (role === 'consumer') {
      body = { ...base, address: loc && f.address_line?.trim() ? { label: 'Home', address_line: f.address_line.trim(),
        neighbourhood: f.neighbourhood?.trim() || null, city: null, pincode: pin, ...loc, is_default: true } : null }
    } else {
      body = { ...base, vehicle_type: f.vehicle_type, vehicle_reg_no: f.vehicle_reg_no.trim(), operating_area: f.operating_area.trim(),
        base_lat: loc?.lat ?? null, base_lng: loc?.lng ?? null }
    }
    setBusy(true)
    try {
      const u = await register(role, body)
      nav(homeFor(u.role))
    } catch (x) {
      const apiErr = x as ApiError
      if (apiErr.fields && Object.keys(apiErr.fields).length) {
        setErrors(apiErr.fields)
        setErr('Please fix the highlighted fields.')
      } else setErr(apiErr.message)
    } finally {
      setBusy(false)
    }
  }

  const fe = (k: string) => errors[k] || undefined
  return (
    <AuthShell wide>
      <div className="mb-5 flex gap-1 rounded-xl bg-gray-100 p-1">
        {ROLES.map((r) => (
          <Link key={r} to={`/register/${r}`} className={`flex-1 rounded-lg py-2 text-center text-sm font-semibold ${r === role ? 'bg-white text-leaf-700 shadow' : 'text-gray-600'}`}>{t(r)}</Link>
        ))}
      </div>
      <h1 className="text-2xl font-bold">{t('register')} — {t(role)}</h1>
      {role === 'agent' && <Alert className="mt-3">New delivery-agent accounts are reviewed by an administrator before you can receive deliveries.</Alert>}
      <form onSubmit={submit} noValidate className="mt-5 grid gap-4 sm:grid-cols-2">
        <Field label={t('name')} error={fe('name')}><Input autoComplete="name" value={f.name ?? ''} onChange={set('name')} /></Field>
        <Field label={t('phone')} hint="e.g. 98765 43210 or +91 98765 43210" error={fe('phone')}>
          <Input type="tel" inputMode="tel" autoComplete="tel" value={f.phone ?? ''} onChange={set('phone')} />
        </Field>
        <Field label={t('email')} error={fe('email')}><Input type="email" autoComplete="email" value={f.email ?? ''} onChange={set('email')} /></Field>
        <div className="hidden sm:block" />
        <Field label={t('password')} hint="At least 8 characters, with letters and numbers" error={fe('password')}>
          <Input type="password" autoComplete="new-password" value={f.password ?? ''} onChange={set('password')} />
        </Field>
        <Field label="Confirm password" error={fe('password2')}><Input type="password" autoComplete="new-password" value={f.password2 ?? ''} onChange={set('password2')} /></Field>

        <div className="sm:col-span-2">
          <div className="mb-1 text-sm font-medium">
            {role === 'farmer' ? 'Farm location (required)' : role === 'agent' ? 'Usual base location (optional)' : 'Delivery location (optional — you can add it later)'}
          </div>
          <LocationPicker value={loc} onChange={(v) => { setLoc(v); setFilledFromMap(false); setErrors((x) => ({ ...x, location: '', lat: '', lng: '' })) }} onAddress={fillFromMap} />
          {(errors.location || errors.lat) && <p className="mt-1 text-xs text-red-600">{errors.location || errors.lat}</p>}
          {loc && filledFromMap && <p className="mt-1 text-xs text-leaf-700">✓ Address fields below were filled from the map — please check and correct them if needed.</p>}
        </div>

        {role === 'farmer' && (<>
          <Field label="Farm address" className="sm:col-span-2" error={fe('farm_address')}><Input value={f.farm_address ?? ''} onChange={set('farm_address')} /></Field>
          <Field label="Village" error={fe('village')}><Input value={f.village ?? ''} onChange={set('village')} /></Field>
          <Field label="District" error={fe('district')}><Input value={f.district ?? ''} onChange={set('district')} /></Field>
          <Field label="State" error={fe('state')}><Input value={f.state ?? ''} onChange={set('state')} /></Field>
          <Field label="PIN code" error={fe('pincode')}><Input inputMode="numeric" maxLength={6} value={f.pincode ?? ''} onChange={set('pincode')} /></Field>
          <Field label="Farm name (optional)"><Input value={f.farm_name ?? ''} onChange={set('farm_name')} /></Field>
          <Field label="Land size in acres (optional)" hint="Helps us prioritise small & marginal farmers" error={fe('land_size_acres')}><Input type="number" step="0.1" min="0" value={f.land ?? ''} onChange={set('land')} /></Field>
        </>)}
        {role === 'consumer' && (<>
          <Field label="Delivery address (optional now)" className="sm:col-span-2" error={fe('address_line')}><Input value={f.address_line ?? ''} onChange={set('address_line')} placeholder="Door no, street, area, city" /></Field>
          <Field label="Neighbourhood"><Input value={f.neighbourhood ?? ''} onChange={set('neighbourhood')} placeholder="e.g. R.S. Puram" /></Field>
          <Field label="PIN code" error={fe('pincode')}><Input inputMode="numeric" maxLength={6} value={f.pincode ?? ''} onChange={set('pincode')} /></Field>
        </>)}
        {role === 'agent' && (<>
          <Field label="Vehicle type"><Select value={f.vehicle_type} onChange={set('vehicle_type')}>
            <option value="bicycle">Bicycle</option><option value="two_wheeler">Two-wheeler</option>
            <option value="three_wheeler">Three-wheeler</option><option value="mini_truck">Mini truck</option><option value="other">Other</option>
          </Select></Field>
          <Field label="Vehicle registration no." error={fe('vehicle_reg_no')}><Input value={f.vehicle_reg_no ?? ''} onChange={set('vehicle_reg_no')} placeholder="TN37AB1234" /></Field>
          <Field label="Preferred operating area" className="sm:col-span-2" error={fe('operating_area')}><Input value={f.operating_area ?? ''} onChange={set('operating_area')} placeholder="e.g. Coimbatore city" /></Field>
        </>)}

        {err && <Alert tone="error" className="sm:col-span-2">{err}</Alert>}
        <Button size="lg" className="sm:col-span-2" loading={busy}>{t('register')}</Button>
      </form>
      <p className="mt-4 text-sm text-gray-600">{t('haveAccount')} <Link to="/login" className="font-semibold text-leaf-700">{t('login')}</Link></p>
    </AuthShell>
  )
}
