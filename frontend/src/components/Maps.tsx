import L from 'leaflet'
import { LocateFixed, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { MapContainer, Marker, Polyline, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import { api } from '../lib/api'
import { requestPosition } from '../lib/hooks'
import { Alert, Button, Input } from './ui'

// OpenStreetMap tiles (free, attribution required)
const TILE = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'
const ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
export const DEFAULT_CENTER: [number, number] = [11.0168, 76.9558] // Coimbatore

function pin(color: string, emoji = '') {
  return L.divIcon({
    className: '',
    iconSize: [30, 30],
    iconAnchor: [15, 30],
    popupAnchor: [0, -28],
    html: `<div style="width:30px;height:30px;border-radius:50% 50% 50% 0;background:${color};transform:rotate(-45deg);display:flex;align-items:center;justify-content:center;border:2px solid white;box-shadow:0 1px 4px rgba(0,0,0,.4)"><span style="transform:rotate(45deg);font-size:14px">${emoji}</span></div>`,
  })
}
export const ICONS = {
  farm: pin('#1f6b3a', '🌾'),
  home: pin('#d99a12', '🏠'),
  agent: pin('#0369a1', '🛵'),
  me: pin('#7c3aed', '•'),
  market: pin('#7a5a43', '🏪'),
}

function Recenter({ center, zoom }: { center: [number, number]; zoom?: number }) {
  const map = useMap()
  useEffect(() => {
    map.setView(center, zoom ?? map.getZoom())
  }, [center[0], center[1]]) // eslint-disable-line react-hooks/exhaustive-deps
  return null
}

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap()
  const key = points.map((p) => p.join(',')).join(';')
  useEffect(() => {
    if (points.length >= 2) map.fitBounds(L.latLngBounds(points), { padding: [40, 40], maxZoom: 15 })
    else if (points.length === 1) map.setView(points[0], 13)
  }, [key]) // eslint-disable-line react-hooks/exhaustive-deps
  return null
}

function ClickToSet({ onPick }: { onPick: (lat: number, lng: number) => void }) {
  useMapEvents({ click: (e) => onPick(+e.latlng.lat.toFixed(6), +e.latlng.lng.toFixed(6)) })
  return null
}

export interface PickedLocation {
  lat: number
  lng: number
  location_source: 'gps' | 'manual' | 'geocoded'
}

/** Address parts found for a point (OpenStreetMap). Any field may be missing. */
export interface FoundAddress {
  label?: string | null
  village?: string | null
  district?: string | null
  state?: string | null
  pincode?: string | null
  city?: string | null
}

interface SearchResult extends FoundAddress { lat: number; lng: number }

const SOURCE_LABEL = { gps: 'GPS (device)', manual: 'Set on map', geocoded: 'From address search' }

/**
 * Location chooser that works with or without GPS:
 *  1. search a village / area / town / PIN code, 2. use device GPS (with consent text), or 3. tap/drag the pin.
 * After every change the point is reverse-geocoded and `onAddress` receives village/district/state/PIN.
 */
export function LocationPicker({ value, onChange, onAddress, height = 260 }:
  { value: PickedLocation | null; onChange: (v: PickedLocation) => void; onAddress?: (a: FoundAddress) => void; height?: number }) {
  const { t } = useTranslation()
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [q, setQ] = useState('')
  const [results, setResults] = useState<SearchResult[] | null>(null)
  const [searching, setSearching] = useState(false)
  const [accuracy, setAccuracy] = useState<number | null>(null)
  const [found, setFound] = useState<string | null>(null)
  const center: [number, number] = value ? [value.lat, value.lng] : DEFAULT_CENTER

  // reverse-geocode whenever the point changes (debounced) and report the address parts
  useEffect(() => {
    if (!value) return
    setFound(null)
    const h = window.setTimeout(() => {
      api<FoundAddress>(`/geo/reverse?lat=${value.lat}&lng=${value.lng}`)
        .then((a) => { setFound(a.label ?? null); onAddress?.(a) })
        .catch(() => setFound(null))
    }, 500)
    return () => window.clearTimeout(h)
  }, [value?.lat, value?.lng]) // eslint-disable-line react-hooks/exhaustive-deps

  const set = (lat: number, lng: number, location_source: PickedLocation['location_source']) => {
    setErr(null)
    if (location_source !== 'gps') setAccuracy(null)
    onChange({ lat: +lat.toFixed(6), lng: +lng.toFixed(6), location_source })
  }

  const gps = async () => {
    setBusy(true)
    setErr(null)
    try {
      const p = await requestPosition()
      setAccuracy(p.accuracy)
      set(p.lat, p.lng, 'gps')
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const search = async () => {
    if (q.trim().length < 3) return setErr('Type at least 3 letters of your village, area, town or PIN code.')
    setSearching(true)
    setErr(null)
    try {
      const r = await api<SearchResult[]>(`/geo/search?q=${encodeURIComponent(q.trim())}`)
      setResults(r)
      if (!r.length) setErr('No place found with that name. Try the nearest town or your PIN code, or tap the map.')
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="space-y-2">
      <p className="text-xs text-gray-500">{t('locationWhy')}</p>
      <div className="flex gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search village, area, town or PIN code"
          aria-label="Search location" onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); search() } }} />
        <Button type="button" variant="secondary" onClick={search} loading={searching} aria-label="Search"><Search className="h-4 w-4" /></Button>
      </div>
      {results && results.length > 0 && (
        <ul className="max-h-48 overflow-y-auto rounded-xl bg-white text-sm ring-1 ring-gray-200">
          {results.map((r, i) => (
            <li key={i}>
              <button type="button" className="w-full px-3 py-2 text-left hover:bg-leaf-50"
                onClick={() => { setResults(null); setQ(r.village ?? r.city ?? q); set(r.lat, r.lng, 'geocoded') }}>
                {r.label}
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="secondary" size="sm" onClick={gps} loading={busy}><LocateFixed className="h-4 w-4" />{t('useMyLocation')}</Button>
        <span className="text-xs text-gray-500">{t('pickOnMap')} — you can also drag the pin.</span>
      </div>
      {err && <Alert tone="warn">{err}</Alert>}
      {accuracy != null && accuracy > 500 && (
        <Alert tone="warn">This device gave an approximate location (±{accuracy >= 1000 ? `${(accuracy / 1000).toFixed(1)} km` : `${Math.round(accuracy)} m`}). Laptops often locate by Wi-Fi/IP. Please search your place or drag the pin to the exact spot.</Alert>
      )}
      <div className="overflow-hidden rounded-xl ring-1 ring-gray-200" style={{ height }}>
        <MapContainer center={center} zoom={value ? 14 : 6} style={{ height: '100%' }} scrollWheelZoom={false}>
          <TileLayer url={TILE} attribution={ATTR} />
          <ClickToSet onPick={(lat, lng) => set(lat, lng, 'manual')} />
          {value && (
            <Marker position={[value.lat, value.lng]} icon={ICONS.me} draggable
              eventHandlers={{ dragend: (e) => { const p = (e.target as L.Marker).getLatLng(); set(p.lat, p.lng, 'manual') } }} />
          )}
          {value && <Recenter center={[value.lat, value.lng]} zoom={15} />}
        </MapContainer>
      </div>
      {value ? (
        <p className="text-xs text-gray-600">
          📍 {found ?? `${value.lat.toFixed(5)}, ${value.lng.toFixed(5)} — finding the address…`} <span className="text-gray-400">· {SOURCE_LABEL[value.location_source]}</span>
        </p>
      ) : <p className="text-xs text-turmeric-700">No location chosen yet.</p>}
    </div>
  )
}

export interface MapPoint {
  id: string | number
  lat: number
  lng: number
  icon?: keyof typeof ICONS
  label?: React.ReactNode
}

export function PointsMap({ points, height = 320, center, route }: { points: MapPoint[]; height?: number; center?: [number, number]; route?: [number, number][] }) {
  return (
    <div className="overflow-hidden rounded-xl ring-1 ring-gray-200" style={{ height }}>
      <MapContainer center={center ?? (points[0] ? [points[0].lat, points[0].lng] : DEFAULT_CENTER)} zoom={12} style={{ height: '100%' }} scrollWheelZoom={false}>
        <TileLayer url={TILE} attribution={ATTR} />
        {points.map((p) => (
          <Marker key={p.id} position={[p.lat, p.lng]} icon={ICONS[p.icon ?? 'farm']}>
            {p.label && <Popup>{p.label}</Popup>}
          </Marker>
        ))}
        {route && route.length > 1 && <Polyline positions={route} pathOptions={{ color: '#1f6b3a', weight: 4, opacity: 0.7 }} />}
        <FitBounds points={points.map((p) => [p.lat, p.lng] as [number, number])} />
      </MapContainer>
    </div>
  )
}

/** Road route from the public OSRM demo server; falls back to a straight line if unavailable. */
export function useRoute(from?: [number, number] | null, to?: [number, number] | null) {
  const [route, setRoute] = useState<{ coords: [number, number][]; km?: number; min?: number; approx: boolean } | null>(null)
  const key = from && to ? `${from.join(',')};${to.join(',')}` : ''
  useEffect(() => {
    if (!from || !to) return
    let cancelled = false
    const url = `https://router.project-osrm.org/route/v1/driving/${from[1]},${from[0]};${to[1]},${to[0]}?overview=full&geometries=geojson`
    fetch(url)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((j) => {
        if (cancelled) return
        const r = j.routes?.[0]
        if (!r) throw new Error()
        setRoute({ coords: r.geometry.coordinates.map((c: [number, number]) => [c[1], c[0]]), km: r.distance / 1000, min: r.duration / 60, approx: false })
      })
      .catch(() => !cancelled && setRoute({ coords: [from, to], approx: true }))
    return () => {
      cancelled = true
    }
  }, [key]) // eslint-disable-line react-hooks/exhaustive-deps
  return route
}

export function navLinks(lat: number, lng: number, from?: [number, number]) {
  return {
    google: `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}${from ? `&origin=${from[0]},${from[1]}` : ''}&travelmode=driving`,
    osm: `https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route=${from ? `${from[0]},${from[1]}` : ''};${lat},${lng}`,
  }
}
