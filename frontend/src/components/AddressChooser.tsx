import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { post } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Address } from '../lib/types'
import { LocationPicker, type PickedLocation } from './Maps'
import { Alert, Button, Field, Input } from './ui'

export type DeliveryTarget = { address_id: number } | { address_line: string; lat: number; lng: number }

/** Pick a saved address or add a new one (GPS or manual map pin). */
export function AddressChooser({ value, onChange }: { value: number | null; onChange: (a: Address) => void }) {
  const { t } = useTranslation()
  const { user, refresh } = useAuth()
  const addresses = user?.addresses ?? []
  const [adding, setAdding] = useState(addresses.length === 0)
  const [line, setLine] = useState('')
  const [hood, setHood] = useState('')
  const [loc, setLoc] = useState<PickedLocation | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const save = async () => {
    if (!loc || line.trim().length < 3) return setErr('Enter the address and set the point on the map.')
    setBusy(true)
    setErr(null)
    try {
      const a = await post<Address>('/me/addresses', { label: 'Home', address_line: line, neighbourhood: hood || null, ...loc, is_default: true })
      await refresh()
      onChange(a)
      setAdding(false)
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-2">
      {addresses.map((a) => (
        <label key={a.id} className={`flex cursor-pointer gap-3 rounded-xl p-3 ring-1 ${value === a.id ? 'bg-leaf-50 ring-leaf-400' : 'ring-gray-200'}`}>
          <input type="radio" className="mt-1 accent-leaf-600" checked={value === a.id} onChange={() => onChange(a)} />
          <span className="text-sm">
            <span className="font-semibold">{a.label}</span> — {a.address_line}
            <span className="block text-xs text-gray-500">{a.location_source === 'gps' ? 'GPS location' : 'Location set on map'}</span>
          </span>
        </label>
      ))}
      {!adding && <Button type="button" variant="ghost" size="sm" onClick={() => setAdding(true)}>+ Add another address</Button>}
      {adding && (
        <div className="space-y-3 rounded-xl bg-gray-50 p-3">
          <Field label={t('address')}><Input value={line} onChange={(e) => setLine(e.target.value)} placeholder="Door no, street, area, city" /></Field>
          <Field label="Neighbourhood"><Input value={hood} onChange={(e) => setHood(e.target.value)} placeholder="e.g. R.S. Puram" /></Field>
          <LocationPicker value={loc} onChange={setLoc} height={220}
            onAddress={(a) => { if (!line.trim() && a.label) setLine(a.label); if (!hood.trim() && a.village) setHood(a.village) }} />
          {err && <Alert tone="error">{err}</Alert>}
          <Button type="button" onClick={save} loading={busy}>{t('save')} address</Button>
        </div>
      )}
    </div>
  )
}
