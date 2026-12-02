import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { AddressChooser } from '../../components/AddressChooser'
import { LocationPicker, type PickedLocation } from '../../components/Maps'
import { Alert, Button, Card, Field, Input, PageHeader, Select, Textarea } from '../../components/ui'
import { del, patch, post } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { useCrops } from '../../lib/data'
import { cropName, dateOnly, istDate } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { Crop, User } from '../../lib/types'

export default function Profile() {
  const { user, setUser, refresh } = useAuth()
  const [name, setName] = useState(user?.name ?? '')
  const [msg, setMsg] = useState<string | null>(null)
  if (!user) return null
  return (
    <div className="space-y-5">
      <PageHeader title="Profile" subtitle={`${user.role} · ${user.email} · ${user.phone}`} />
      <Card title="Account">
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Name" className="flex-1"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Button onClick={async () => { setUser(await patch<User>('/me', { name })); setMsg('Saved') }}>Save</Button>
        </div>
        {msg && <p className="mt-2 text-sm text-leaf-700">{msg}</p>}
      </Card>
      {user.role === 'consumer' && <Card title="Delivery addresses"><AddressChooser value={user.addresses?.find((a) => a.is_default)?.id ?? null} onChange={() => refresh()} />
        {!!user.addresses?.length && <div className="mt-2 space-x-2">{user.addresses.map((a) => <button key={a.id} className="inline-flex items-center gap-1 text-xs text-red-600" onClick={async () => { await del(`/me/addresses/${a.id}`); refresh() }}><Trash2 className="h-3 w-3" />Remove “{a.address_line.slice(0, 20)}…”</button>)}</div>}
      </Card>}
      {user.role === 'farmer' && <FarmerSettings />}
      {user.role === 'farmer' && <DeclaredCrops />}
      {user.role === 'agent' && <AgentSettings />}
    </div>
  )
}

function FarmerSettings() {
  const { user, setUser } = useAuth()
  const fp = user!.farmer!
  const [f, setF] = useState({ farm_name: fp.farm_name ?? '', farm_address: fp.farm_address, village: fp.village, district: fp.district, state: fp.state, land: String(fp.land_size_acres ?? ''), radius: String(fp.service_radius_km), bio: fp.bio ?? '' })
  const [loc, setLoc] = useState<PickedLocation>({ lat: fp.lat, lng: fp.lng, location_source: fp.location_source === 'gps' ? 'gps' : 'manual' })
  const [msg, setMsg] = useState<string | null>(null)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((s) => ({ ...s, [k]: e.target.value }))
  return (
    <Card title="Farm details">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Farm name"><Input value={f.farm_name} onChange={set('farm_name')} /></Field>
        <Field label="Land size (acres)" hint={fp.is_small_marginal ? 'Recognised as small/marginal farmer' : undefined}><Input type="number" value={f.land} onChange={set('land')} /></Field>
        <Field label="Address" className="sm:col-span-2"><Input value={f.farm_address} onChange={set('farm_address')} /></Field>
        <Field label="Village"><Input value={f.village} onChange={set('village')} /></Field>
        <Field label="District"><Input value={f.district} onChange={set('district')} /></Field>
        <Field label="Service radius (km)" hint="How far you are willing to supply"><Input type="number" value={f.radius} onChange={set('radius')} /></Field>
        <Field label="About your farm" className="sm:col-span-2"><Textarea value={f.bio} onChange={set('bio')} /></Field>
        <div className="sm:col-span-2"><LocationPicker value={loc} onChange={setLoc} /></div>
      </div>
      <Button className="mt-3" onClick={async () => {
        setUser(await patch<User>('/me/farmer', { farm_name: f.farm_name, farm_address: f.farm_address, village: f.village, district: f.district,
          land_size_acres: f.land ? Number(f.land) : null, service_radius_km: Number(f.radius), bio: f.bio, ...loc }))
        setMsg('Saved')
      }}>Save farm details</Button>
      {msg && <span className="ml-3 text-sm text-leaf-700">{msg}</span>}
    </Card>
  )
}

function DeclaredCrops() {
  const crops = useCrops()
  const mine = useApi<{ id: number; crop: Crop; variety?: string; available_from?: string; available_until?: string; weekly_capacity?: number; lead_time_hours: number }[]>('/me/crops')
  const [f, setF] = useState({ crop_id: '', from: istDate(0), until: istDate(30), cap: '50', lead: '12' })
  const [err, setErr] = useState<string | null>(null)
  return (
    <Card title="Crops I grow (declared availability)">
      <p className="mb-3 text-sm text-gray-600">Buyers’ requests for these crops reach you even before you list stock. You still confirm every order yourself.</p>
      <ul className="mb-3 divide-y divide-gray-100 text-sm">
        {mine.data?.map((c) => (
          <li key={c.id} className="flex items-center justify-between py-2">
            <span><b>{cropName(c.crop)}</b> · {dateOnly(c.available_from)} → {dateOnly(c.available_until)} · ~{c.weekly_capacity ?? '?'} {c.crop.default_unit}/week · {c.lead_time_hours}h notice</span>
            <button onClick={async () => { await del(`/me/crops/${c.id}`); mine.reload() }} className="text-red-600" aria-label="Remove"><Trash2 className="h-4 w-4" /></button>
          </li>
        ))}
      </ul>
      <div className="grid gap-2 sm:grid-cols-5">
        <Select value={f.crop_id} onChange={(e) => setF({ ...f, crop_id: e.target.value })}><option value="">Crop…</option>{crops.map((c) => <option key={c.id} value={c.id}>{cropName(c)}</option>)}</Select>
        <Input type="date" value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })} />
        <Input type="date" value={f.until} onChange={(e) => setF({ ...f, until: e.target.value })} />
        <Input type="number" placeholder="weekly qty" value={f.cap} onChange={(e) => setF({ ...f, cap: e.target.value })} />
        <Button disabled={!f.crop_id} onClick={async () => {
          try { await post('/me/crops', { crop_id: Number(f.crop_id), available_from: f.from, available_until: f.until, weekly_capacity: Number(f.cap), lead_time_hours: Number(f.lead) }); mine.reload() }
          catch (e) { setErr((e as Error).message) }
        }}>Add</Button>
      </div>
      {err && <Alert tone="error" className="mt-2">{err}</Alert>}
    </Card>
  )
}

function AgentSettings() {
  const { user, setUser } = useAuth()
  const a = user!.agent!
  const [area, setArea] = useState(a.operating_area)
  const [loc, setLoc] = useState<PickedLocation | null>(a.base_lat != null ? { lat: a.base_lat, lng: a.base_lng!, location_source: 'manual' } : null)
  return (
    <Card title="Delivery profile">
      <p className="mb-2 text-sm">Vehicle: {a.vehicle_type.replace('_', ' ')} · {a.vehicle_reg_no} · status {a.approval_status}</p>
      <Field label="Operating area"><Input value={area} onChange={(e) => setArea(e.target.value)} /></Field>
      <div className="mt-3"><div className="mb-1 text-sm font-medium">Base location (used to find nearby pickups)</div><LocationPicker value={loc} onChange={setLoc} /></div>
      <Button className="mt-3" onClick={async () => setUser(await patch<User>('/me/agent', { operating_area: area, base_lat: loc?.lat, base_lng: loc?.lng }))}>Save</Button>
    </Card>
  )
}
