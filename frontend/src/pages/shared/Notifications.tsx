import { Bell } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { Button, Empty, ErrorState, PageHeader, Spinner } from '../../components/ui'
import { post } from '../../lib/api'
import { relative } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Notification } from '../../lib/types'

export default function Notifications() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const { data, loading, error, reload } = useApi<{ unread: number; items: Notification[] }>('/notifications?size=100')
  useLiveRefresh(reload)
  const open = async (n: Notification) => {
    if (!n.is_read) await post(`/notifications/${n.id}/read`).catch(() => {})
    if (n.link) nav(n.link)
    else reload()
  }
  return (
    <div>
      <PageHeader title={t('notifications')} action={data && data.unread > 0 && <Button variant="secondary" size="sm" onClick={async () => { await post('/notifications/read-all'); reload() }}>Mark all read</Button>} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.items.length ? <Empty icon={<Bell className="h-10 w-10" />} title="No notifications yet" /> : (
        <ul className="space-y-2">
          {data.items.map((n) => (
            <li key={n.id}>
              <button onClick={() => open(n)} className={`w-full rounded-2xl p-4 text-left ring-1 ${n.is_read ? 'bg-white ring-black/5' : 'bg-leaf-50 ring-leaf-200'}`}>
                <div className="flex justify-between gap-2"><span className="font-semibold">{n.title}</span><span className="shrink-0 text-xs text-gray-500">{relative(n.created_at)}</span></div>
                <p className="text-sm text-gray-700">{n.body}</p>
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 text-xs text-gray-500">SMS/email delivery requires paid provider credentials; this prototype delivers notifications in-app (real-time) and logs SMS messages on the server.</p>
    </div>
  )
}
