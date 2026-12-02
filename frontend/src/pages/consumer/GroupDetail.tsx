import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useLiveRefresh } from '../../components/Layout'
import { Alert, Button, Card, Checkbox, DemoBadge, ErrorState, FarmerChip, Field, Input, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { post } from '../../lib/api'
import { useHomeLocation } from '../../lib/data'
import { cropName, dateOnly, dateTime, qty, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Group } from '../../lib/types'

export default function GroupDetail() {
  const { id } = useParams()
  const home = useHomeLocation()
  const { data: g, loading, error, reload, setData } = useApi<Group>(`/groups/${id}`)
  useLiveRefresh(reload)
  const [q, setQ] = useState('5')
  const [max, setMax] = useState('')
  const [picked, setPicked] = useState<number[]>([])
  const [err, setErr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  if (loading) return <Spinner />
  if (error || !g) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />

  const act = async (fn: () => Promise<unknown>, ok?: string) => {
    setErr(null)
    setBusy(true)
    try {
      const r = await fn()
      if (r && typeof r === 'object' && 'id' in r) setData(r as Group)
      else reload()
      if (ok) setMsg(ok)
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const mine = g.my_participation
  return (
    <div className="space-y-5">
      <PageHeader back="/consumer/groups" title={<span className="flex items-center gap-2">{g.title}<DemoBadge show={g.is_demo} /></span>}
        subtitle={`${cropName(g.crop)} · ${g.neighbourhood} · deliver ${dateOnly(g.fulfilment_date)} ${windowText(g.window_start, g.window_end)}`} action={<StatusBadge status={g.status} />} />
      <div className="grid gap-3 sm:grid-cols-4">
        <Card><div className="text-xs text-gray-500">Demand collected</div><div className="text-2xl font-bold">{qty(g.total_quantity, g.unit)}</div>{g.target_quantity && <div className="text-xs text-gray-500">target {g.target_quantity}</div>}</Card>
        <Card><div className="text-xs text-gray-500">Households</div><div className="text-2xl font-bold">{g.participant_count}</div><div className="text-xs text-gray-500">min {g.min_participants}</div></Card>
        <Card><div className="text-xs text-gray-500">Joining closes</div><div className="font-semibold">{dateTime(g.join_deadline)}</div><div className="text-xs text-gray-500">offers until {dateTime(g.offer_deadline)}</div></Card>
        <Card><div className="text-xs text-gray-500">Expected price</div><div className="text-2xl font-bold">{g.best_offer_price ? `${rupee(g.best_offer_price)}` : '—'}</div><div className="text-xs text-gray-500">{g.best_offer_price ? 'best farmer offer' : 'no offers yet'}</div></Card>
      </div>
      <Alert>Rules: the group needs at least {g.min_participants} households and {g.min_total_quantity} {g.unit} by the joining deadline, otherwise it closes and nobody is charged.
        You are only allocated farmer offers at or below your own maximum price. Each household gets a separate order.</Alert>

      {mine ? (
        <Card title="Your participation">
          <p className="text-sm">{qty(mine.quantity, g.unit)} at max {rupee(mine.max_price_per_unit)}/{g.unit} · <StatusBadge status={mine.status} />
            {mine.quantity_allocated > 0 && ` · allocated ${qty(mine.quantity_allocated, g.unit)} — see Orders`}</p>
          {['collecting', 'offers_open'].includes(g.status) && <Button variant="ghost" size="sm" className="mt-2" onClick={() => act(() => post(`/groups/${g.id}/leave`))}>Leave group</Button>}
        </Card>
      ) : g.status === 'collecting' && (
        <Card title="Join this group">
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label={`Quantity (${g.unit})`}><Input type="number" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
            <Field label="Max price per unit" hint={g.price_ceiling_median ? `members' median limit: ${rupee(g.price_ceiling_median)}` : undefined}><Input type="number" value={max} onChange={(e) => setMax(e.target.value)} /></Field>
            <div className="flex items-end"><Button className="w-full" loading={busy} disabled={!home}
              onClick={() => act(() => post(`/groups/${g.id}/join`, { quantity: Number(q), max_price_per_unit: Number(max), address_line: home!.address_line, lat: home!.lat, lng: home!.lng }), 'Joined!')}>Join</Button></div>
          </div>
          {!home && <p className="mt-2 text-sm text-turmeric-700">Add a delivery address in Profile first.</p>}
        </Card>
      )}

      {g.is_creator && g.status === 'collecting' && (
        <Card title="Coordinator">
          <p className="mb-2 text-sm text-gray-600">You can close joining early. The same minimum rules apply.</p>
          <Button variant="secondary" loading={busy} onClick={() => act(() => post(`/groups/${g.id}/close-joining`))}>Close joining now</Button>
        </Card>
      )}

      <Card title={`Farmer offers (${g.offers?.length ?? 0})`}>
        {!g.offers?.length ? <p className="text-sm text-gray-500">{g.status === 'collecting' ? 'Nearby farmers can see the aggregated demand and may offer before joining closes.' : 'No offers yet.'}</p> : (
          <div className="space-y-2">
            {g.offers.map((o) => (
              <div key={o.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl p-3 ring-1 ring-gray-100">
                <div><FarmerChip f={o.farmer} /><div className="text-xs text-gray-500">{qty(o.quantity_offered, o.unit)} · ready {dateTime(o.estimated_fulfilment_at)}</div></div>
                <div className="flex items-center gap-3">
                  <span className="text-lg font-bold text-leaf-700">{rupee(o.price_per_unit)}/{o.unit}</span>
                  {g.is_creator && g.status === 'offers_open' && o.status === 'submitted'
                    ? <Checkbox label="Award" checked={picked.includes(o.id)} onChange={(v) => setPicked((p) => v ? [...p, o.id] : p.filter((x) => x !== o.id))} />
                    : <StatusBadge status={o.status} />}
                </div>
              </div>
            ))}
          </div>
        )}
        {g.is_creator && g.status === 'offers_open' && (
          <Button className="mt-3" disabled={!picked.length} loading={busy} onClick={() => act(() => post(`/groups/${g.id}/award`, { offer_ids: picked }), 'Awarded. Each member gets a separate order; farmers will confirm.')}>Award selected offers</Button>
        )}
      </Card>
      {msg && <Alert tone="success">{msg}</Alert>}
      {err && <Alert tone="error">{err}</Alert>}
    </div>
  )
}
