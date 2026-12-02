import { Package } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { DemoBadge, Empty, ErrorState, PageHeader, Spinner, StatusBadge, Tabs } from '../../components/ui'
import { dateOnly, dateTime, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { SubOrder } from '../../lib/types'

export default function FarmerOrders() {
  const [tab, setTab] = useState<'pending' | 'active' | 'all'>('pending')
  const q = tab === 'pending' ? '?status=farmer_confirmation_pending' : tab === 'active' ? '?status=active' : ''
  const { data, loading, error, reload } = useApi<SubOrder[]>(`/farmer/orders${q}`)
  useLiveRefresh(reload)
  return (
    <div>
      <PageHeader title="Orders" subtitle="Confirm only what you can supply. Confirmation reserves your stock for the buyer." />
      <Tabs tabs={[{ id: 'pending', label: 'Needs confirmation' }, { id: 'active', label: 'Active' }, { id: 'all', label: 'Sales history' }]} value={tab} onChange={setTab} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.length ? <Empty icon={<Package className="h-10 w-10" />} title="Nothing here" /> : (
        <div className="space-y-3">
          {data.map((s) => (
            <Link key={s.id} to={`/farmer/orders/${s.id}`} className="block rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:ring-leaf-300">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold">{s.order_code}<DemoBadge show={s.farmer.is_demo} /></div>
                <StatusBadge status={s.status} />
              </div>
              <div className="mt-1 text-sm">{s.items.map((i) => `${qty(i.quantity, i.unit)} ${i.crop}`).join(', ')} · <b>{rupee(s.goods_total, 2)}</b></div>
              <div className="text-xs text-gray-500">{s.consumer?.name} · for {dateOnly(s.delivery_date)} · {s.fulfilment_preference === 'self_pickup' ? 'buyer collects' : 'agent pickup'}
                {s.status === 'farmer_confirmation_pending' && ` · confirm by ${dateTime(s.confirm_deadline)}`}</div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
