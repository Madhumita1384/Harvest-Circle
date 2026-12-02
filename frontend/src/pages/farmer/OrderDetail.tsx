import { QrCode } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { EventLog, ProgressSteps } from '../../components/OrderTimeline'
import { Alert, Button, Card, ErrorState, Field, Input, PageHeader, Select, Spinner, StatusBadge } from '../../components/ui'
import { API_BASE, post, tokenStore } from '../../lib/api'
import { dateOnly, dateTime, qty, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Listing, SubOrder } from '../../lib/types'
import { ReasonModal } from '../shared/OrderDetail'

export default function FarmerOrderDetail() {
  const { id } = useParams()
  const { data: s, loading, error, reload } = useApi<SubOrder>(`/farmer/orders/${id}`)
  useLiveRefresh(reload)
  const inv = useApi<Listing[]>('/farmer/inventory')
  const [batch, setBatch] = useState('')
  const [otp, setOtp] = useState('')
  const [declineOpen, setDeclineOpen] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  if (loading) return <Spinner />
  if (error || !s) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  const item = s.items[0]
  const needsBatch = !item.batch_code
  const candidates = (inv.data ?? []).filter((b) => b.crop.name === item.crop && b.unit === item.unit && b.status === 'active' && b.quantity_available >= item.quantity)
  const act = async (fn: () => Promise<unknown>) => {
    setErr(null); setBusy(true)
    try { await fn(); reload(); inv.reload() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  return (
    <div className="space-y-5">
      <PageHeader back="/farmer/orders" title={`Order ${s.order_code}`} subtitle={`${s.consumer?.name} · ${s.consumer?.area ?? ''} · for ${dateOnly(s.delivery_date)} ${windowText(s.window_start, s.window_end)}`} action={<StatusBadge status={s.status} />} />
      <Card>
        <ul className="text-sm">{s.items.map((i) => <li key={i.id}>{qty(i.quantity, i.unit)} {i.crop}{i.variety ? ` (${i.variety})` : ''} × {rupee(i.price_per_unit)} = <b>{rupee(i.line_total, 2)}</b>{i.batch_code && <span className="text-gray-500"> · batch {i.batch_code}</span>}</li>)}</ul>
        <div className="mt-3"><ProgressSteps status={s.status} selfPickup={s.fulfilment_preference === 'self_pickup'} /></div>
        <p className="mt-2 text-xs text-gray-500">Your earnings for this order: {rupee(s.goods_total, 2)} (delivery fee goes to the agent; platform fee is paid by the buyer).</p>
      </Card>

      {s.status === 'farmer_confirmation_pending' && (
        <Card title="Confirm availability">
          <p className="mb-3 text-sm text-gray-700">Confirm only if you can supply exactly this quantity by the delivery time. Confirming reserves the stock so it cannot be sold to anyone else. Please confirm before {dateTime(s.confirm_deadline)}.</p>
          {needsBatch && (
            <Field label="Reserve from batch" hint={candidates.length ? undefined : 'No batch has enough stock — add your harvest first in My produce.'}>
              <Select value={batch} onChange={(e) => setBatch(e.target.value)}>
                <option value="">Select…</option>
                {candidates.map((b) => <option key={b.id} value={b.id}>{b.batch_code} · {qty(b.quantity_available, b.unit)} available · harvested {dateOnly(b.harvest_date)}</option>)}
              </Select>
            </Field>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button loading={busy} disabled={needsBatch && !batch} onClick={() => act(() => post(`/farmer/orders/${s.id}/confirm`, { batch_id: batch ? Number(batch) : null }))}>Confirm & reserve stock</Button>
            <Button variant="ghost" onClick={() => setDeclineOpen(true)}>I can’t supply this</Button>
          </div>
        </Card>
      )}

      {['confirmed', 'agent_assigned'].includes(s.status) && s.fulfilment_preference !== 'self_pickup' && (
        <Card title={<span className="flex items-center gap-2"><QrCode className="h-5 w-5" />Pickup QR code</span>}>
          <p className="mb-3 text-sm text-gray-600">{s.assignment?.agent_name ? `${s.assignment.agent_name} is coming to collect.` : 'Waiting for a delivery agent to accept.'} Show this QR to the agent at handover — scanning it confirms collection.</p>
          <PickupQR subId={s.id} />
          {s.pickup_qr_token && <p className="mt-2 break-all text-center font-mono text-xs text-gray-400">Code: {s.pickup_qr_token}</p>}
          <Button variant="ghost" size="sm" className="mt-2" onClick={() => setDeclineOpen(true)}>Can no longer supply</Button>
        </Card>
      )}

      {s.status === 'confirmed' && s.fulfilment_preference === 'self_pickup' && (
        <Card title="Buyer pickup at your farm">
          <p className="mb-2 text-sm">Ask the buyer for their 6-digit OTP when they collect.</p>
          <div className="flex gap-2"><Input inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value)} placeholder="OTP" className="max-w-40" />
            <Button loading={busy} onClick={() => act(() => post(`/farmer/orders/${s.id}/handover`, { otp }))}>Verify & hand over</Button></div>
        </Card>
      )}
      {err && <Alert tone="error">{err}</Alert>}
      {s.events && <Card title="History"><EventLog events={s.events} /></Card>}
      <ReasonModal open={declineOpen} onClose={() => setDeclineOpen(false)} title="Decline this order" placeholder="e.g. crop damaged by rain"
        onSubmit={async (reason) => { await post(`/farmer/orders/${s.id}/decline`, { reason }); setDeclineOpen(false); reload() }} />
    </div>
  )
}

function PickupQR({ subId }: { subId: number }) {
  const [src, setSrc] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let url: string | null = null
    fetch(`${API_BASE}/api/farmer/orders/${subId}/qr.png`, { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error('QR unavailable'))))
      .then((b) => { url = URL.createObjectURL(b); setSrc(url) })
      .catch((e) => setErr(e.message))
    return () => { if (url) URL.revokeObjectURL(url) }
  }, [subId])
  if (err) return <Alert tone="warn">{err}</Alert>
  return src ? <img src={src} alt="Pickup QR code" className="mx-auto h-56 w-56 rounded-xl ring-1 ring-gray-200" /> : <Spinner />
}
