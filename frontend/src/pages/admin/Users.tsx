import { useState } from 'react'
import { Badge, Button, Card, ErrorState, Input, PageHeader, Select, Spinner } from '../../components/ui'
import { post } from '../../lib/api'
import { dateTime } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Page, User } from '../../lib/types'

type AdminUser = User & { last_login_at?: string | null; created_at: string }

export default function AdminUsers() {
  const [role, setRole] = useState('')
  const [q, setQ] = useState('')
  const [flagged, setFlagged] = useState('')
  const [page, setPage] = useState(1)
  const { data, loading, error, reload } = useApi<Page<AdminUser>>(`/admin/users?page=${page}&size=25${role ? `&role=${role}` : ''}${q ? `&q=${encodeURIComponent(q)}` : ''}${flagged ? `&flagged=${flagged}` : ''}`)
  const act = async (path: string, body?: unknown) => { try { await post(path, body) } catch (e) { alert((e as Error).message) } reload() }
  return (
    <div>
      <PageHeader title="Users" subtitle="Deactivate or flag suspicious accounts. All actions are logged." />
      <div className="mb-4 grid gap-2 sm:grid-cols-4">
        <Input placeholder="Search name, email, phone" onKeyDown={(e) => { if (e.key === 'Enter') { setQ((e.target as HTMLInputElement).value); setPage(1) } }} />
        <Select value={role} onChange={(e) => { setRole(e.target.value); setPage(1) }}><option value="">All roles</option><option value="farmer">Farmers</option><option value="consumer">Consumers</option><option value="agent">Agents</option><option value="admin">Admins</option></Select>
        <Select value={flagged} onChange={(e) => setFlagged(e.target.value)}><option value="">Any</option><option value="true">Flagged only</option></Select>
      </div>
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-gray-500"><tr><th>Name</th><th>Role</th><th>Contact</th><th>Joined / last login</th><th>Status</th><th /></tr></thead>
              <tbody>{data?.items.map((u) => (
                <tr key={u.id} className="border-t border-gray-100 align-top">
                  <td className="py-2 font-medium">{u.name}{u.is_demo && <Badge tone="amber" className="ml-1">demo</Badge>}{u.farmer && <div className="text-xs text-gray-500">{u.farmer.village}, {u.farmer.district}</div>}</td>
                  <td>{u.role}{u.agent && <div className="text-xs text-gray-500">{u.agent.approval_status}</div>}</td>
                  <td className="text-xs">{u.phone}<br />{u.email}</td>
                  <td className="text-xs">{dateTime(u.created_at)}<br />{dateTime(u.last_login_at)}</td>
                  <td>{u.is_active ? <Badge tone="green">active</Badge> : <Badge tone="red">deactivated</Badge>}{u.is_flagged && <Badge tone="amber" className="ml-1" >flagged</Badge>}{u.flag_reason && <div className="text-xs text-gray-500">{u.flag_reason}</div>}</td>
                  <td className="space-x-1 whitespace-nowrap">
                    {u.role !== 'admin' && (u.is_active
                      ? <Button size="sm" variant="ghost" onClick={() => { const r = prompt('Reason for deactivation'); if (r) act(`/admin/users/${u.id}/deactivate`, { reason: r }) }}>Deactivate</Button>
                      : <Button size="sm" variant="ghost" onClick={() => act(`/admin/users/${u.id}/activate`)}>Activate</Button>)}
                    {u.is_flagged ? <Button size="sm" variant="ghost" onClick={() => act(`/admin/users/${u.id}/unflag`)}>Unflag</Button>
                      : <Button size="sm" variant="ghost" onClick={() => { const r = prompt('Why is this account suspicious?'); if (r) act(`/admin/users/${u.id}/flag`, { reason: r }) }}>Flag</Button>}
                  </td>
                </tr>))}
              </tbody>
            </table>
          </div>
          <div className="mt-3 flex items-center gap-2 text-sm">
            <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</Button>
            <span>{data?.total} users · page {page}</span>
            <Button size="sm" variant="secondary" disabled={!data || page * data.size >= data.total} onClick={() => setPage(page + 1)}>Next</Button>
          </div>
        </Card>
      )}
    </div>
  )
}
