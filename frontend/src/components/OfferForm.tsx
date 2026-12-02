import { useState } from 'react'
import { post } from '../lib/api'
import { useApi } from '../lib/hooks'
import { istDate, istToUtcIso, qty, rupee } from '../lib/format'
import type { Listing, Offer } from '../lib/types'
import PriceInsight from './PriceInsight'
import { Alert, Button, Field, Input, Select, Textarea } from './ui'

/** Farmer's offer for a request or a group. Shows the market reference; the farmer sets the price. */
export default function OfferForm({ target, cropId, unit, maxQty, deadlineDate, existing, onDone }:
  { target: { request_id?: number; group_id?: number }; cropId: number; unit: string; maxQty: number; deadlineDate: string; existing?: Offer | null; onDone: () => void }) {
  const inv = useApi<Listing[]>('/farmer/inventory')
  const batches = (inv.data ?? []).filter((b) => b.crop.id === cropId && b.status === 'active' && b.unit === unit && b.quantity_available > 0)
  const [f, setF] = useState({
    quantity: String(existing?.quantity_offered ?? maxQty), price: String(existing?.price_per_unit ?? ''), harvest: existing?.harvest_date ?? istDate(0),
    readyDate: deadlineDate, readyTime: '10:00', validHours: '12', batch: existing?.batch_id ? String(existing.batch_id) : '', note: existing?.note ?? '',
  })
  const [err, setErr] = useState<string | null>(null)
  const [ok, setOk] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((s) => ({ ...s, [k]: e.target.value }))
  const batch = batches.find((b) => String(b.id) === f.batch)

  const submit = async () => {
    setErr(null)
    setOk(null)
    setBusy(true)
    try {
      await post('/offers', {
        ...target, batch_id: f.batch ? Number(f.batch) : null, quantity_offered: Number(f.quantity), price_per_unit: Number(f.price),
        harvest_date: f.harvest, estimated_fulfilment_at: istToUtcIso(f.readyDate, f.readyTime),
        expires_at: new Date(Date.now() + Number(f.validHours) * 3600000).toISOString(), note: f.note || null,
      })
      setOk(existing ? 'Offer updated. The buyer has been notified.' : 'Offer sent. The buyer has been notified.')
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <PriceInsight cropId={cropId} yourPrice={f.price ? Number(f.price) : null} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={`Quantity you can supply (${unit})`} hint={`Up to ${qty(maxQty, unit)} still needed`}><Input type="number" min="0.5" step="0.5" max={maxQty} value={f.quantity} onChange={set('quantity')} /></Field>
        <Field label={`Your price (₹/${unit})`} hint="You set the price. The market reference above is for information only."><Input type="number" min="1" value={f.price} onChange={set('price')} /></Field>
        <Field label="Supply from stock (optional)" hint="Choose a harvested batch, or leave empty if you will harvest — you’ll pick the batch when confirming">
          <Select value={f.batch} onChange={set('batch')}>
            <option value="">Will harvest / decide later</option>
            {batches.map((b) => <option key={b.id} value={b.id}>{b.batch_code} · {qty(b.quantity_available, b.unit)} @ {rupee(b.price_per_unit)}</option>)}
          </Select>
        </Field>
        <Field label="Harvest date"><Input type="date" value={f.harvest} onChange={set('harvest')} /></Field>
        <Field label="Ready for pickup / delivery by"><div className="flex gap-1"><Input type="date" value={f.readyDate} max={deadlineDate} onChange={set('readyDate')} /><Input type="time" value={f.readyTime} onChange={set('readyTime')} /></div></Field>
        <Field label="Offer valid for">
          <Select value={f.validHours} onChange={set('validHours')}>{[2, 6, 12, 24, 48].map((h) => <option key={h} value={h}>{h} hours</option>)}</Select>
        </Field>
        <Field label="Note to buyer (optional)" className="sm:col-span-2"><Textarea value={f.note} onChange={set('note')} placeholder="e.g. naturally grown, semi-ripe" /></Field>
      </div>
      {batch && Number(f.quantity) > batch.quantity_available && <Alert tone="warn">That batch only has {qty(batch.quantity_available, unit)} available.</Alert>}
      <Alert>An offer is not a sale. If the buyer selects it, you must confirm again — stock is reserved only at that moment.</Alert>
      {err && <Alert tone="error">{err}</Alert>}
      {ok && <Alert tone="success">{ok}</Alert>}
      <Button size="lg" className="w-full" loading={busy} onClick={submit} disabled={!f.price || !f.quantity}>{existing ? 'Update offer' : 'Send offer'}</Button>
    </div>
  )
}
