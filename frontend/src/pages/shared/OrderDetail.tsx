import { KeyRound, Phone, Star } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { PointsMap, useRoute, type MapPoint } from '../../components/Maps'
import { EventLog, ProgressSteps } from '../../components/OrderTimeline'
import { Alert, Button, Card, DemoBadge, ErrorState, FarmerChip, Field, Modal, PageHeader, Select, Spinner, StatusBadge, Textarea } from '../../components/ui'
import { api, post } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { dateOnly, dateTime, qty, rupee, windowText } from '../../lib/format'
import { useApi, useSocket } from '../../lib/hooks'
import type { Order, SubOrder } from '../../lib/types'

export default function OrderDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const { data: o, loading, error, reload } = useApi<Order>(`/orders/${id}`)
  const refresh = useCallback(() => reload(), [reload])
  useLiveRefresh(refresh)
  const reviewed = useApi<number[]>(user?.role === 'consumer' ? '/reviews/mine' : null)
  if (loading) return <Spinner />
  if (error || !o) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  return (
    <div className="space-y-5">
      <PageHeader back={isAdmin ? '/admin/orders' : '/consumer/orders'} title={<span className="flex items-center gap-2">Order {o.order_code}<DemoBadge show={o.is_demo} /></span>}
        subtitle={`Placed ${dateTime(o.created_at)} · via ${o.source}${o.delivery_date ? ` · for ${dateOnly(o.delivery_date)} ${windowText(o.window_start, o.window_end)}` : ''}`}
        action={<StatusBadge status={o.status} />} />
      {isAdmin && o.consumer && <Alert>Consumer: {o.consumer.name} ({o.consumer.phone}) · {o.delivery_address}</Alert>}
      {o.suborders.length > 1 && <Alert>This order is split between {o.suborders.length} farmers. Each part has its own confirmation, delivery and OTP.</Alert>}
      {o.suborders.map((s) => <SubOrderCard key={s.id} s={s} order={o} onChange={reload} reviewed={reviewed.data?.includes(s.id) ?? false} onReviewed={reviewed.reload} />)}
      <Card title="Payment (simulated)">
        <div className="space-y-1 text-sm">
          <div className="flex justify-between"><span>Produce</span><span>{rupee(o.goods_total, 2)}</span></div>
          <div className="flex justify-between"><span>Delivery fee</span><span>{rupee(o.delivery_fee, 2)}</span></div>
          <div className="flex justify-between"><span>Platform fee</span><span>{rupee(o.platform_fee, 2)}</span></div>
          <div className="flex justify-between border-t border-gray-100 pt-1 font-semibold"><span>Total</span><span>{rupee(o.total, 2)}</span></div>
          {o.refund_amount > 0 && <div className="flex justify-between text-sky-700"><span>Refunded</span><span>{rupee(o.refund_amount, 2)}</span></div>}
          <div className="flex items-center justify-between pt-1"><span>Status</span><StatusBadge status={o.payment_status} /></div>
          <p className="pt-1 text-xs text-gray-500">Prototype: no real payment is taken. “Payment held” means the amount would be authorised once the farmer confirms.</p>
        </div>
      </Card>
      {o.events && <Card title="Audit trail"><EventLog events={o.events} /></Card>}
    </div>
  )
}

function SubOrderCard({ s, order, onChange, reviewed, onReviewed }: { s: SubOrder; order: Order; onChange: () => void; reviewed: boolean; onReviewed: () => void }) {
  const { user } = useAuth()
  const isConsumer = user?.role === 'consumer'
  const [cancelOpen, setCancelOpen] = useState(false)
  const [reviewOpen, setReviewOpen] = useState(false)
  const [complainOpen, setComplainOpen] = useState(false)
  const tracking = s.assignment?.tracking_active
  const live = useLiveLocation(order.id, tracking ? s.id : null)
  const points: MapPoint[] = []
  if (s.pickup) points.push({ id: 'farm', lat: s.pickup.lat, lng: s.pickup.lng, icon: 'farm', label: `Farm · ${s.pickup.village}` })
  if (order.delivery_lat) points.push({ id: 'home', lat: order.delivery_lat, lng: order.delivery_lng!, icon: 'home', label: 'Delivery address' })
  if (live) points.push({ id: 'agent', lat: live.lat, lng: live.lng, icon: 'agent', label: `Agent · ${live.at ? dateTime(live.at) : ''}` })
  const routeTo = live?.phase === 'to_pickup' ? (s.pickup ? [s.pickup.lat, s.pickup.lng] : null) : (order.delivery_lat ? [order.delivery_lat, order.delivery_lng!] : null)
  const route = useRoute(live ? [live.lat, live.lng] : null, routeTo as [number, number] | null)

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <FarmerChip f={s.farmer} />
        <StatusBadge status={s.status} />
      </div>
      <ul className="mt-2 text-sm">
        {s.items.map((i) => <li key={i.id}>{qty(i.quantity, i.unit)} {i.crop}{i.variety ? ` (${i.variety})` : ''} × {rupee(i.price_per_unit)} = <b>{rupee(i.line_total, 2)}</b>{i.batch_code && <span className="text-xs text-gray-400"> · batch {i.batch_code}</span>}</li>)}
      </ul>
      <div className="mt-3"><ProgressSteps status={s.status} selfPickup={s.fulfilment_preference === 'self_pickup'} /></div>

      {s.status === 'farmer_confirmation_pending' && <Alert className="mt-3">Waiting for {s.farmer.name} to confirm availability (by {dateTime(s.confirm_deadline)}). If they don’t, it is cancelled automatically and nothing is charged.</Alert>}
      {s.status === 'farmer_declined' && <Alert tone="warn" className="mt-3">The farmer could not fulfil this: “{s.cancel_reason}”. Nothing was dispatched or substituted.
        {order.request_id && isConsumer && <> <a className="font-semibold underline" href={`/consumer/requests/${order.request_id}`}>Choose another offer</a></>}</Alert>}
      {s.status === 'cancelled' && s.cancel_reason && <Alert className="mt-3">{s.cancel_reason}</Alert>}

      {isConsumer && s.delivery_otp && (
        <div className="mt-3 flex items-center gap-3 rounded-xl bg-turmeric-50 p-3">
          <KeyRound className="h-6 w-6 text-turmeric-500" />
          <div>
            <div className="text-xs text-turmeric-700">{s.fulfilment_preference === 'self_pickup' ? 'Show this OTP to the farmer at pickup' : 'Share this OTP with the delivery agent only when you receive the produce'}</div>
            <div className="font-mono text-2xl font-bold tracking-[0.3em]">{s.delivery_otp}</div>
          </div>
        </div>
      )}

      {s.assignment && s.assignment.status !== 'open' && (
        <div className="mt-3 text-sm">
          Delivery agent: <b>{s.assignment.agent_name ?? '—'}</b>
          {s.assignment.agent_phone && <a className="ml-2 inline-flex items-center gap-1 text-leaf-700" href={`tel:${s.assignment.agent_phone}`}><Phone className="h-3.5 w-3.5" />Call</a>}
          {s.assignment.assigned_by_admin && <span className="text-xs text-gray-500"> (assigned by support)</span>}
        </div>
      )}
      {s.assignment?.status === 'open' && <p className="mt-3 text-sm text-gray-600">Looking for a delivery agent near the farm…</p>}

      {points.length > 0 && !['delivered', 'cancelled', 'farmer_declined'].includes(s.status) && (
        <div className="mt-3 space-y-1">
          <PointsMap points={points} height={260} route={route?.coords} />
          {live ? (
            <p className="text-xs text-gray-600">Live: agent {live.phase === 'to_pickup' ? 'heading to the farm' : 'on the way to you'} · ~{live.remaining_km} km, ETA ~{live.eta_min} min (estimate) · updated {dateTime(live.at)}</p>
          ) : <p className="text-xs text-gray-500">Live location appears once the agent starts the trip. Tracking stops automatically at delivery.</p>}
        </div>
      )}

      {isConsumer && (
        <div className="mt-3 flex flex-wrap gap-2 border-t border-gray-100 pt-3">
          {['farmer_confirmation_pending', 'confirmed', 'agent_assigned'].includes(s.status) && <Button size="sm" variant="ghost" onClick={() => setCancelOpen(true)}>Cancel this part</Button>}
          {s.status === 'delivered' && !reviewed && <Button size="sm" variant="secondary" onClick={() => setReviewOpen(true)}><Star className="h-4 w-4" />Rate farmer</Button>}
          {['delivered', 'out_for_delivery', 'collected', 'agent_assigned', 'confirmed'].includes(s.status) && <Button size="sm" variant="ghost" onClick={() => setComplainOpen(true)}>Report a problem</Button>}
        </div>
      )}
      <ReasonModal open={cancelOpen} onClose={() => setCancelOpen(false)} title="Cancel this part of the order"
        onSubmit={async (reason) => { await post(`/orders/${order.id}/suborders/${s.id}/cancel`, { reason }); setCancelOpen(false); onChange() }} />
      <ReviewModal open={reviewOpen} onClose={() => setReviewOpen(false)} subId={s.id} onDone={() => { setReviewOpen(false); onReviewed() }} />
      <ComplaintModal open={complainOpen} onClose={() => setComplainOpen(false)} orderId={order.id} subId={s.id} onDone={() => { setComplainOpen(false); onChange() }} />
    </Card>
  )
}

interface LivePoint { lat: number; lng: number; at?: string; phase?: string; remaining_km?: number; eta_min?: number }

function useLiveLocation(orderId: number, subId: number | null): LivePoint | null {
  const [p, setP] = useState<LivePoint | null>(null)
  // initial position + distance/ETA from the REST tracking endpoint, then live WebSocket updates
  useEffect(() => {
    if (!subId) return
    api<{ agent: LivePoint | null }>(`/orders/${orderId}/tracking/${subId}`).then((r) => r.agent && setP((cur) => cur ?? r.agent)).catch(() => {})
  }, [orderId, subId])
  useSocket(subId ? `/ws/track/${subId}` : null, (m) => {
    if (m.type === 'location') setP(m as unknown as LivePoint)
  })
  return subId ? p : null
}

export function ReasonModal({ open, onClose, title, onSubmit, placeholder }: { open: boolean; onClose: () => void; title: string; onSubmit: (r: string) => Promise<void>; placeholder?: string }) {
  const [reason, setReason] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  return (
    <Modal open={open} onClose={onClose} title={title}>
      <Field label="Reason"><Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder={placeholder} /></Field>
      {err && <Alert tone="error" className="mt-2">{err}</Alert>}
      <Button className="mt-3 w-full" variant="danger" loading={busy} onClick={async () => {
        setBusy(true); setErr(null)
        try { await onSubmit(reason) } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
      }}>Confirm</Button>
    </Modal>
  )
}

function ReviewModal({ open, onClose, subId, onDone }: { open: boolean; onClose: () => void; subId: number; onDone: () => void }) {
  const [rating, setRating] = useState(5)
  const [comment, setComment] = useState('')
  const [err, setErr] = useState<string | null>(null)
  return (
    <Modal open={open} onClose={onClose} title="Rate this farmer">
      <div className="mb-3 flex gap-1">{[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => setRating(n)} className={`text-3xl ${n <= rating ? 'text-turmeric-400' : 'text-gray-300'}`} aria-label={`${n} stars`}>★</button>)}</div>
      <Textarea value={comment} onChange={(e) => setComment(e.target.value)} placeholder="Freshness, quantity, packing…" />
      {err && <Alert tone="error" className="mt-2">{err}</Alert>}
      <Button className="mt-3 w-full" onClick={async () => { try { await post('/reviews', { suborder_id: subId, rating, comment: comment || null }); onDone() } catch (e) { setErr((e as Error).message) } }}>Submit review</Button>
    </Modal>
  )
}

export function ComplaintModal({ open, onClose, orderId, subId, onDone }: { open: boolean; onClose: () => void; orderId: number; subId?: number; onDone: () => void }) {
  const [category, setCategory] = useState('quality')
  const [desc, setDesc] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  return (
    <Modal open={open} onClose={onClose} title="Report a problem">
      <div className="space-y-3">
        <Field label="What went wrong?">
          <Select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="quality">Produce quality (seller’s responsibility)</option><option value="quantity">Wrong quantity</option>
            <option value="late">Late delivery</option><option value="not_delivered">Not delivered</option>
            <option value="behaviour">Behaviour</option><option value="payment">Payment</option><option value="other">Other</option>
          </Select>
        </Field>
        <Field label="Details" hint="At least 10 characters"><Textarea value={desc} onChange={(e) => setDesc(e.target.value)} /></Field>
        <p className="text-xs text-gray-500">Quality or quantity complaints after delivery mark the order as disputed until support resolves it.</p>
        {err && <Alert tone="error">{err}</Alert>}
        <Button className="w-full" loading={busy} onClick={async () => {
          setBusy(true); setErr(null)
          try { await post('/complaints', { order_id: orderId, suborder_id: subId ?? null, category, description: desc }); onDone() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
        }}>Submit complaint</Button>
      </div>
    </Modal>
  )
}
