import { UsersRound } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { LocationPicker, type PickedLocation } from '../../components/Maps'
import { Alert, Button, DemoBadge, Empty, ErrorState, Field, Input, Modal, PageHeader, Select, Spinner, StatusBadge } from '../../components/ui'
import { post } from '../../lib/api'
import { useCrops, useHomeLocation } from '../../lib/data'
import { cropName, dateOnly, istDate, istToUtcIso, qty, relative, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Group } from '../../lib/types'

export function GroupCard({ g, to }: { g: Group; to: string }) {
  const pct = g.target_quantity ? Math.min(100, (g.total_quantity / g.target_quantity) * 100) : Math.min(100, (g.total_quantity / g.min_total_quantity) * 100)
  return (
    <Link to={to} className="block rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 hover:ring-leaf-300">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-semibold">{g.title}<DemoBadge show={g.is_demo} /></div>
        <StatusBadge status={g.status} />
      </div>
      <div className="mt-1 text-sm text-gray-600">{cropName(g.crop)} · {g.neighbourhood}{g.distance_km != null && ` · ${g.distance_km} km`} · deliver {dateOnly(g.fulfilment_date)}</div>
      <div className="mt-3 h-2 rounded-full bg-gray-100"><div className="h-2 rounded-full bg-leaf-500" style={{ width: `${pct}%` }} /></div>
      <div className="mt-1 flex flex-wrap justify-between gap-2 text-xs text-gray-600">
        <span>{qty(g.total_quantity, g.unit)} from {g.participant_count} household(s){g.target_quantity ? ` · target ${g.target_quantity} ${g.unit}` : ''}</span>
        <span>min {g.min_participants} households / {g.min_total_quantity} {g.unit} · joining closes {relative(g.join_deadline)}</span>
      </div>
      {g.best_offer_price != null && <div className="mt-1 text-xs font-medium text-leaf-700">Best farmer offer so far: {rupee(g.best_offer_price)}/{g.unit}</div>}
    </Link>
  )
}

export default function Groups() {
  const { t } = useTranslation()
  const home = useHomeLocation()
  const [open, setOpen] = useState(false)
  const nearby = useApi<Group[]>(home ? `/groups?lat=${home.lat}&lng=${home.lng}&radius_km=10` : null)
  const mine = useApi<Group[]>('/groups/mine')
  return (
    <div className="space-y-6">
      <PageHeader title={t('groups')} subtitle="Neighbours pool their demand so farmers can supply a larger lot. Each household keeps its own order, quantity and price limit."
        action={<Button onClick={() => setOpen(true)}>Start a group</Button>} />
      <Alert>Group buys are optional and never delay urgent orders — for today’s needs, <Link className="underline" to="/consumer/browse">buy from listings</Link> or <Link className="underline" to="/consumer/requests/new">post a request</Link>.</Alert>
      <section>
        <h2 className="mb-2 font-semibold">Near you</h2>
        {!home ? <Empty title="Add your address in Profile to see groups nearby" /> : nearby.loading ? <Spinner /> : nearby.error ? <ErrorState message={nearby.error} onRetry={nearby.reload} /> :
          nearby.data?.length ? <div className="space-y-3">{nearby.data.map((g) => <GroupCard key={g.id} g={g} to={`/consumer/groups/${g.id}`} />)}</div>
            : <Empty icon={<UsersRound className="h-10 w-10" />} title="No open groups nearby" text="Start one — share the link with your neighbours." />}
      </section>
      <section>
        <h2 className="mb-2 font-semibold">Groups I joined</h2>
        {mine.data?.length ? <div className="space-y-3">{mine.data.map((g) => <GroupCard key={g.id} g={g} to={`/consumer/groups/${g.id}`} />)}</div> : <p className="text-sm text-gray-500">None yet.</p>}
      </section>
      <CreateGroup open={open} onClose={() => setOpen(false)} />
    </div>
  )
}

function CreateGroup({ open, onClose }: { open: boolean; onClose: () => void }) {
  const crops = useCrops()
  const home = useHomeLocation()
  const nav = useNavigate()
  const [f, setF] = useState({ title: '', crop_id: '', unit: 'kg', neighbourhood: home?.neighbourhood ?? '', target: '60', min_p: '3', min_q: '15',
    join_date: istDate(1), join_time: '18:00', offer_date: istDate(2), offer_time: '09:00', fulfil: istDate(2), ws: '07:00', we: '11:00', my_q: '5', my_max: '' })
  const [loc, setLoc] = useState<PickedLocation | null>(home ? { lat: home.lat, lng: home.lng, location_source: 'manual' } : null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((s) => ({ ...s, [k]: e.target.value }))
  const submit = async () => {
    setErr(null)
    if (!loc) return setErr('Set the group centre on the map')
    if (!f.crop_id || !f.my_max) return setErr('Choose a crop and your maximum price')
    setBusy(true)
    try {
      const g = await post<Group>('/groups', {
        title: f.title || `${f.neighbourhood} ${crops.find((c) => String(c.id) === f.crop_id)?.name} group`, crop_id: Number(f.crop_id), unit: f.unit,
        neighbourhood: f.neighbourhood, lat: loc.lat, lng: loc.lng, target_quantity: f.target ? Number(f.target) : null,
        min_participants: Number(f.min_p), min_total_quantity: Number(f.min_q), join_deadline: istToUtcIso(f.join_date, f.join_time),
        offer_deadline: istToUtcIso(f.offer_date, f.offer_time), fulfilment_date: f.fulfil, window_start: f.ws || null, window_end: f.we || null,
        my_quantity: Number(f.my_q), my_max_price: Number(f.my_max), address_line: home?.address_line ?? f.neighbourhood,
        my_lat: home?.lat, my_lng: home?.lng,
      })
      nav(`/consumer/groups/${g.id}`)
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Modal open={open} onClose={onClose} title="Start a neighbourhood group buy">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Crop"><Select value={f.crop_id} onChange={set('crop_id')}><option value="">Select…</option>{crops.map((c) => <option key={c.id} value={c.id}>{cropName(c)}</option>)}</Select></Field>
        <Field label="Neighbourhood"><Input value={f.neighbourhood} onChange={set('neighbourhood')} /></Field>
        <Field label="Title (optional)" className="sm:col-span-2"><Input value={f.title} onChange={set('title')} /></Field>
        <Field label="Target total (kg)"><Input type="number" value={f.target} onChange={set('target')} /></Field>
        <Field label="Min households"><Input type="number" min={2} value={f.min_p} onChange={set('min_p')} /></Field>
        <Field label="Min total quantity"><Input type="number" value={f.min_q} onChange={set('min_q')} /></Field>
        <Field label="Delivery date"><Input type="date" value={f.fulfil} onChange={set('fulfil')} /></Field>
        <Field label="Joining closes"><div className="flex gap-1"><Input type="date" value={f.join_date} onChange={set('join_date')} /><Input type="time" value={f.join_time} onChange={set('join_time')} /></div></Field>
        <Field label="Farmer offers close"><div className="flex gap-1"><Input type="date" value={f.offer_date} onChange={set('offer_date')} /><Input type="time" value={f.offer_time} onChange={set('offer_time')} /></div></Field>
        <Field label="My quantity"><Input type="number" value={f.my_q} onChange={set('my_q')} /></Field>
        <Field label="My max price / unit" hint="You are only allocated offers at or below this"><Input type="number" value={f.my_max} onChange={set('my_max')} /></Field>
        <div className="sm:col-span-2"><div className="mb-1 text-sm font-medium">Group centre (members must be within 3 km)</div><LocationPicker value={loc} onChange={setLoc} height={200} /></div>
      </div>
      {err && <Alert tone="error" className="mt-3">{err}</Alert>}
      <Button className="mt-4 w-full" onClick={submit} loading={busy}>Create group</Button>
    </Modal>
  )
}
