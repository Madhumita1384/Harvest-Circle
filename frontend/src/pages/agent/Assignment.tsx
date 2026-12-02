import { Camera, Navigation, Phone, Radio } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { navLinks, PointsMap, useRoute } from '../../components/Maps'
import { Alert, Button, Card, ErrorState, Field, Input, PageHeader, Spinner, StatusBadge } from '../../components/ui'
import { post } from '../../lib/api'
import { dateOnly, rupee, windowText } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { SubOrder } from '../../lib/types'
import type { AssignmentRow } from './Dashboard'

type Detail = AssignmentRow & { detail?: SubOrder; pickup?: { lat: number; lng: number }; drop?: { lat: number; lng: number } }

export default function AgentAssignment() {
  const { id } = useParams()
  const nav = useNavigate()
  const { data: a, loading, error, reload } = useApi<Detail>(`/agent/assignments/${id}`)
  const [err, setErr] = useState<string | null>(null)
  const [ok, setOk] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [code, setCode] = useState('')
  const [otp, setOtp] = useState('')
  const [scanning, setScanning] = useState(false)
  const active = !!a && ['accepted', 'picked_up', 'in_transit'].includes(a.status)
  const tracker = useTracker(active ? a!.id : null)

  const act = useCallback(async (fn: () => Promise<unknown>, msg: string) => {
    setErr(null); setOk(null); setBusy(true)
    try { await fn(); setOk(msg); reload() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }, [reload])

  const route = useRoute(tracker.pos ? [tracker.pos.lat, tracker.pos.lng] : (a?.status === 'accepted' ? null : a?.pickup ? [a.pickup.lat, a.pickup.lng] : null),
    a?.status === 'accepted' ? (a?.pickup ? [a.pickup.lat, a.pickup.lng] : null) : (a?.drop ? [a.drop.lat, a.drop.lng] : null))

  if (loading) return <Spinner />
  if (error || !a) return <ErrorState message={error ?? 'Not found'} onRetry={reload} />
  const d = a.detail
  const target = a.status === 'accepted' ? a.pickup : a.drop
  const links = target ? navLinks(target.lat, target.lng, tracker.pos ? [tracker.pos.lat, tracker.pos.lng] : undefined) : null

  return (
    <div className="space-y-5">
      <PageHeader back="/agent" title={`Delivery ${a.order_code}`} subtitle={`${a.items.join(', ')} · deliver ${dateOnly(a.delivery_date)} ${windowText(a.window_start, a.window_end)} · earn ${rupee(a.agent_fee)}`} action={<StatusBadge status={a.status} />} />
      {a.pickup && a.drop && (
        <PointsMap height={300} route={route?.coords} points={[
          { id: 'p', lat: a.pickup.lat, lng: a.pickup.lng, icon: 'farm', label: 'Pickup (farm)' },
          { id: 'd', lat: a.drop.lat, lng: a.drop.lng, icon: 'home', label: 'Drop (customer)' },
          ...(tracker.pos ? [{ id: 'me', lat: tracker.pos.lat, lng: tracker.pos.lng, icon: 'agent' as const, label: 'You' }] : []),
        ]} />
      )}
      {route && !route.approx && route.km && <p className="text-xs text-gray-500">Route to next stop: {route.km.toFixed(1)} km, ~{Math.round(route.min ?? 0)} min (OSRM estimate)</p>}
      {links && active && (
        <div className="flex flex-wrap gap-2">
          <a href={links.google} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-xl bg-leaf-600 px-4 py-2.5 text-sm font-semibold text-white"><Navigation className="h-4 w-4" />Navigate to {a.status === 'accepted' ? 'farm' : 'customer'} (Google Maps)</a>
          <a href={links.osm} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-leaf-700 ring-1 ring-leaf-200">OpenStreetMap directions</a>
        </div>
      )}

      {active && (
        <Card title={<span className="flex items-center gap-2"><Radio className={`h-4 w-4 ${tracker.sharing ? 'text-leaf-600' : 'text-gray-400'}`} />Live location sharing</span>}>
          <p className="text-sm text-gray-600">Shares your location with the customer and farmer for this delivery only, every ~15 seconds. It stops automatically when the delivery is completed or cancelled.</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {tracker.sharing ? <Button variant="secondary" size="sm" onClick={tracker.stop}>Pause sharing</Button> : <Button size="sm" onClick={tracker.start}>Start sharing location</Button>}
            {tracker.last && <span className="text-xs text-gray-500">Last sent {tracker.last.toLocaleTimeString()}{tracker.info ? ` · ${tracker.info}` : ''}</span>}
          </div>
          {tracker.error && <Alert tone="warn" className="mt-2">{tracker.error}</Alert>}
        </Card>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {d?.pickup && (
          <Card title="1 · Pickup at farm">
            <p className="text-sm"><b>{d.farmer.name}</b>, {d.pickup.address}</p>
            {d.pickup.farmer_phone && <a href={`tel:${d.pickup.farmer_phone}`} className="mt-1 inline-flex items-center gap-1 text-sm text-leaf-700"><Phone className="h-3.5 w-3.5" />{d.pickup.farmer_phone}</a>}
            <ul className="mt-2 text-sm">{d.items.map((i) => <li key={i.id}>• {i.quantity} {i.unit} {i.crop}{i.batch_code && ` (batch ${i.batch_code})`}</li>)}</ul>
            {a.status === 'accepted' && (
              <div className="mt-3 space-y-2">
                {scanning ? <QRScanner onResult={(txt) => { setScanning(false); setCode(txt); act(() => post(`/agent/assignments/${a.id}/pickup`, { token: txt }), 'Pickup confirmed. Head to the customer.') }} onClose={() => setScanning(false)} />
                  : <Button onClick={() => setScanning(true)}><Camera className="h-4 w-4" />Scan farmer’s QR</Button>}
                <div className="flex gap-2"><Input placeholder="Or type the code shown under the QR" value={code} onChange={(e) => setCode(e.target.value)} />
                  <Button variant="secondary" loading={busy} disabled={code.length < 8} onClick={() => act(() => post(`/agent/assignments/${a.id}/pickup`, { token: code }), 'Pickup confirmed.')}>Confirm</Button></div>
                <p className="text-xs text-gray-500">You confirm collection of the stated items only; produce quality is the farmer’s responsibility.</p>
                <Button variant="ghost" size="sm" onClick={() => act(async () => { await post(`/agent/assignments/${a.id}/reject`, { reason: 'Released by agent before pickup' }); nav('/agent') }, 'Released')}>Release this job</Button>
              </div>
            )}
          </Card>
        )}
        {d?.dropoff && (
          <Card title="2 · Deliver to customer">
            <p className="text-sm"><b>{d.dropoff.consumer_name}</b>, {d.dropoff.address}</p>
            <a href={`tel:${d.dropoff.consumer_phone}`} className="mt-1 inline-flex items-center gap-1 text-sm text-leaf-700"><Phone className="h-3.5 w-3.5" />{d.dropoff.consumer_phone}</a>
            {a.status === 'in_transit' && (
              <div className="mt-3 space-y-2">
                <Field label="Customer’s 6-digit OTP"><Input inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))} /></Field>
                <Button loading={busy} disabled={otp.length !== 6} onClick={() => act(() => post(`/agent/assignments/${a.id}/deliver`, { otp }), 'Delivered! Tracking stopped.')}>Complete delivery</Button>
              </div>
            )}
          </Card>
        )}
      </div>
      {a.status === 'delivered' && <Alert tone="success">Delivered. {rupee(a.agent_fee)} added to your earnings.</Alert>}
      {ok && <Alert tone="success">{ok}</Alert>}
      {err && <Alert tone="error">{err}</Alert>}
    </div>
  )
}

/** Watches GPS and posts the position for an active assignment only. */
function useTracker(assignmentId: number | null) {
  const [sharing, setSharing] = useState(false)
  const [pos, setPos] = useState<{ lat: number; lng: number } | null>(null)
  const [last, setLast] = useState<Date | null>(null)
  const [info, setInfo] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const watch = useRef<number | null>(null)
  const lastSent = useRef(0)
  const stop = useCallback(() => {
    if (watch.current != null) navigator.geolocation.clearWatch(watch.current)
    watch.current = null
    setSharing(false)
  }, [])
  const start = useCallback(() => {
    if (!assignmentId) return
    if (!('geolocation' in navigator)) return setError('GPS is not available on this device.')
    setError(null)
    setSharing(true)
    watch.current = navigator.geolocation.watchPosition(async (p) => {
      const here = { lat: p.coords.latitude, lng: p.coords.longitude }
      setPos(here)
      if (Date.now() - lastSent.current < 15000) return
      lastSent.current = Date.now()
      try {
        const r = await post<{ remaining_km: number; eta_min: number }>(`/agent/assignments/${assignmentId}/location`, { ...here, accuracy_m: p.coords.accuracy })
        setLast(new Date())
        setInfo(`${r.remaining_km} km to next stop, ~${r.eta_min} min`)
      } catch (e) {
        setError((e as Error).message)
        if ((e as { status?: number }).status === 409) stop()
      }
    }, (e) => setError(e.code === e.PERMISSION_DENIED ? 'Location permission denied — customers will not see live tracking. You can still complete the delivery.' : 'GPS signal lost. Retrying…'),
    { enableHighAccuracy: true, maximumAge: 5000, timeout: 20000 })
  }, [assignmentId, stop])
  useEffect(() => { if (!assignmentId) stop() }, [assignmentId, stop])
  useEffect(() => stop, [stop])
  return { sharing, pos, last, info, error, start, stop }
}

function QRScanner({ onResult, onClose }: { onResult: (text: string) => void; onClose: () => void }) {
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let scanner: { stop: () => Promise<void>; clear: () => void } | null = null
    let done = false
    import('html5-qrcode').then(({ Html5Qrcode }) => {
      const s = new Html5Qrcode('qr-reader')
      scanner = s
      s.start({ facingMode: 'environment' }, { fps: 10, qrbox: 220 }, (text) => {
        if (done) return
        done = true
        s.stop().then(() => onResult(text)).catch(() => onResult(text))
      }, () => {}).catch(() => setErr('Camera unavailable or permission denied. Type the code instead.'))
    })
    return () => { scanner?.stop().catch(() => {}) }
  }, [onResult])
  return (
    <div className="space-y-2">
      <div id="qr-reader" className="overflow-hidden rounded-xl bg-black" />
      {err && <Alert tone="warn">{err}</Alert>}
      <Button variant="ghost" size="sm" onClick={onClose}>Close camera</Button>
    </div>
  )
}
