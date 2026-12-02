import { useParams } from 'react-router-dom'
import { PointsMap } from '../../components/Maps'
import OfferForm from '../../components/OfferForm'
import { Alert, Button, Card, DemoBadge, ErrorState, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { post } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { cropName, dateOnly, dateTime, qty, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { DemandRequest } from '../../lib/types'

export default function FarmerRequestDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const { data: r, loading, error, reload } = useApi<DemandRequest>(`/requests/${id}`)
  if (loading) return <Spinner />
  if (error || !r) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  const remaining = r.quantity - r.quantity_confirmed
  const open = ['open', 'offers_received', 'offer_selected', 'partially_fulfilled'].includes(r.status) && remaining > 0
  const mine = r.my_offer
  return (
    <div className="space-y-5">
      <PageHeader back="/farmer/requests" title={<span className="flex items-center gap-2">{qty(r.quantity, r.unit)} {cropName(r.crop)}<DemoBadge show={r.is_demo} /></span>}
        subtitle={`${r.variety ?? 'Any variety'} · needed ${dateOnly(r.required_date)} ${windowText(r.window_start, r.window_end)}`} action={<StatusBadge status={r.status} />} />
      <div className="grid gap-5 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-2">
          <Card title="Request">
            <dl className="space-y-1 text-sm">
              <div className="flex justify-between"><dt>Still needed</dt><dd className="font-semibold">{qty(remaining, r.unit)}</dd></div>
              <div className="flex justify-between"><dt>Distance</dt><dd>{r.distance_km} km (approx. area)</dd></div>
              <div className="flex justify-between"><dt>Fulfilment</dt><dd>{r.fulfilment_preference === 'self_pickup' ? 'Buyer collects at farm' : 'Delivery by HarvestCircle agent'}</dd></div>
              <div className="flex justify-between"><dt>Split allowed</dt><dd>{r.allow_partial ? 'Yes — you can offer part' : 'No — full quantity only'}</dd></div>
              {r.budget_per_unit && <div className="flex justify-between"><dt>Buyer budget</dt><dd>{rupee(r.budget_per_unit)}/{r.unit}</dd></div>}
              <div className="flex justify-between"><dt>Offers so far</dt><dd>{r.offer_count}</dd></div>
              <div className="flex justify-between"><dt>Request closes</dt><dd>{dateTime(r.expires_at)}</dd></div>
            </dl>
            {r.notes && <p className="mt-2 rounded-lg bg-gray-50 p-2 text-sm">“{r.notes}”</p>}
            <p className="mt-2 text-xs text-gray-500">The buyer’s exact address is shared only with the delivery agent after you confirm.</p>
          </Card>
          {user?.farmer && r.approx_lat != null && (
            <PointsMap height={220} points={[
              { id: 'farm', lat: user.farmer.lat, lng: user.farmer.lng, icon: 'farm', label: 'Your farm' },
              { id: 'buyer', lat: r.approx_lat, lng: r.approx_lng!, icon: 'home', label: 'Buyer area (approx.)' },
            ]} />
          )}
        </div>
        <Card className="lg:col-span-3" title={mine ? 'Your offer' : 'Make an offer'}>
          {mine && <div className="mb-3 flex items-center justify-between rounded-xl bg-gray-50 p-3 text-sm"><span>{qty(mine.quantity_offered, mine.unit)} @ {rupee(mine.price_per_unit)} · expires {dateTime(mine.expires_at)}</span><StatusBadge status={mine.status} /></div>}
          {mine?.status === 'selected' && <Alert tone="success">The buyer selected your offer! Confirm it in <a className="underline" href="/farmer/orders">Orders</a> to reserve stock.</Alert>}
          {open && (!mine || mine.status === 'submitted') ? (
            <>
              <OfferForm target={{ request_id: r.id }} cropId={r.crop.id} unit={r.unit} maxQty={remaining} deadlineDate={r.required_date} existing={mine} onDone={reload} />
              {mine && <Button variant="ghost" className="mt-2" onClick={async () => { await post(`/offers/${mine.id}/withdraw`); reload() }}>Withdraw offer</Button>}
            </>
          ) : !mine && <Alert>This request is no longer accepting offers.</Alert>}
        </Card>
      </div>
    </div>
  )
}
