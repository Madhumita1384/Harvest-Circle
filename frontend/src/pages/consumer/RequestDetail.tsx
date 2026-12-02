import { Award, Clock, MapPin, Scale } from 'lucide-react'
import { useCallback, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import PriceInsight from '../../components/PriceInsight'
import { Alert, Badge, Button, Card, Checkbox, Empty, ErrorState, FarmerChip, Input, Modal, PageHeader, Select, Spinner, StatusBadge } from '../../components/ui'
import { newIdempotencyKey, post } from '../../lib/api'
import { cropName, dateOnly, dateTime, istDate, qty, relative, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { DemandRequest, Offer, Order } from '../../lib/types'
import { NearestText, type NearestFarmer } from './NewRequest'

interface Comparison {
  request: DemandRequest
  ranking_explanation: string
  offers: Offer[]
  inactive_offers: Offer[]
  nearest?: NearestFarmer[]
}

const FACTOR_LABEL: Record<string, string> = {
  price: 'Price', distance: 'Distance', quantity: 'Covers quantity', time: 'Meets your time', reliability: 'Reliability', smallholder: 'Small farmer',
}

export default function RequestDetail() {
  const { id } = useParams()
  const { t } = useTranslation()
  const nav = useNavigate()
  const { data, loading, error, reload } = useApi<Comparison>(`/requests/${id}/offers`)
  const live = useCallback(() => reload(), [reload])
  useLiveRefresh(live)
  const [chosen, setChosen] = useState<Record<number, number>>({})
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [expandOpen, setExpandOpen] = useState(false)
  const idem = useMemo(() => newIdempotencyKey(), [])

  if (loading) return <Spinner />
  if (error || !data) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  const r = data.request
  const needed = r.quantity - r.quantity_confirmed
  const totalChosen = Object.values(chosen).reduce((a, b) => a + b, 0)
  const canSelect = ['open', 'offers_received', 'offer_selected', 'partially_fulfilled'].includes(r.status)

  const toggle = (o: Offer) => setChosen((c) => {
    const n = { ...c }
    if (n[o.id]) delete n[o.id]
    else {
      if (!r.allow_partial) return { [o.id]: Math.min(o.quantity_offered, needed) }
      n[o.id] = Math.min(o.quantity_offered, Math.max(needed - totalChosen, 0) || o.quantity_offered)
    }
    return n
  })

  const select = async () => {
    setErr(null)
    setBusy(true)
    try {
      const o = await post<Order>(`/requests/${r.id}/select`, { selections: Object.entries(chosen).map(([offer_id, quantity]) => ({ offer_id: Number(offer_id), quantity })), idempotency_key: idem })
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
      <PageHeader back="/consumer/requests" title={`${qty(r.quantity, r.unit)} ${cropName(r.crop)}`}
        subtitle={<>{r.variety ?? t('anyVariety')} · {dateOnly(r.required_date)} · {windowText(r.window_start, r.window_end)} · within {r.search_radius_km} km</>}
        action={<StatusBadge status={r.status} />} />

      {r.quantity_confirmed > 0 && <Alert tone="success">{qty(r.quantity_confirmed, r.unit)} confirmed by farmer(s) and reserved for you.{needed > 0 && ` Still needed: ${qty(needed, r.unit)}.`}</Alert>}
      {['offer_selected', 'partially_fulfilled'].includes(r.status) && r.quantity_confirmed < r.quantity && (
        <Alert>Your selection is waiting for the farmer to confirm and reserve stock. Track it in <Link className="underline" to="/consumer/orders">Orders</Link>.</Alert>)}

      {data.offers.length === 0 && ['open', 'offers_received', 'expired'].includes(r.status) && (
        <Card>
          <Empty icon={<Clock className="h-10 w-10" />} title={r.eligible_farmer_count ? `Waiting for offers from ${r.eligible_farmer_count} nearby farmer(s)` : 'No suitable farmer nearby yet'}
            text={r.eligible_farmer_count ? 'Farmers have been notified. Offers appear here in real time.' : (
              <>Delivering to <b>{r.address_line}</b>. No farmer within {r.search_radius_km} km has this crop, so nobody was notified.
                <NearestText nearest={data.nearest} radius={r.search_radius_km} /> We never invent availability.</>)}
            action={<Button variant="secondary" onClick={() => setExpandOpen(true)}>Widen search / change time</Button>} />
        </Card>
      )}

      {data.offers.length > 0 && (
        <>
          <Alert><b>How offers are ranked:</b> {data.ranking_explanation}</Alert>
          <div className="space-y-3">
            {data.offers.map((o) => {
              const rk = o.ranking!
              const sel = chosen[o.id] != null
              return (
                <div key={o.id} className={`rounded-2xl bg-white p-4 shadow-sm ring-1 ${sel ? 'ring-2 ring-leaf-500' : 'ring-black/5'}`}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        {rk.rank === 1 && <Badge tone="green"><Award className="h-3 w-3" />Best match</Badge>}
                        <span className="text-sm text-gray-500">#{rk.rank} · score {rk.score}</span>
                      </div>
                      <FarmerChip f={{ ...o.farmer, distance_km: rk.distance_km }} />
                      <div className="text-xs text-gray-500">
                        {rk.reliability.is_new ? 'New farmer (few past orders)' : `${rk.reliability.completed_orders} completed, ${rk.reliability.failed_orders} failed`}
                        {rk.reliability.rating_avg && ` · ★ ${rk.reliability.rating_avg}`} · <Link to={`/farmers/${o.farmer.id}`} className="underline">profile</Link>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-2xl font-bold text-leaf-700">{rupee(o.price_per_unit)}<span className="text-sm text-gray-500">/{o.unit}</span></div>
                      <div className="text-sm">{qty(o.quantity_offered, o.unit)} available</div>
                    </div>
                  </div>
                  <div className="mt-3 grid gap-2 text-sm sm:grid-cols-3">
                    <div className="flex items-center gap-1.5"><Clock className="h-4 w-4 text-gray-400" />Ready {dateTime(o.estimated_fulfilment_at)} {!rk.meets_deadline && <Badge tone="red">after your deadline</Badge>}</div>
                    <div className="flex items-center gap-1.5"><Scale className="h-4 w-4 text-gray-400" />Harvest {dateOnly(o.harvest_date)}</div>
                    <div className="flex items-center gap-1.5"><MapPin className="h-4 w-4 text-gray-400" />Offer expires {relative(o.expires_at)}</div>
                  </div>
                  {o.note && <p className="mt-2 rounded-lg bg-gray-50 p-2 text-sm text-gray-700">“{o.note}”</p>}
                  <details className="mt-2 text-xs text-gray-600">
                    <summary className="cursor-pointer text-leaf-700">Why this rank?</summary>
                    <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
                      {Object.entries(rk.factors).map(([k, v]) => (
                        <div key={k}>
                          <div className="flex justify-between"><span>{FACTOR_LABEL[k] ?? k}</span><span>{Math.round(v * 100)}% · w {rk.weights[k]}</span></div>
                          <div className="mt-0.5 h-1.5 rounded bg-gray-100"><div className="h-1.5 rounded bg-leaf-500" style={{ width: `${v * 100}%` }} /></div>
                        </div>
                      ))}
                    </div>
                  </details>
                  {canSelect && (
                    <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-gray-100 pt-3">
                      <Checkbox label={sel ? 'Selected' : 'Select this offer'} checked={sel} onChange={() => toggle(o)} />
                      {sel && (
                        <div className="flex items-center gap-2 text-sm">
                          <Input type="number" aria-label={`Quantity from ${o.farmer.name}`} className="w-24" min={0.5} max={o.quantity_offered} step={0.5} value={chosen[o.id]}
                            onChange={(e) => setChosen((c) => ({ ...c, [o.id]: Number(e.target.value) }))} /> {o.unit}
                          <span className="text-gray-500">= {rupee(chosen[o.id] * o.price_per_unit, 2)}</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          {canSelect && totalChosen > 0 && (
            <div className="sticky bottom-20 z-10 rounded-2xl bg-leaf-800 p-4 text-white shadow-xl lg:bottom-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="font-semibold">{qty(totalChosen, r.unit)} selected of {qty(needed, r.unit)} needed</div>
                  <div className="text-xs text-leaf-100">The farmer(s) must confirm and reserve stock before your order is confirmed. Delivery fee shown on the next screen.</div>
                </div>
                <Button variant="accent" onClick={select} loading={busy} disabled={totalChosen > needed + 1e-6}>Choose {Object.keys(chosen).length > 1 ? 'these offers' : 'this offer'}</Button>
              </div>
              {totalChosen > needed + 1e-6 && <div className="mt-2 text-xs text-turmeric-100">You selected more than you need — reduce a quantity.</div>}
              {err && <div className="mt-2 rounded-lg bg-red-600/80 p-2 text-sm">{err}</div>}
            </div>
          )}
        </>
      )}

      {data.inactive_offers.length > 0 && (
        <Card title="Other offers">
          <ul className="divide-y divide-gray-100 text-sm">
            {data.inactive_offers.map((o) => (
              <li key={o.id} className="flex items-center justify-between py-2">
                <span>{o.farmer.name} · {qty(o.quantity_offered, o.unit)} @ {rupee(o.price_per_unit)}</span><StatusBadge status={o.status} />
              </li>
            ))}
          </ul>
        </Card>
      )}

      <PriceInsight cropId={r.crop.id} lat={r.lat} lng={r.lng} compact />

      <div className="flex flex-wrap gap-2">
        {['open', 'offers_received', 'expired'].includes(r.status) && <Button variant="secondary" onClick={() => setExpandOpen(true)}>Widen search / change time</Button>}
        {['open', 'offers_received'].includes(r.status) && <Button variant="ghost" onClick={async () => { if (confirm('Cancel this request?')) { await post(`/requests/${r.id}/cancel`); reload() } }}>Cancel request</Button>}
      </div>
      <ExpandModal open={expandOpen} onClose={() => setExpandOpen(false)} r={r} onDone={() => { setExpandOpen(false); reload() }} />
    </div>
  )
}

function ExpandModal({ open, onClose, r, onDone }: { open: boolean; onClose: () => void; r: DemandRequest; onDone: () => void }) {
  const [radius, setRadius] = useState(String(Math.min(r.search_radius_km * 2, 100)))
  const [date, setDate] = useState(r.required_date)
  const [end, setEnd] = useState(r.window_end?.slice(0, 5) ?? '')
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try {
      const res = await post<{ eligible_farmers: number }>(`/requests/${r.id}/expand`, { search_radius_km: Number(radius), required_date: date, window_end: end || null, notify_when_available: true })
      setMsg(res.eligible_farmers ? `${res.eligible_farmers} eligible farmer(s) notified.` : 'Still no eligible farmers. We will notify you when matching produce is listed.')
      window.setTimeout(onDone, 1500)
    } catch (e) {
      setMsg((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Modal open={open} onClose={onClose} title="Find more farmers">
      <div className="space-y-3">
        <label className="block text-sm">Search radius<Select value={radius} onChange={(e) => setRadius(e.target.value)}>{[10, 25, 50, 75, 100].map((x) => <option key={x} value={x}>{x} km</option>)}</Select></label>
        <label className="block text-sm">Delivery date<Input type="date" min={istDate(0)} value={date} onChange={(e) => setDate(e.target.value)} /></label>
        <label className="block text-sm">Before (time)<Input type="time" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
        {msg && <Alert>{msg}</Alert>}
        <Button className="w-full" onClick={go} loading={busy}>Update & notify farmers</Button>
      </div>
    </Modal>
  )
}
