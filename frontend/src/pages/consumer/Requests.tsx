import { ClipboardList } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { DemoBadge, Empty, ErrorState, LinkButton, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { cropName, dateOnly, qty, relative, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { DemandRequest } from '../../lib/types'

export default function Requests() {
  const { t } = useTranslation()
  const { data, loading, error, reload } = useApi<DemandRequest[]>('/requests/mine')
  useLiveRefresh(reload)
  return (
    <div>
      <PageHeader title={t('requests')} action={<LinkButton to="/consumer/requests/new">{t('newRequest')}</LinkButton>} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.length ? (
        <Empty icon={<ClipboardList className="h-10 w-10" />} title="No requests yet" text="Post what you need and nearby farmers will reply with offers." action={<LinkButton to="/consumer/requests/new">{t('newRequest')}</LinkButton>} />
      ) : (
        <div className="space-y-3">
          {data.map((r) => (
            <Link key={r.id} to={`/consumer/requests/${r.id}`} className="block rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:ring-leaf-300">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold">{qty(r.quantity, r.unit)} {cropName(r.crop)} {r.variety && <span className="font-normal text-gray-500">· {r.variety}</span>}<DemoBadge show={r.is_demo} /></div>
                <StatusBadge status={r.status} />
              </div>
              <div className="mt-1 text-sm text-gray-600">{dateOnly(r.required_date)} · {windowText(r.window_start, r.window_end)} · {r.offer_count} offer(s) · {r.eligible_farmer_count} eligible farmer(s)</div>
              <div className="text-xs text-gray-400">Posted {relative(r.created_at)}</div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
