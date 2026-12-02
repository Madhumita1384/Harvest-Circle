import { ClipboardList } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { Badge, DemoBadge, Empty, ErrorState, PageHeader, Spinner, StatusBadge, Tabs } from '../../components/ui'
import { cropName, dateOnly, dateTime, qty, relative, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { DemandRequest, Group, Offer } from '../../lib/types'
import { GroupCard } from '../consumer/Groups'

type Tab = 'requests' | 'groups' | 'offers'

export default function FarmerRequests() {
  const { t } = useTranslation()
  const [sp, setSp] = useSearchParams()
  const tab = (sp.get('tab') as Tab) ?? 'requests'
  const reqs = useApi<DemandRequest[]>(tab === 'requests' ? '/farmer/requests' : null)
  const groups = useApi<(Group & { my_offer?: Offer | null })[]>(tab === 'groups' ? '/farmer/groups' : null)
  const offers = useApi<Offer[]>(tab === 'offers' ? '/farmer/offers' : null)
  useLiveRefresh(() => { reqs.reload(); groups.reload(); offers.reload() })
  return (
    <div>
      <PageHeader title={t('demand')} subtitle="Real requests from buyers within their chosen radius of your farm. You decide whether to offer, how much, and at what price." />
      <Tabs tabs={[{ id: 'requests', label: 'Individual requests' }, { id: 'groups', label: 'Group demand' }, { id: 'offers', label: t('offers') }]} value={tab} onChange={(v) => setSp({ tab: v })} />
      {tab === 'requests' && (reqs.loading ? <Spinner /> : reqs.error ? <ErrorState message={reqs.error} onRetry={reqs.reload} /> : !reqs.data?.length ? (
        <Empty icon={<ClipboardList className="h-10 w-10" />} title="No open requests for your crops nearby" text="Make sure your declared crops and stock are up to date — that’s how buyers’ requests reach you." />
      ) : (
        <div className="space-y-3">
          {reqs.data.map((r) => (
            <Link key={r.id} to={`/farmer/requests/${r.id}`} className="block rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:ring-leaf-300">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold">{qty(r.remaining_quantity ?? r.quantity, r.unit)} {cropName(r.crop)}{r.variety && <span className="font-normal text-gray-500">· {r.variety}</span>}<DemoBadge show={r.is_demo} /></div>
                {r.my_offer ? <StatusBadge status={r.my_offer.status} /> : <Badge tone="amber">Awaiting your offer</Badge>}
              </div>
              <div className="mt-1 text-sm text-gray-600">Needed {dateOnly(r.required_date)} · {windowText(r.window_start, r.window_end)} · {r.distance_km} km from you · {r.fulfilment_preference === 'self_pickup' ? 'buyer collects' : 'delivery'}</div>
              <div className="text-xs text-gray-400">{r.budget_per_unit ? `Buyer budget ${rupee(r.budget_per_unit)}/${r.unit} · ` : ''}{r.offer_count} offer(s) so far · posted {relative(r.created_at)}</div>
            </Link>
          ))}
        </div>
      ))}
      {tab === 'groups' && (groups.loading ? <Spinner /> : !groups.data?.length ? <Empty title="No neighbourhood group demand within reach" /> : (
        <div className="space-y-3">{groups.data.map((g) => <GroupCard key={g.id} g={g} to={`/farmer/groups/${g.id}`} />)}</div>
      ))}
      {tab === 'offers' && (offers.loading ? <Spinner /> : !offers.data?.length ? <Empty title="You haven’t made any offers yet" /> : (
        <div className="space-y-2">
          {offers.data.map((o) => (
            <Link key={o.id} to={o.request_id ? `/farmer/requests/${o.request_id}` : `/farmer/groups/${o.group_id}`} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white p-3 text-sm ring-1 ring-black/5">
              <span>{qty(o.quantity_offered, o.unit)} {o.crop} @ {rupee(o.price_per_unit)} · {o.request_id ? 'request' : 'group'} · expires {dateTime(o.expires_at)}</span>
              <StatusBadge status={o.status} />
            </Link>
          ))}
        </div>
      ))}
    </div>
  )
}
