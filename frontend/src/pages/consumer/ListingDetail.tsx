import { Leaf } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { AddressChooser } from '../../components/AddressChooser'
import PriceInsight from '../../components/PriceInsight'
import { Alert, Button, Card, DemoBadge, ErrorState, FarmerChip, Field, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { assetUrl, newIdempotencyKey, post } from '../../lib/api'
import { useHomeLocation } from '../../lib/data'
import { cropName, dateOnly, dateTime, istDate, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Listing, Order } from '../../lib/types'

export default function ListingDetail() {
  const { id } = useParams()
  const { t } = useTranslation()
  const nav = useNavigate()
  const home = useHomeLocation()
  const { data: l, loading, error, reload } = useApi<Listing>(`/listings/${id}${home ? `?lat=${home.lat}&lng=${home.lng}` : ''}`)
  const [quantity, setQuantity] = useState('')
  const [addressId, setAddressId] = useState<number | null>(home?.id ?? null)
  const [fulfil, setFulfil] = useState<'delivery' | 'self_pickup'>('delivery')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const idem = useMemo(() => newIdempotencyKey(), [])

  if (loading) return <Spinner />
  if (error || !l) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  const q = Number(quantity) || 0
  const goods = q * l.price_per_unit
  const estDelivery = l.farmer.distance_km != null && fulfil === 'delivery' ? Math.round(25 + 4 * l.farmer.distance_km) : 0

  const order = async () => {
    setErr(null)
    if (q < l.min_order_qty || q > l.quantity_available) return setErr(`Enter between ${l.min_order_qty} and ${l.quantity_available} ${l.unit}`)
    if (!addressId) return setErr('Choose a delivery address')
    setBusy(true)
    try {
      const o = await post<Order>(`/listings/${l.id}/order`, { quantity: q, address_id: addressId, fulfilment: fulfil, delivery_date: istDate(0), idempotency_key: idem })
      nav(`/consumer/orders/${o.id}`)
    } catch (e) {
      setErr((e as Error).message)
      reload()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader back="/consumer/browse" title={<span className="flex items-center gap-2">{cropName(l.crop)} <DemoBadge show={l.is_demo} /></span>} subtitle={l.variety ?? undefined} />
      <div className="grid gap-5 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <Card>
            <div className="flex gap-4">
              <div className="flex h-28 w-28 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-leaf-50">
                {l.photo_url ? <img src={assetUrl(l.photo_url)} alt="" className="h-full w-full object-cover" /> : <Leaf className="h-10 w-10 text-leaf-400" />}
              </div>
              <div className="space-y-1 text-sm">
                <div className="text-2xl font-bold text-leaf-700">{rupee(l.price_per_unit)}<span className="text-base font-medium text-gray-500">/{l.unit}</span></div>
                <div>{qty(l.quantity_available, l.unit)} available (min {l.min_order_qty} {l.unit})</div>
                <div>{t('harvestDate')}: {dateOnly(l.harvest_date)} · listing valid until {dateTime(l.valid_until)}</div>
                <div className="text-gray-500">Batch {l.batch_code} · {l.fulfilment_mode.replace('_', ' ')}</div>
              </div>
            </div>
            {l.description && <p className="mt-3 text-sm text-gray-700">{l.description}</p>}
            <div className="mt-3 border-t border-gray-100 pt-3"><FarmerChip f={l.farmer} /></div>
            {l.farmer.reliability && (
              <p className="mt-1 text-xs text-gray-500">
                {l.farmer.reliability.is_new ? 'New on HarvestCircle' : `${l.farmer.reliability.completed_orders} completed orders`}
                {l.farmer.reliability.rating_avg && ` · ★ ${l.farmer.reliability.rating_avg} (${l.farmer.reliability.rating_count})`} ·{' '}
                <Link className="text-leaf-700 underline" to={`/farmers/${l.farmer.id}`}>Farmer profile</Link>
              </p>
            )}
            <p className="mt-3 text-xs text-gray-500">Quality and description are the farmer’s responsibility. If something is wrong you can raise a complaint after delivery.</p>
          </Card>
          <PriceInsight cropId={l.crop.id} lat={l.farmer.approx_lat} lng={l.farmer.approx_lng} compact />
        </div>
        <Card title="Order now" className="lg:col-span-2">
          <div className="space-y-4">
            <Field label={`${t('quantity')} (${l.unit})`}><Input type="number" min={l.min_order_qty} max={l.quantity_available} step="0.5" value={quantity} onChange={(e) => setQuantity(e.target.value)} /></Field>
            <Field label="Fulfilment">
              <Select value={fulfil} onChange={(e) => setFulfil(e.target.value as 'delivery' | 'self_pickup')}>
                {l.fulfilment_mode !== 'farm_pickup' && <option value="delivery">{t('delivery')}</option>}
                {l.fulfilment_mode !== 'platform_delivery' && <option value="self_pickup">{t('selfPickup')}</option>}
              </Select>
            </Field>
            <div><div className="mb-1 text-sm font-medium">{t('address')}</div><AddressChooser value={addressId} onChange={(a) => setAddressId(a.id)} /></div>
            <div className="space-y-1 rounded-xl bg-gray-50 p-3 text-sm">
              <div className="flex justify-between"><span>Produce</span><span>{rupee(goods, 2)}</span></div>
              <div className="flex justify-between text-gray-600"><span>Delivery fee (estimate, shown separately)</span><span>{fulfil === 'delivery' ? `~${rupee(estDelivery)}` : rupee(0)}</span></div>
              <div className="flex justify-between text-gray-600"><span>Platform fee (3%)</span><span>{rupee(goods * 0.03, 2)}</span></div>
            </div>
            <Alert>Stock is held for you immediately; the farmer then confirms availability. Payment is simulated in this prototype — no real money moves.</Alert>
            {err && <Alert tone="error">{err}</Alert>}
            <Button size="lg" className="w-full" onClick={order} loading={busy} disabled={l.quantity_available <= 0}>Place order</Button>
          </div>
        </Card>
      </div>
    </div>
  )
}
