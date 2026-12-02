import { ImagePlus, Sprout } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import PriceInsight from '../../components/PriceInsight'
import { Alert, Badge, Button, Card, Checkbox, DemoBadge, Empty, ErrorState, Field, Input, Modal, PageHeader, Select, Spinner, StatusBadge, Textarea } from '../../components/ui'
import { api, assetUrl, patch, post } from '../../lib/api'
import { useCrops } from '../../lib/data'
import { cropName, dateOnly, dateTime, istDate, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Listing } from '../../lib/types'

export default function Inventory() {
  const [sp, setSp] = useSearchParams()
  const { data, loading, error, reload } = useApi<Listing[]>('/farmer/inventory?include_closed=true')
  const [edit, setEdit] = useState<Listing | null>(null)
  const adding = sp.get('add') === '1'
  const active = (data ?? []).filter((b) => ['active', 'paused', 'sold_out'].includes(b.status))
  const closed = (data ?? []).filter((b) => !['active', 'paused', 'sold_out'].includes(b.status))
  return (
    <div>
      <PageHeader title="My produce" subtitle="Each harvest batch is your stock. Listed batches can be bought directly; unlisted stock can still supply buyer requests."
        action={<Button variant="accent" onClick={() => setSp({ add: '1' })}><Sprout className="h-4 w-4" />Add harvest</Button>} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !active.length ? (
        <Empty icon={<Sprout className="h-10 w-10" />} title="No stock yet" text="Add what you have harvested (or will harvest) so buyers and requests can reach you." action={<Button onClick={() => setSp({ add: '1' })}>Add harvest</Button>} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {active.map((b) => (
            <Card key={b.id}>
              <div className="flex gap-3">
                {b.photo_url && <img src={assetUrl(b.photo_url)} alt="" className="h-16 w-16 rounded-lg object-cover" />}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 font-semibold">{cropName(b.crop)}{b.variety && <span className="font-normal text-gray-500">· {b.variety}</span>}<DemoBadge show={b.is_demo} /></div>
                    <StatusBadge status={b.status} />
                  </div>
                  <div className="mt-1 text-sm">{rupee(b.price_per_unit)}/{b.unit} · harvested {dateOnly(b.harvest_date)}</div>
                  <div className="mt-2 grid grid-cols-3 gap-2 text-center text-xs">
                    <div className="rounded-lg bg-leaf-50 p-1.5"><div className="font-bold text-leaf-700">{qty(b.quantity_available, b.unit)}</div>available</div>
                    <div className="rounded-lg bg-turmeric-50 p-1.5"><div className="font-bold text-turmeric-700">{b.quantity_reserved}</div>reserved</div>
                    <div className="rounded-lg bg-gray-50 p-1.5"><div className="font-bold">{b.quantity_sold}</div>sold</div>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-gray-500">
                    {b.is_listed ? <Badge tone="green">Listed for sale</Badge> : <Badge>Not listed (requests only)</Badge>}
                    <span>valid until {dateTime(b.valid_until)} · {b.batch_code}</span>
                  </div>
                  <Button size="sm" variant="secondary" className="mt-2" onClick={() => setEdit(b)}>Edit</Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
      {closed.length > 0 && (
        <details className="mt-6"><summary className="cursor-pointer text-sm text-gray-600">Closed batches ({closed.length})</summary>
          <ul className="mt-2 space-y-1 text-sm">{closed.map((b) => <li key={b.id}>{b.batch_code} · {b.crop.name} · sold {b.quantity_sold}/{b.quantity_total} {b.unit} · <StatusBadge status={b.status} /></li>)}</ul>
        </details>
      )}
      <AddBatch open={adding} onClose={() => setSp({})} onDone={() => { setSp({}); reload() }} />
      {edit && <EditBatch b={edit} onClose={() => setEdit(null)} onDone={() => { setEdit(null); reload() }} />}
    </div>
  )
}

function AddBatch({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => void }) {
  const crops = useCrops()
  const [f, setF] = useState({ crop_id: '', variety_id: '', unit: 'kg', quantity: '', price: '', harvest: istDate(0), harvested: 'yes', valid_days: '3', mode: 'both', min: '1', desc: '' })
  const [listed, setListed] = useState(true)
  const [photo, setPhoto] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const crop = crops.find((c) => String(c.id) === f.crop_id)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((s) => ({ ...s, [k]: e.target.value }))
  useEffect(() => { if (crop) setF((s) => ({ ...s, unit: crop.default_unit, variety_id: '' })) }, [crop?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const upload = async (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    try {
      const r = await api<{ url: string }>('/uploads/image', { method: 'POST', form: fd })
      setPhoto(r.url)
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  const submit = async () => {
    setErr(null)
    setBusy(true)
    try {
      await post('/farmer/inventory', {
        crop_id: Number(f.crop_id), variety_id: f.variety_id ? Number(f.variety_id) : null, unit: f.unit, quantity_total: Number(f.quantity),
        price_per_unit: Number(f.price), harvest_date: f.harvest, is_harvested: f.harvested === 'yes', is_listed: listed,
        valid_until: new Date(Date.now() + Number(f.valid_days) * 86400000).toISOString(), fulfilment_mode: f.mode,
        min_order_qty: Number(f.min), description: f.desc || null, photo_url: photo,
      })
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Modal open={open} onClose={onClose} title="Add harvest / stock">
      <div className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Crop"><Select value={f.crop_id} onChange={set('crop_id')}><option value="">Select…</option>{crops.map((c) => <option key={c.id} value={c.id}>{cropName(c)}</option>)}</Select></Field>
          <Field label="Variety"><Select value={f.variety_id} onChange={set('variety_id')} disabled={!crop}><option value="">—</option>{crop?.varieties.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</Select></Field>
          <Field label="Quantity"><Input type="number" min="0.5" step="0.5" value={f.quantity} onChange={set('quantity')} /></Field>
          <Field label="Unit"><Select value={f.unit} onChange={set('unit')}>{['kg', 'quintal', 'dozen', 'piece', 'bunch'].map((u) => <option key={u}>{u}</option>)}</Select></Field>
          <Field label={`Asking price (₹/${f.unit})`}><Input type="number" min="1" value={f.price} onChange={set('price')} /></Field>
          <Field label="Harvest date"><Input type="date" value={f.harvest} onChange={set('harvest')} /></Field>
          <Field label="Status"><Select value={f.harvested} onChange={set('harvested')}><option value="yes">Already harvested</option><option value="no">Will be harvested</option></Select></Field>
          <Field label="Listing valid for"><Select value={f.valid_days} onChange={set('valid_days')}>{[1, 2, 3, 5, 7].map((d) => <option key={d} value={d}>{d} day(s)</option>)}</Select></Field>
          <Field label="Collection / delivery"><Select value={f.mode} onChange={set('mode')}><option value="both">Delivery or farm pickup</option><option value="platform_delivery">Delivery only</option><option value="farm_pickup">Farm pickup only</option></Select></Field>
          <Field label="Smallest amount one buyer can order" hint="Usually 1. Buyers can't order less than this."
            error={f.min && f.quantity && Number(f.min) > Number(f.quantity) ? 'Cannot be more than the quantity you have' : undefined}>
            <Input type="number" min="0.5" step="0.5" value={f.min} onChange={set('min')} />
          </Field>
        </div>
        <Field label="Description (optional)"><Textarea value={f.desc} onChange={set('desc')} /></Field>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-leaf-700"><ImagePlus className="h-4 w-4" />{photo ? 'Photo added ✓' : 'Add a photo (JPEG/PNG, max 5 MB)'}
          <input type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} /></label>
        <Checkbox label="List publicly for direct purchase (buyers can order right away)" checked={listed} onChange={setListed} />
        {f.min && f.quantity && Number(f.min) === Number(f.quantity) && Number(f.quantity) > 1 && (
          <Alert tone="warn">With the smallest order equal to your whole quantity, buyers can only buy all {f.quantity} {f.unit} at once. Set it to 1 to allow smaller orders.</Alert>
        )}
        {crop && <PriceInsight cropId={crop.id} yourPrice={f.price && f.unit === 'kg' ? Number(f.price) : null} />}
        {err && <Alert tone="error">{err}</Alert>}
        <Button className="w-full" loading={busy} onClick={submit} disabled={!f.crop_id || !f.quantity || !f.price}>Save batch</Button>
      </div>
    </Modal>
  )
}

function EditBatch({ b, onClose, onDone }: { b: Listing; onClose: () => void; onDone: () => void }) {
  const [price, setPrice] = useState(String(b.price_per_unit))
  const [total, setTotal] = useState(String(b.quantity_total))
  const [minQty, setMinQty] = useState(String(b.min_order_qty))
  const [listed, setListed] = useState(b.is_listed)
  const [paused, setPaused] = useState(b.status === 'paused')
  const [err, setErr] = useState<string | null>(null)
  const save = async () => {
    try {
      await patch(`/farmer/inventory/${b.id}`, { price_per_unit: Number(price), quantity_total: Number(total), min_order_qty: Number(minQty),
        is_listed: listed, status: paused ? 'paused' : 'active' })
      onDone()
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  return (
    <Modal open onClose={onClose} title={`Edit ${b.crop.name} · ${b.batch_code}`}>
      <div className="space-y-3">
        <Field label={`Total quantity (${b.unit})`} hint={`Cannot go below reserved + sold (${(b.quantity_reserved ?? 0) + (b.quantity_sold ?? 0)})`}><Input type="number" value={total} onChange={(e) => setTotal(e.target.value)} /></Field>
        <Field label={`Price (₹/${b.unit})`} hint="Changes apply to new orders only"><Input type="number" value={price} onChange={(e) => setPrice(e.target.value)} /></Field>
        <Field label={`Smallest amount one buyer can order (${b.unit})`} hint="Usually 1"><Input type="number" min="0.5" step="0.5" value={minQty} onChange={(e) => setMinQty(e.target.value)} /></Field>
        <Checkbox label="Listed for direct purchase" checked={listed} onChange={setListed} />
        <Checkbox label="Pause this batch" checked={paused} onChange={setPaused} />
        {err && <Alert tone="error">{err}</Alert>}
        <Button className="w-full" onClick={save}>Save</Button>
      </div>
    </Modal>
  )
}
