import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { Alert, Card, Checkbox, ErrorState, PageHeader, Spinner, Stat, StatusBadge } from '../../components/ui'
import { dateTime, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Page } from '../../lib/types'

export interface Metrics {
  requests_total: number; requests_with_offers: number; requests_matched_pct: number | null; median_first_offer_minutes: number | null
  median_offer_response_minutes: number | null; suborders_total: number; successful_orders: number; cancelled_or_declined: number; disputed: number
  quantity_sold: Record<string, number>; gmv_delivered: number; on_time_pct: number | null; delivery_completion_pct: number | null
  farmer_decline_pct: number | null; note: string
}
interface Overview {
  users: Record<string, number>; agents_pending: number; active_listings: number; orders_by_status: Record<string, number>
  open_assignments: number; complaints_open: number; flagged_users: number; metrics: Metrics
}
interface Txn { suborder_id: number; order_id: number; order_code: string; status: string; consumer: string; farmer: string; goods_total: number; delivery_fee: number; payment_status: string; agent?: string | null; created_at: string; is_demo: boolean }

const pct = (v: number | null) => (v == null ? '—' : `${v}%`)

export default function AdminDashboard() {
  const [demo, setDemo] = useState(true)
  const o = useApi<Overview>('/admin/overview')
  const m = useApi<Metrics>(`/admin/metrics?include_demo=${demo}`)
  const tx = useApi<Page<Txn>>('/admin/transactions?size=10')
  useLiveRefresh(() => { o.reload(); tx.reload() })
  if (o.loading) return <Spinner />
  if (o.error || !o.data) return <ErrorState message={o.error ?? 'Unavailable'} onRetry={o.reload} />
  const d = o.data
  const mm = m.data ?? d.metrics
  return (
    <div className="space-y-6">
      <PageHeader title="Operations overview" />
      {(d.agents_pending > 0 || d.complaints_open > 0 || d.open_assignments > 0) && (
        <Alert tone="warn">
          {d.agents_pending > 0 && <><Link className="font-semibold underline" to="/admin/agents">{d.agents_pending} agent(s) awaiting approval</Link>. </>}
          {d.complaints_open > 0 && <><Link className="font-semibold underline" to="/admin/complaints">{d.complaints_open} open complaint(s)</Link>. </>}
          {d.open_assignments > 0 && <><Link className="font-semibold underline" to="/admin/deliveries">{d.open_assignments} delivery job(s) without an agent</Link>.</>}
        </Alert>
      )}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Farmers" value={d.users.farmer ?? 0} />
        <Stat label="Consumers" value={d.users.consumer ?? 0} />
        <Stat label="Agents" value={d.users.agent ?? 0} hint={`${d.agents_pending} pending`} />
        <Stat label="Live listings" value={d.active_listings} />
      </div>
      <Card title="Measured outcomes" action={<Checkbox label="Include demo data" checked={demo} onChange={setDemo} />}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Successful orders" value={mm.successful_orders} hint={`of ${mm.suborders_total} seller orders`} />
          <Stat label="Requests matched" value={pct(mm.requests_matched_pct)} hint={`${mm.requests_total} requests`} />
          <Stat label="Median first offer" value={mm.median_first_offer_minutes != null ? `${mm.median_first_offer_minutes} min` : '—'} hint="farmer response time" />
          <Stat label="Delivered value" value={rupee(mm.gmv_delivered)} />
          <Stat label="On-time delivery" value={pct(mm.on_time_pct)} />
          <Stat label="Delivery completion" value={pct(mm.delivery_completion_pct)} hint="of accepted jobs" />
          <Stat label="Farmer declines" value={pct(mm.farmer_decline_pct)} />
          <Stat label="Disputed" value={mm.disputed} />
        </div>
        <p className="mt-3 text-sm">Produce sold: {Object.entries(mm.quantity_sold).map(([k, v]) => `${v} ${k}`).join(', ') || '—'}</p>
        <p className="mt-1 text-xs text-gray-500">{mm.note}</p>
      </Card>
      <div className="grid gap-5 lg:grid-cols-3">
        <Card title="Orders by status">
          <ul className="space-y-1 text-sm">{Object.entries(d.orders_by_status).map(([k, v]) => <li key={k} className="flex justify-between"><StatusBadge status={k} /><b>{v}</b></li>)}</ul>
        </Card>
        <Card title="Recent transactions" className="lg:col-span-2" action={<Link to="/admin/orders" className="text-sm text-leaf-700">All orders</Link>}>
          {tx.data && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs text-gray-500"><tr><th>Order</th><th>Consumer → Farmer</th><th>Value</th><th>Agent</th><th>Status</th></tr></thead>
                <tbody>{tx.data.items.map((t) => (
                  <tr key={t.suborder_id} className="border-t border-gray-100">
                    <td className="py-1.5"><Link className="text-leaf-700" to={`/admin/orders/${t.order_id}`}>{t.order_code}</Link><div className="text-xs text-gray-400">{dateTime(t.created_at)}{t.is_demo && ' · demo'}</div></td>
                    <td>{t.consumer} → {t.farmer}</td><td>{rupee(t.goods_total)} <span className="text-xs text-gray-400">+{rupee(t.delivery_fee)}</span></td>
                    <td>{t.agent ?? '—'}</td><td><StatusBadge status={t.status} /></td>
                  </tr>))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
