import { LifeBuoy } from 'lucide-react'
import { Alert, Card, Empty, ErrorState, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { dateTime, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'

interface C { id: number; order_id: number; category: string; description: string; status: string; resolution?: string; refund_amount: number; created_at: string }

export default function Support() {
  const { data, loading, error, reload } = useApi<C[]>('/complaints/mine')
  return (
    <div className="space-y-5">
      <PageHeader title="Help & complaints" />
      <Alert>To report a problem, open the order and choose “Report a problem”. Produce quality and description are the seller’s responsibility; delivery agents handle transport only. Our team reviews every complaint using the order’s audit trail.</Alert>
      <Card title="My complaints">
        {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.length ? <Empty icon={<LifeBuoy className="h-8 w-8" />} title="No complaints raised" /> : (
          <ul className="divide-y divide-gray-100">
            {data.map((c) => (
              <li key={c.id} className="py-3 text-sm">
                <div className="flex justify-between"><b>#{c.id} · {c.category.replace('_', ' ')}</b><StatusBadge status={c.status} /></div>
                <p>{c.description}</p>
                <p className="text-xs text-gray-500">{dateTime(c.created_at)}</p>
                {c.resolution && <p className="mt-1 text-leaf-800">Response: {c.resolution}{c.refund_amount > 0 && ` · refund ${rupee(c.refund_amount, 2)}`}</p>}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
