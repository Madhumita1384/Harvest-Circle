import { useParams } from 'react-router-dom'
import OfferForm from '../../components/OfferForm'
import { Alert, Card, ErrorState, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { cropName, dateOnly, dateTime, qty, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Group } from '../../lib/types'

export default function FarmerGroupDetail() {
  const { id } = useParams()
  const { data: g, loading, error, reload } = useApi<Group>(`/groups/${id}`)
  if (loading) return <Spinner />
  if (error || !g) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  const open = ['collecting', 'offers_open'].includes(g.status)
  return (
    <div className="space-y-5">
      <PageHeader back="/farmer/requests?tab=groups" title={g.title} subtitle={`${cropName(g.crop)} · ${g.neighbourhood} · ${g.distance_km} km · deliver ${dateOnly(g.fulfilment_date)} ${windowText(g.window_start, g.window_end)}`} action={<StatusBadge status={g.status} />} />
      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-2" title="Aggregated demand">
          <div className="text-3xl font-bold">{qty(g.total_quantity, g.unit)}</div>
          <p className="text-sm text-gray-600">from {g.participant_count} households (min {g.min_participants}, {g.min_total_quantity} {g.unit})</p>
          <p className="mt-2 text-sm">Joining closes {dateTime(g.join_deadline)} · offers close {dateTime(g.offer_deadline)}</p>
          {g.price_ceiling_median && <p className="mt-2 text-sm">Members’ median price limit: <b>{rupee(g.price_ceiling_median)}/{g.unit}</b> — households are allocated only offers within their own limit.</p>}
          <Alert className="mt-3">You can offer the full quantity or a part. The coordinator awards offers after joining closes; each household then becomes a separate order you confirm.</Alert>
        </Card>
        <Card className="lg:col-span-3" title={g.my_offer ? 'Your offer' : 'Offer to this group'}>
          {g.my_offer && <div className="mb-3 flex justify-between rounded-xl bg-gray-50 p-3 text-sm"><span>{qty(g.my_offer.quantity_offered, g.unit)} @ {rupee(g.my_offer.price_per_unit)}</span><StatusBadge status={g.my_offer.status} /></div>}
          {open && (!g.my_offer || g.my_offer.status === 'submitted')
            ? <OfferForm target={{ group_id: g.id }} cropId={g.crop.id} unit={g.unit} maxQty={g.total_quantity} deadlineDate={g.fulfilment_date} existing={g.my_offer} onDone={reload} />
            : !g.my_offer && <Alert>This group is not accepting offers.</Alert>}
        </Card>
      </div>
    </div>
  )
}
