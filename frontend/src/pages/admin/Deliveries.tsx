import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button, Card, Empty, ErrorState, PageHeader, Select, Spinner, StatusBadge, Tabs } from '../../components/ui'
import { post } from '../../lib/api'
import { dateTime } from '../../lib/format'
import { useApi } from '../../lib/hooks'

interface Row { id: number; status: string; order_code: string; order_id: number; farmer: string; distance_km: number; created_at: string; agent?: string | null; candidates: { id: number; name: string; is_available: boolean; distance_km: number | null }[] }

export default function AdminDeliveries() {
  const [tab, setTab] = useState<'open' | 'accepted' | 'in_transit' | ''>('open')
  const { data, loading, error, reload } = useApi<Row[]>(`/admin/deliveries${tab ? `?status=${tab}` : '?status='}`)
  const [pick, setPick] = useState<Record<number, string>>({})
  const assign = async (id: number) => {
    try { await post(`/admin/assignments/${id}/assign`, { agent_id: Number(pick[id]) }); reload() } catch (e) { alert((e as Error).message) }
  }
  return (
    <div>
      <PageHeader title="Deliveries" subtitle="Assign an approved agent manually when nobody nearby accepts." />
      <Tabs tabs={[{ id: 'open', label: 'Unassigned' }, { id: 'accepted', label: 'Heading to farm' }, { id: 'in_transit', label: 'On the way' }, { id: '', label: 'All' }]} value={tab} onChange={setTab} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.length ? <Empty title="Nothing here" /> : (
        <div className="space-y-3">
          {data.map((a) => (
            <Card key={a.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div><Link className="font-semibold text-leaf-700" to={`/admin/orders/${a.order_id}`}>{a.order_code}</Link> · from {a.farmer} · {a.distance_km} km · {dateTime(a.created_at)}</div>
                <StatusBadge status={a.status} />
              </div>
              {a.agent && <p className="text-sm">Agent: {a.agent}</p>}
              {a.status === 'open' && (
                <div className="mt-2 flex flex-wrap gap-2">
                  <Select className="max-w-xs" value={pick[a.id] ?? ''} onChange={(e) => setPick({ ...pick, [a.id]: e.target.value })}>
                    <option value="">Choose agent…</option>
                    {a.candidates.map((c) => <option key={c.id} value={c.id}>{c.name} · {c.distance_km ?? '?'} km · {c.is_available ? 'online' : 'offline'}</option>)}
                  </Select>
                  <Button size="sm" disabled={!pick[a.id]} onClick={() => assign(a.id)}>Assign</Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
