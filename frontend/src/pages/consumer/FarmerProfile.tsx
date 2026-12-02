import { Star } from 'lucide-react'
import { useParams } from 'react-router-dom'
import ListingCard from '../../components/ListingCard'
import { Badge, Card, DemoBadge, ErrorState, PageHeader, Spinner } from '../../components/ui'
import { dateOnly } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { FarmerPublic, Listing } from '../../lib/types'

export default function FarmerProfile() {
  const { id } = useParams()
  const f = useApi<FarmerPublic & { bio?: string; crops_grown: string[]; listings: Listing[] }>(`/farmers/${id}`)
  const reviews = useApi<{ rating: number; comment?: string; at: string; reviewer: string }[]>(`/farmers/${id}/reviews`)
  if (f.loading) return <Spinner />
  if (f.error || !f.data) return <ErrorState message={f.error ?? 'Not found'} />
  const d = f.data
  const r = d.reliability
  return (
    <div className="space-y-5">
      <PageHeader title={<span className="flex items-center gap-2">{d.name}<DemoBadge show={d.is_demo} /></span>} subtitle={`${d.farm_name ?? ''} · ${d.village}, ${d.district}, ${d.state}`} />
      <Card>
        <div className="flex flex-wrap gap-2">
          {d.is_small_marginal && <Badge tone="green">🌱 Small/marginal farmer</Badge>}
          {r && (r.is_new ? <Badge>New on HarvestCircle</Badge> : <Badge tone="blue">{r.completed_orders} completed orders</Badge>)}
          {r?.rating_avg && <Badge tone="amber"><Star className="h-3 w-3" />{r.rating_avg} ({r.rating_count})</Badge>}
        </div>
        {d.bio && <p className="mt-3 text-sm text-gray-700">{d.bio}</p>}
        <p className="mt-2 text-sm text-gray-600">Grows: {d.crops_grown.join(', ') || '—'}</p>
        <p className="mt-1 text-xs text-gray-400">Exact farm location and phone are shared only with the delivery agent of an active order.</p>
      </Card>
      <section>
        <h2 className="mb-2 font-semibold">Available now</h2>
        {d.listings.length ? <div className="grid grid-cols-2 gap-3 md:grid-cols-3">{d.listings.map((l) => <ListingCard key={l.id} l={l} />)}</div> : <p className="text-sm text-gray-500">No live listings.</p>}
      </section>
      <Card title="Reviews">
        {!reviews.data?.length ? <p className="text-sm text-gray-500">No reviews yet.</p> : (
          <ul className="divide-y divide-gray-100">
            {reviews.data.map((x, i) => (
              <li key={i} className="py-2 text-sm"><span className="text-turmeric-500">{'★'.repeat(x.rating)}{'☆'.repeat(5 - x.rating)}</span> <span className="font-medium">{x.reviewer}</span> <span className="text-xs text-gray-400">{dateOnly(x.at.slice(0, 10))}</span>{x.comment && <p className="text-gray-700">{x.comment}</p>}</li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
