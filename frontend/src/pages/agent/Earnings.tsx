import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, Empty, ErrorState, PageHeader, Spinner, Stat, StatusBadge } from '../../components/ui'
import { dateTime, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { AssignmentRow } from './Dashboard'

export default function AgentEarnings() {
  const e = useApi<{ completed_deliveries: number; total_earnings: number; total_distance_km: number; by_day: { date: string; amount: number }[] }>('/agent/earnings')
  const h = useApi<{ history: AssignmentRow[] }>('/agent/assignments')
  if (e.loading) return <Spinner />
  if (e.error || !e.data) return <ErrorState message={e.error ?? 'Unavailable'} onRetry={e.reload} />
  return (
    <div className="space-y-5">
      <PageHeader title="Earnings" />
      <div className="grid grid-cols-3 gap-3">
        <Stat label="Deliveries" value={e.data.completed_deliveries} />
        <Stat label="Earned" value={rupee(e.data.total_earnings)} />
        <Stat label="Distance" value={`${e.data.total_distance_km} km`} />
      </div>
      {e.data.by_day.length > 0 && (
        <Card title="By day"><div className="h-52"><ResponsiveContainer><BarChart data={e.data.by_day}><CartesianGrid strokeDasharray="3 3" stroke="#eee" /><XAxis dataKey="date" fontSize={11} /><YAxis fontSize={11} /><Tooltip formatter={(v) => rupee(Number(v))} /><Bar dataKey="amount" fill="#0369a1" radius={[6, 6, 0, 0]} maxBarSize={48} isAnimationActive={false} /></BarChart></ResponsiveContainer></div></Card>
      )}
      <Card title="Delivery history">
        {!h.data?.history.length ? <Empty title="No completed deliveries yet" /> : (
          <ul className="divide-y divide-gray-100 text-sm">
            {h.data.history.map((a) => <li key={a.id} className="flex items-center justify-between py-2"><span>{a.order_code} · {a.items.join(', ')} · {dateTime(a.delivered_at ?? a.created_at)}</span><span className="flex items-center gap-2">{rupee(a.agent_fee)}<StatusBadge status={a.status} /></span></li>)}
          </ul>
        )}
      </Card>
    </div>
  )
}
