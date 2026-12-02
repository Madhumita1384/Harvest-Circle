import { Bell, ClipboardList, IndianRupee, Package, Sprout } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { Alert, Card, Empty, ErrorState, LinkButton, PageHeader, Spinner, Stat, StatusBadge } from '../../components/ui'
import { useAuth } from '../../lib/auth'
import { cropName, dateOnly, qty, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { DemandRequest, SubOrder } from '../../lib/types'

interface Dash {
  pending_confirmations: number
  active_orders: number
  active_listings: number
  inventory: { crop: string; available: number; reserved: number; unit: string }[]
  earnings_total: number
  earnings_30d: number
  completed_sales: number
  earnings_by_day: { date: string; amount: number }[]
  open_offers: number
  offers_accepted: number
  reliability: { score: number; completed_orders: number; rating_avg: number | null; is_new: boolean }
  commission_note: string
}

export default function FarmerDashboard() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const d = useApi<Dash>('/farmer/dashboard')
  const reqs = useApi<DemandRequest[]>('/farmer/requests')
  const pending = useApi<SubOrder[]>('/farmer/orders?status=farmer_confirmation_pending')
  useLiveRefresh(() => { d.reload(); reqs.reload(); pending.reload() })
  const newDemand = (reqs.data ?? []).filter((r) => !r.my_offer)

  return (
    <div className="space-y-6">
      <PageHeader title={`Vanakkam, ${user?.name.split(' ')[0]} 🌾`} subtitle={user?.farmer ? `${user.farmer.village}, ${user.farmer.district}` : undefined}
        action={<LinkButton to="/farmer/inventory?add=1" variant="accent"><Sprout className="h-4 w-4" />Add harvest</LinkButton>} />

      {pending.data && pending.data.length > 0 && (
        <Alert tone="warn">
          <b>{pending.data.length} order(s) need your confirmation.</b> Confirm only if you can supply — stock is reserved when you confirm.{' '}
          <Link className="font-semibold underline" to="/farmer/orders">Review now</Link>
        </Alert>
      )}

      {d.loading ? <Spinner /> : d.error ? <ErrorState message={d.error} onRetry={d.reload} /> : d.data && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat label="New buyer requests" value={newDemand.length} icon={<Bell className="h-4 w-4" />} />
          <Stat label="Active orders" value={d.data.active_orders} icon={<Package className="h-4 w-4" />} />
          <Stat label="Live listings" value={d.data.active_listings} icon={<Sprout className="h-4 w-4" />} />
          <Stat label="Earned (30 days)" value={rupee(d.data.earnings_30d)} hint={`${rupee(d.data.earnings_total)} all-time · ${d.data.completed_sales} sales`} icon={<IndianRupee className="h-4 w-4" />} />
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3" title="Buyers asking near you" action={<Link to="/farmer/requests" className="text-sm text-leaf-700">{t('viewAll')}</Link>}>
          {reqs.loading ? <Spinner /> : !newDemand.length ? (
            <Empty icon={<ClipboardList className="h-8 w-8" />} title="No new requests right now" text="You’ll get a notification when a buyer near you asks for a crop you grow. Add the crops you grow in Profile." />
          ) : (
            <ul className="divide-y divide-gray-100">
              {newDemand.slice(0, 6).map((r) => (
                <li key={r.id}>
                  <Link to={`/farmer/requests/${r.id}`} className="flex items-center justify-between gap-2 py-3 hover:bg-gray-50">
                    <div>
                      <div className="font-semibold">{qty(r.remaining_quantity ?? r.quantity, r.unit)} {cropName(r.crop)}</div>
                      <div className="text-xs text-gray-500">{dateOnly(r.required_date)} · {windowText(r.window_start, r.window_end)} · {r.distance_km} km{r.budget_per_unit ? ` · budget ${rupee(r.budget_per_unit)}/${r.unit}` : ''}</div>
                    </div>
                    <span className="rounded-lg bg-leaf-600 px-3 py-1.5 text-xs font-semibold text-white">Make offer</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="lg:col-span-2" title="Stock on hand" action={<Link to="/farmer/inventory" className="text-sm text-leaf-700">{t('inventory')}</Link>}>
          {!d.data?.inventory.length ? <p className="text-sm text-gray-500">No stock recorded.</p> : (
            <ul className="space-y-2 text-sm">
              {d.data.inventory.map((i, k) => (
                <li key={k} className="flex justify-between"><span>{i.crop}</span><span><b>{qty(i.available, i.unit)}</b>{i.reserved > 0 && <span className="text-xs text-gray-500"> (+{i.reserved} reserved)</span>}</span></li>
              ))}
            </ul>
          )}
          {d.data && (
            <div className="mt-4 rounded-xl bg-leaf-50 p-3 text-xs text-leaf-800">
              Reliability {Math.round(d.data.reliability.score * 100)}%{d.data.reliability.rating_avg ? ` · ★ ${d.data.reliability.rating_avg}` : ''}{d.data.reliability.is_new ? ' · new seller' : ''}.
              Buyers see this when comparing offers.
            </div>
          )}
        </Card>
      </div>

      {d.data && d.data.earnings_by_day.length > 0 && (
        <Card title="Sales history (delivered orders)">
          <div className="h-52">
            <ResponsiveContainer>
              <BarChart data={d.data.earnings_by_day} margin={{ left: -10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                <XAxis dataKey="date" fontSize={11} tickFormatter={(x) => x.slice(5)} />
                <YAxis fontSize={11} />
                <Tooltip formatter={(v) => rupee(Number(v))} />
                <Bar dataKey="amount" fill="#2e8f4b" radius={[6, 6, 0, 0]} maxBarSize={48} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-gray-500">{d.data.commission_note}</p>
        </Card>
      )}
      <RecentOrders />
    </div>
  )
}

function RecentOrders() {
  const o = useApi<SubOrder[]>('/farmer/orders?status=active')
  if (!o.data?.length) return null
  return (
    <Card title="Active orders">
      <ul className="divide-y divide-gray-100">
        {o.data.map((s) => (
          <li key={s.id}><Link to={`/farmer/orders/${s.id}`} className="flex items-center justify-between py-2.5 hover:bg-gray-50">
            <span className="text-sm"><b>{s.order_code}</b> · {s.items.map((i) => `${qty(i.quantity, i.unit)} ${i.crop}`).join(', ')}</span><StatusBadge status={s.status} />
          </Link></li>
        ))}
      </ul>
    </Card>
  )
}
