import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Card, ErrorState, Input, PageHeader, Select, Spinner, StatusBadge } from '../../components/ui'
import { dateTime, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Order, Page } from '../../lib/types'

const STATUSES = ['farmer_confirmation_pending', 'confirmed', 'agent_assigned', 'collected', 'out_for_delivery', 'delivered', 'cancelled', 'disputed']

export default function AdminOrders() {
  const [status, setStatus] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const { data, loading, error, reload } = useApi<Page<Order>>(`/admin/orders?page=${page}&size=25${status ? `&status=${status}` : ''}${q ? `&q=${q}` : ''}`)
  return (
    <div>
      <PageHeader title="Orders & transactions" subtitle="Open an order to see every party, payment state and the full audit trail." />
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input placeholder="Order code" onKeyDown={(e) => e.key === 'Enter' && setQ((e.target as HTMLInputElement).value)} />
        <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}><option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{s.replaceAll('_', ' ')}</option>)}</Select>
      </div>
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-gray-500"><tr><th>Order</th><th>Consumer</th><th>Farmers</th><th>Total</th><th>Payment</th><th>Status</th></tr></thead>
              <tbody>{data?.items.map((o) => (
                <tr key={o.id} className="border-t border-gray-100">
                  <td className="py-2"><Link className="font-medium text-leaf-700" to={`/admin/orders/${o.id}`}>{o.order_code}</Link><div className="text-xs text-gray-400">{dateTime(o.created_at)} · {o.source}{o.is_demo && ' · demo'}</div></td>
                  <td>{o.consumer?.name}</td>
                  <td className="text-xs">{o.suborders.map((s) => s.farmer.name).join(', ')}</td>
                  <td>{rupee(o.total, 2)}</td>
                  <td><StatusBadge status={o.payment_status} /></td>
                  <td><StatusBadge status={o.status} /></td>
                </tr>))}
              </tbody>
            </table>
          </div>
          <div className="mt-3 flex items-center gap-2 text-sm">
            <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</Button>
            <span>{data?.total} orders · page {page}</span>
            <Button size="sm" variant="secondary" disabled={!data || page * data.size >= data.total} onClick={() => setPage(page + 1)}>Next</Button>
          </div>
        </Card>
      )}
    </div>
  )
}
