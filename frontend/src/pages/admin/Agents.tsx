import { useState } from 'react'
import { Badge, Button, Card, Empty, ErrorState, PageHeader, Spinner, StatusBadge, Tabs } from '../../components/ui'
import { post } from '../../lib/api'
import { useApi } from '../../lib/hooks'
import type { User } from '../../lib/types'

export default function AdminAgents() {
  const [tab, setTab] = useState<'pending' | 'approved' | 'rejected'>('pending')
  const { data, loading, error, reload } = useApi<(User & { active_jobs: number })[]>(`/admin/agents?status=${tab}`)
  const act = async (path: string, body?: unknown) => { try { await post(path, body) } catch (e) { alert((e as Error).message) } reload() }
  return (
    <div>
      <PageHeader title="Delivery agents" subtitle="New agents cannot receive deliveries until approved." />
      <Tabs tabs={[{ id: 'pending', label: 'Awaiting approval' }, { id: 'approved', label: 'Approved' }, { id: 'rejected', label: 'Rejected' }]} value={tab} onChange={setTab} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.length ? <Empty title="No agents here" /> : (
        <div className="grid gap-3 md:grid-cols-2">
          {data.map((u) => (
            <Card key={u.id}>
              <div className="flex items-center justify-between"><b>{u.name}</b><StatusBadge status={u.agent!.approval_status} /></div>
              <div className="mt-1 text-sm text-gray-600">{u.agent!.vehicle_type.replace('_', ' ')} · {u.agent!.vehicle_reg_no} · {u.agent!.operating_area}</div>
              <div className="text-xs text-gray-500">{u.phone} · {u.email}</div>
              <div className="mt-1 flex gap-2">{u.agent!.is_available ? <Badge tone="green">online</Badge> : <Badge>offline</Badge>}{u.active_jobs > 0 && <Badge tone="blue">{u.active_jobs} active job(s)</Badge>}{u.is_demo && <Badge tone="amber">demo</Badge>}</div>
              {tab === 'pending' && (
                <div className="mt-3 flex gap-2">
                  <Button size="sm" onClick={() => act(`/admin/agents/${u.id}/approve`)}>Approve</Button>
                  <Button size="sm" variant="ghost" onClick={() => { const r = prompt('Reason for rejection'); if (r) act(`/admin/agents/${u.id}/reject`, { reason: r }) }}>Reject</Button>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
