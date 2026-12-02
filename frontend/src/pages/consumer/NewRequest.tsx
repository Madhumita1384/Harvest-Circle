import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AddressChooser } from '../../components/AddressChooser'
import DeliveringTo from '../../components/DeliveringTo'
import { Alert, Button, Card, Checkbox, Field, Input, PageHeader, Select, Textarea } from '../../components/ui'
import { post } from '../../lib/api'
import { useCrops, useHomeLocation } from '../../lib/data'
import { cropName, istDate } from '../../lib/format'
import type { DemandRequest } from '../../lib/types'

export interface NearestFarmer { name: string; village: string; district: string; distance_km: number; has_stock: boolean }

/** Explains a no-match: who the closest farmer for this crop is, and whether widening the radius can help. */
export function NearestText({ nearest, radius }: { nearest?: NearestFarmer[]; radius: number }) {
  if (!nearest) return null
  if (!nearest.length) return <span> No registered farmer offers this crop anywhere yet.</span>
  const n = nearest[0]
  return (
    <span>
      {' '}The nearest farmer with it is <b>{n.name}</b> in {n.village}, {n.district} — <b>{n.distance_km} km</b> away.
      {n.distance_km > 100
        ? ' That is beyond the 100 km maximum — please check that your delivery address is correct (use “Change” at the top of the page).'
        : n.distance_km > radius ? ` Increase the search radius to ${n.distance_km <= 50 ? 50 : 100} km to include them.` : ''}
    </span>
  )
}

export default function NewRequest() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const [sp] = useSearchParams()
  const crops = useCrops()
  const home = useHomeLocation()
  const [f, setF] = useState({
    crop_id: sp.get('crop') ?? '', variety_id: '', quantity: '5', unit: 'kg', budget: '', required_date: istDate(1),
    window_start: '', window_end: '18:00', fulfil: 'delivery', radius: '25', notes: '',
  })
  const [allowPartial, setAllowPartial] = useState(true)
  const [notify, setNotify] = useState(true)
  const [addressId, setAddressId] = useState<number | null>(home?.id ?? null)
  const [preview, setPreview] = useState<{ eligible_count: number; nearest?: NearestFarmer[] } | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const crop = crops.find((c) => String(c.id) === f.crop_id)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((s) => ({ ...s, [k]: e.target.value }))

  useEffect(() => {
    if (crop) setF((s) => ({ ...s, unit: crop.default_unit, variety_id: '' }))
  }, [crop?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const body = () => ({
    crop_id: Number(f.crop_id), variety_id: f.variety_id ? Number(f.variety_id) : null, quantity: Number(f.quantity), unit: f.unit,
    budget_per_unit: f.budget ? Number(f.budget) : null, required_date: f.required_date,
    window_start: f.window_start || null, window_end: f.window_end || null, fulfilment_preference: f.fulfil,
    allow_partial: allowPartial, search_radius_km: Number(f.radius), notes: f.notes || null, notify_when_available: notify,
    address_id: addressId,
  })

  // live eligibility preview (nothing is saved)
  useEffect(() => {
    setPreview(null)
    if (!f.crop_id || !addressId || !(Number(f.quantity) > 0)) return
    const h = window.setTimeout(() => {
      post<{ eligible_count: number; nearest?: NearestFarmer[] }>('/requests/preview', body()).then(setPreview).catch(() => {})
    }, 400)
    return () => window.clearTimeout(h)
  }, [f.crop_id, f.quantity, f.required_date, f.radius, addressId, allowPartial]) // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async () => {
    setErr(null)
    if (!f.crop_id) return setErr('Choose a crop')
    if (!addressId) return setErr('Choose or add a delivery address')
    setBusy(true)
    try {
      const r = await post<{ request: DemandRequest; eligible_farmers: number }>('/requests', body())
      nav(`/consumer/requests/${r.request.id}`)
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeader back="/consumer/requests" title={t('newRequest')} subtitle="Nearby farmers who grow this crop are notified and reply with their real quantity, price and timing." />
      <DeliveringTo />
      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('crop')}>
              <Select value={f.crop_id} onChange={set('crop_id')}>
                <option value="">Select…</option>
                {crops.map((c) => <option key={c.id} value={c.id}>{cropName(c)}</option>)}
              </Select>
            </Field>
            <Field label={t('variety')}>
              <Select value={f.variety_id} onChange={set('variety_id')} disabled={!crop}>
                <option value="">{t('anyVariety')}</option>
                {crop?.varieties.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
              </Select>
            </Field>
            <Field label={t('quantity')}><Input type="number" min="0.5" step="0.5" value={f.quantity} onChange={set('quantity')} /></Field>
            <Field label={t('unit')}>
              <Select value={f.unit} onChange={set('unit')}>{['kg', 'dozen', 'piece', 'bunch', 'quintal'].map((u) => <option key={u}>{u}</option>)}</Select>
            </Field>
            <Field label={t('deliveryDate')}><Input type="date" min={istDate(0)} value={f.required_date} onChange={set('required_date')} /></Field>
            <div className="grid grid-cols-2 gap-2">
              <Field label="From (optional)"><Input type="time" value={f.window_start} onChange={set('window_start')} /></Field>
              <Field label="Before"><Input type="time" value={f.window_end} onChange={set('window_end')} /></Field>
            </div>
            <Field label={t('budget')} hint="Visible to farmers; they may still offer a different price"><Input type="number" min="1" value={f.budget} onChange={set('budget')} placeholder="₹ per unit" /></Field>
            <Field label={t('radius')}>
              <Select value={f.radius} onChange={set('radius')}>{[5, 10, 25, 50, 100].map((r) => <option key={r} value={r}>{r} km</option>)}</Select>
            </Field>
            <Field label="Fulfilment" className="sm:col-span-2">
              <Select value={f.fulfil} onChange={set('fulfil')}><option value="delivery">{t('delivery')}</option><option value="self_pickup">{t('selfPickup')}</option></Select>
            </Field>
            <Field label={t('notes')} className="sm:col-span-2"><Textarea value={f.notes} onChange={set('notes')} placeholder="e.g. semi-ripe, for cooking tomorrow" /></Field>
            <div className="space-y-2 sm:col-span-2">
              <Checkbox label={t('allowPartial')} checked={allowPartial} onChange={setAllowPartial} />
              <Checkbox label={t('notifyWhenAvailable')} checked={notify} onChange={setNotify} />
            </div>
          </div>
        </Card>
        <div className="space-y-4 lg:col-span-2">
          <Card title={t('address')}><AddressChooser value={addressId} onChange={(a) => setAddressId(a.id)} /></Card>
          {preview && (preview.eligible_count > 0
            ? <Alert tone="success">{preview.eligible_count} farmer{preview.eligible_count > 1 ? 's' : ''} within {f.radius} km can be asked. They decide whether to offer — nothing is guaranteed until a farmer confirms.</Alert>
            : <Alert tone="warn">
                <b>No farmer within {f.radius} km of your delivery address</b> currently grows or stocks this for that date.
                <NearestText nearest={preview.nearest} radius={Number(f.radius)} />
                {' '}You can post anyway and we’ll notify you if it becomes available nearby.
              </Alert>)}
          {err && <Alert tone="error">{err}</Alert>}
          <Button size="lg" className="w-full" onClick={submit} loading={busy}>Send request to farmers</Button>
          <p className="text-xs text-gray-500">You will not be charged anything until you choose an offer and the farmer confirms it.</p>
        </div>
      </div>
    </div>
  )
}
