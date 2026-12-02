import { Bike, MapPin, Power } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { Alert, Badge, Button, Card, Empty, ErrorState, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { patch, post } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { dateOnly, rupee, windowText } from '../../lib/format'
import { requestPosition, useApi } from '../../lib/hooks'

export interface AssignmentRow {
  id: number
  status: string
  distance_km: number
  agent_fee: number
  order_code: string
  order_id: number
  suborder_id: number
  items: string[]
  delivery_date?: string | null
  window_start?: string | null
  window_end?: string | null
  pickup_area: string
  distance_to_pickup_km?: number | null
  delivered_at?: string | null
  created_at: string
}

export default function AgentDashboard() {
  const { t } = useTranslation()
  const { user, setUser } = useAuth()
  const approved = user?.agent?.approval_status === 'approved'
  const avail = useApi<{ online: boolean; items: AssignmentRow[] }>(approved ? '/agent/assignments/available' : null)
  const mine = useApi<{ active: AssignmentRow[]; history: AssignmentRow[] }>(approved ? '/agent/assignments' : null)
  useLiveRefresh(() => { avail.reload(); mine.reload() })
  const [busy, setBusy] = useState<number | 'toggle' | null>(null)
  const [err, setErr] = useState<string | null>(null)

  if (!user?.agent) return null
  if (!approved) {
    return (
      <div>
        <PageHeader title={t('deliveries')} />
        <Alert tone={user.agent.approval_status === 'rejected' ? 'error' : 'warn'}>
          {user.agent.approval_status === 'rejected' ? 'Your registration was not approved. Contact support for details.'
            : 'Your account is awaiting administrator approval. You will be notified once approved and can then go online.'}
        </Alert>
      </div>
    )
  }

  const toggle = async () => {
    setBusy('toggle'); setErr(null)
    try {
      const going = !user.agent!.is_available
      let loc = {}
      if (going) {
        try { const p = await requestPosition(); loc = { base_lat: p.lat, base_lng: p.lng } } catch { /* keep stored base location */ }
      }
      setUser(await patch('/me/agent', { is_available: going, ...loc }))
      avail.reload()
    } catch (e) { setErr((e as Error).message) } finally { setBusy(null) }
  }
  const act = async (id: number, action: 'accept' | 'reject') => {
    setBusy(id); setErr(null)
    try { await post(`/agent/assignments/${id}/${action}`, action === 'reject' ? { reason: 'Not convenient' } : undefined); avail.reload(); mine.reload() }
    catch (e) { setErr((e as Error).message); avail.reload() } finally { setBusy(null) }
  }

  return (
    <div className="space-y-6">
      <PageHeader title={t('deliveries')} subtitle={`${user.agent.vehicle_type.replace('_', ' ')} · ${user.agent.vehicle_reg_no} · ${user.agent.operating_area}`}
        action={<Button variant={user.agent.is_available ? 'secondary' : 'primary'} onClick={toggle} loading={busy === 'toggle'}><Power className="h-4 w-4" />{user.agent.is_available ? t('goOffline') : t('goOnline')}</Button>} />
      <div className="flex items-center gap-2 text-sm">
        <span className={`h-2.5 w-2.5 rounded-full ${user.agent.is_available ? 'bg-leaf-500' : 'bg-gray-400'}`} />
        {user.agent.is_available ? 'Online — you can receive nearby delivery requests' : 'Offline — you won’t receive new requests'}
      </div>
      <p className="text-xs text-gray-500">Going online reads your location once (if you allow) to show nearby pickups. Continuous location sharing happens only while you have an active delivery.</p>
      {err && <Alert tone="error">{err}</Alert>}

      <Card title="Current deliveries">
        {mine.loading ? <Spinner /> : mine.error ? <ErrorState message={mine.error} onRetry={mine.reload} /> : !mine.data?.active.length ? <p className="text-sm text-gray-500">No active delivery.</p> : (
          <div className="space-y-2">
            {mine.data.active.map((a) => (
              <Link key={a.id} to={`/agent/assignments/${a.id}`} className="flex items-center justify-between rounded-xl bg-leaf-50 p-3 ring-1 ring-leaf-200">
                <div><div className="font-semibold">{a.order_code} · {a.items.join(', ')}</div><div className="text-xs text-gray-600">Pickup: {a.pickup_area} · {a.distance_km} km trip</div></div>
                <StatusBadge status={a.status} />
              </Link>
            ))}
          </div>
        )}
      </Card>

      <Card title="Available near you">
        {!user.agent.is_available ? <Empty icon={<Bike className="h-8 w-8" />} title="You are offline" text="Go online to see delivery requests near you." /> :
          avail.loading ? <Spinner /> : !avail.data?.items.length ? <Empty icon={<Bike className="h-8 w-8" />} title="No delivery requests nearby right now" text="New requests appear here and you’ll be notified." /> : (
            <div className="space-y-3">
              {avail.data.items.map((a) => (
                <div key={a.id} className="rounded-xl p-3 ring-1 ring-gray-200">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-semibold">{a.items.join(', ')}</div>
                    <Badge tone="green">Earn {rupee(a.agent_fee)}</Badge>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-3 text-xs text-gray-600">
                    <span className="flex items-center gap-1"><MapPin className="h-3 w-3" />Pickup {a.pickup_area}{a.distance_to_pickup_km != null && ` (${a.distance_to_pickup_km} km from you)`}</span>
                    <span>Trip ~{a.distance_km} km</span>
                    <span>Deliver {dateOnly(a.delivery_date)} {windowText(a.window_start, a.window_end)}</span>
                  </div>
                  <div className="mt-2 flex gap-2">
                    <Button size="sm" loading={busy === a.id} onClick={() => act(a.id, 'accept')}>Accept</Button>
                    <Button size="sm" variant="ghost" onClick={() => act(a.id, 'reject')}>Skip</Button>
                  </div>
                </div>
              ))}
            </div>
          )}
      </Card>
    </div>
  )
}
