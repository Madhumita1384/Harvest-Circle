import { ClipboardList, Package, Search, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import DeliveringTo from '../../components/DeliveringTo'
import ListingCard from '../../components/ListingCard'
import { useLiveRefresh } from '../../components/Layout'
import { Card, Empty, ErrorState, Input, LinkButton, PageHeader, Spinner, Stat, StatusBadge } from '../../components/ui'
import { useAuth } from '../../lib/auth'
import { useHomeLocation } from '../../lib/data'
import { dateOnly, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Listing, Order, Page } from '../../lib/types'

interface Dash {
  active_orders: number
  delivered_orders: number
  open_requests: number
  offers_waiting: number
  total_spent: number
  recent_requests: { id: number; crop: string; quantity: number; unit: string; status: string; required_date: string; offers: number }[]
}

export default function ConsumerHome() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const home = useHomeLocation()
  const nav = useNavigate()
  const [q, setQ] = useState('')
  const dash = useApi<Dash>('/consumer/dashboard')
  const near = useApi<Page<Listing>>(home ? `/listings?lat=${home.lat}&lng=${home.lng}&radius_km=25&size=6` : '/listings?size=6')
  const orders = useApi<Page<Order>>('/orders?status=active&size=3')
  useLiveRefresh(dash.reload)

  return (
    <div className="space-y-6">
      <PageHeader title={`Vanakkam, ${user?.name.split(' ')[0]} 👋`} subtitle={t('tagline')} />
      <DeliveringTo />
      <form onSubmit={(e) => { e.preventDefault(); nav(`/consumer/browse?q=${encodeURIComponent(q)}`) }} className="flex gap-2">
        <Input placeholder="Search tomatoes, onions, brinjal…" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="rounded-xl bg-leaf-600 px-4 text-white" aria-label={t('search')}><Search className="h-5 w-5" /></button>
      </form>

      <div className="grid gap-3 sm:grid-cols-3">
        <Link to="/consumer/requests/new" className="flex items-center gap-3 rounded-2xl bg-leaf-600 p-4 text-white shadow-sm hover:bg-leaf-700">
          <ClipboardList className="h-8 w-8" /><div><div className="font-semibold">{t('newRequest')}</div><div className="text-xs text-leaf-100">Farmers near you will send offers</div></div>
        </Link>
        <Link to="/consumer/browse" className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:bg-leaf-50">
          <Search className="h-8 w-8 text-leaf-600" /><div><div className="font-semibold">Buy now</div><div className="text-xs text-gray-500">Already-harvested produce</div></div>
        </Link>
        <Link to="/consumer/groups" className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:bg-leaf-50">
          <UsersRound className="h-8 w-8 text-turmeric-500" /><div><div className="font-semibold">{t('groups')}</div><div className="text-xs text-gray-500">Pool demand with neighbours</div></div>
        </Link>
      </div>

      {dash.data && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Active orders" value={dash.data.active_orders} />
          <Stat label="Open requests" value={dash.data.open_requests} />
          <Stat label="Offers waiting" value={dash.data.offers_waiting} />
          <Stat label="Spent (delivered)" value={rupee(dash.data.total_spent)} />
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Your requests" action={<Link to="/consumer/requests" className="text-sm text-leaf-700">{t('viewAll')}</Link>}>
          {dash.loading ? <Spinner /> : dash.error ? <ErrorState message={dash.error} onRetry={dash.reload} /> :
            dash.data?.recent_requests.length ? (
              <ul className="divide-y divide-gray-100">
                {dash.data.recent_requests.map((r) => (
                  <li key={r.id}><Link to={`/consumer/requests/${r.id}`} className="flex items-center justify-between gap-2 py-2.5 hover:bg-gray-50">
                    <div><div className="font-medium">{qty(r.quantity, r.unit)} {r.crop}</div><div className="text-xs text-gray-500">{dateOnly(r.required_date)} · {r.offers} live offers</div></div>
                    <StatusBadge status={r.status} />
                  </Link></li>
                ))}
              </ul>
            ) : <Empty title="No requests yet" text="Tell farmers exactly what you need and when." action={<LinkButton to="/consumer/requests/new">{t('newRequest')}</LinkButton>} />}
        </Card>
        <Card title="Active orders" action={<Link to="/consumer/orders" className="text-sm text-leaf-700">{t('viewAll')}</Link>}>
          {orders.loading ? <Spinner /> : orders.data?.items.length ? (
            <ul className="divide-y divide-gray-100">
              {orders.data.items.map((o) => (
                <li key={o.id}><Link to={`/consumer/orders/${o.id}`} className="flex items-center justify-between gap-2 py-2.5 hover:bg-gray-50">
                  <div><div className="font-medium">{o.order_code}</div><div className="text-xs text-gray-500">{o.suborders.flatMap((s) => s.items).map((i) => `${qty(i.quantity, i.unit)} ${i.crop}`).join(', ')}</div></div>
                  <StatusBadge status={o.status} />
                </Link></li>
              ))}
            </ul>
          ) : <Empty icon={<Package className="h-8 w-8" />} title="No active orders" />}
        </Card>
      </div>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Harvested near you {home ? `(25 km of ${home.neighbourhood ?? 'home'})` : ''}</h2>
          <Link to="/consumer/browse" className="text-sm text-leaf-700">{t('viewAll')}</Link>
        </div>
        {near.loading ? <Spinner /> : near.error ? <ErrorState message={near.error} onRetry={near.reload} /> : near.data?.items.length ? (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3">{near.data.items.map((l) => <ListingCard key={l.id} l={l} />)}</div>
        ) : <Empty title="No harvested produce listed nearby right now" text="Post a request and farmers will be notified." action={<LinkButton to="/consumer/requests/new">{t('newRequest')}</LinkButton>} />}
      </section>
    </div>
  )
}
