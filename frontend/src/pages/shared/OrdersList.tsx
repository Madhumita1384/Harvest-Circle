import { Package } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { DemoBadge, Empty, ErrorState, PageHeader, Spinner, StatusBadge, Tabs } from '../../components/ui'
import { dateTime, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Order, Page } from '../../lib/types'

export default function OrdersList() {
  const { t } = useTranslation()
  const [tab, setTab] = useState<'active' | 'all'>('active')
  const { data, loading, error, reload } = useApi<Page<Order>>(`/orders?size=50${tab === 'active' ? '&status=active' : ''}`)
  useLiveRefresh(reload)
  return (
    <div>
      <PageHeader title={t('orders')} />
      <Tabs tabs={[{ id: 'active', label: 'Active' }, { id: 'all', label: 'History' }]} value={tab} onChange={setTab} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.items.length ? <Empty icon={<Package className="h-10 w-10" />} title="No orders" /> : (
        <div className="space-y-3">
          {data.items.map((o) => (
            <Link key={o.id} to={`/consumer/orders/${o.id}`} className="block rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:ring-leaf-300">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold">{o.order_code}<DemoBadge show={o.is_demo} /><span className="text-xs font-normal text-gray-500">via {o.source}</span></div>
                <StatusBadge status={o.status} />
              </div>
              <div className="mt-1 text-sm text-gray-700">{o.suborders.flatMap((s) => s.items.map((i) => `${qty(i.quantity, i.unit)} ${i.crop} (${s.farmer.name})`)).join(' · ')}</div>
              <div className="mt-1 text-xs text-gray-500">{dateTime(o.created_at)} · {rupee(o.total, 2)} · payment <StatusBadge status={o.payment_status} /></div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
