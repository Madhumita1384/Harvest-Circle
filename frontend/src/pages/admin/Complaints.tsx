import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Button, Card, Checkbox, Empty, ErrorState, Field, Input, Modal, PageHeader, Select, Spinner, StatusBadge, Tabs, Textarea } from '../../components/ui'
import { post } from '../../lib/api'
import { dateTime, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'

interface Complaint {
  id: number; order_id: number; order_code?: string; suborder_id?: number; category: string; description: string; status: string
  resolution?: string; refund_amount: number; raised_by: { id: number; name: string; role: string }; against?: { id: number; name: string; role: string } | null
  created_at: string; resolved_at?: string
}

export default function AdminComplaints() {
  const [tab, setTab] = useState<'open' | 'investigating' | 'resolved' | 'rejected'>('open')
  const { data, loading, error, reload } = useApi<Complaint[]>(`/admin/complaints?status=${tab}`)
  const [sel, setSel] = useState<Complaint | null>(null)
  return (
    <div>
      <PageHeader title="Complaints & disputes" subtitle="Investigate using the order’s audit trail. Delivery agents are responsible for logistics, sellers for produce quality." />
      <Tabs tabs={[{ id: 'open', label: 'Open' }, { id: 'investigating', label: 'Investigating' }, { id: 'resolved', label: 'Resolved' }, { id: 'rejected', label: 'Rejected' }]} value={tab} onChange={setTab} />
      {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.length ? <Empty title="No complaints here" /> : (
        <div className="space-y-3">
          {data.map((c) => (
            <Card key={c.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold">#{c.id} · {c.category.replace('_', ' ')} · <Link className="text-leaf-700" to={`/admin/orders/${c.order_id}`}>{c.order_code}</Link></div>
                <StatusBadge status={c.status} />
              </div>
              <p className="mt-1 text-sm">{c.description}</p>
              <p className="text-xs text-gray-500">By {c.raised_by.name} ({c.raised_by.role}){c.against && ` against ${c.against.name} (${c.against.role})`} · {dateTime(c.created_at)}</p>
              {c.resolution && <p className="mt-1 text-sm text-leaf-800">Resolution: {c.resolution}{c.refund_amount > 0 && ` · refund ${rupee(c.refund_amount, 2)}`}</p>}
              {['open', 'investigating'].includes(c.status) && <Button size="sm" className="mt-2" onClick={() => setSel(c)}>Handle</Button>}
            </Card>
          ))}
        </div>
      )}
      {sel && <Resolve c={sel} onClose={() => setSel(null)} onDone={() => { setSel(null); reload() }} />}
    </div>
  )
}

function Resolve({ c, onClose, onDone }: { c: Complaint; onClose: () => void; onDone: () => void }) {
  const [status, setStatus] = useState('resolved')
  const [resolution, setResolution] = useState('')
  const [refund, setRefund] = useState('0')
  const [deactivate, setDeactivate] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  return (
    <Modal open onClose={onClose} title={`Complaint #${c.id}`}>
      <div className="space-y-3">
        <Field label="Outcome"><Select value={status} onChange={(e) => setStatus(e.target.value)}><option value="investigating">Mark investigating</option><option value="resolved">Resolve</option><option value="rejected">Reject</option></Select></Field>
        <Field label="Resolution note (sent to the user)"><Textarea value={resolution} onChange={(e) => setResolution(e.target.value)} /></Field>
        <Field label="Refund to consumer (₹, simulated)"><Input type="number" min="0" value={refund} onChange={(e) => setRefund(e.target.value)} /></Field>
        {c.against && c.against.role !== 'admin' && <Checkbox label={`Deactivate ${c.against.name}'s account`} checked={deactivate} onChange={setDeactivate} />}
        {err && <Alert tone="error">{err}</Alert>}
        <Button className="w-full" onClick={async () => {
          try { await post(`/admin/complaints/${c.id}/resolve`, { status, resolution, refund_amount: Number(refund), deactivate_user_id: deactivate ? c.against?.id : null }); onDone() }
          catch (e) { setErr((e as Error).message) }
        }}>Save</Button>
      </div>
    </Modal>
  )
}
