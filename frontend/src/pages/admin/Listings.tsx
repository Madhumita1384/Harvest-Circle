import { useState } from 'react'
import { Badge, Button, Card, ErrorState, PageHeader, Select, Spinner, StatusBadge } from '../../components/ui'
import { post } from '../../lib/api'
import { dateTime, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Listing, Page } from '../../lib/types'

export default function AdminListings() {
  const [status, setStatus] = useState('active')
  const { data, loading, error, reload } = useApi<Page<Listing>>(`/admin/listings?size=100${status ? `&status=${status}` : ''}`)
  return (
    <div>
      <PageHeader title="Listings & inventory" subtitle="Monitor produce batches. Suspend listings that are misleading." />
      <Select className="mb-4 max-w-xs" value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option><option value="active">Active</option><option value="paused">Paused</option><option value="sold_out">Sold out</option><option value="expired">Expired</option>
      </Select>
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-gray-500"><tr><th>Batch</th><th>Farmer</th><th>Stock (avail / reserved / sold)</th><th>Price</th><th>Valid until</th><th>Status</th><th /></tr></thead>
              <tbody>{data?.items.map((b) => (
                <tr key={b.id} className="border-t border-gray-100">
                  <td className="py-2">{b.crop.name}{b.variety && ` · ${b.variety}`}<div className="text-xs text-gray-400">{b.batch_code}{b.is_demo && ' · demo'}</div></td>
                  <td>{b.farmer.name}</td>
                  <td>{qty(b.quantity_available, b.unit)} / {b.quantity_reserved} / {b.quantity_sold}</td>
                  <td>{rupee(b.price_per_unit)}/{b.unit}</td>
                  <td className="text-xs">{dateTime(b.valid_until)}</td>
                  <td><StatusBadge status={b.status} />{!b.is_listed && <Badge className="ml-1">unlisted</Badge>}</td>
                  <td>{b.status === 'active' && b.is_listed && <Button size="sm" variant="ghost" onClick={async () => { const r = prompt('Reason for suspending'); if (r) { await post(`/admin/listings/${b.id}/suspend`, { reason: r }); reload() } }}>Suspend</Button>}</td>
                </tr>))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}
