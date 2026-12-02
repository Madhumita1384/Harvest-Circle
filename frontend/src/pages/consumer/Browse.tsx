import { List, Map as MapIcon } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import DeliveringTo from '../../components/DeliveringTo'
import ListingCard from '../../components/ListingCard'
import { PointsMap } from '../../components/Maps'
import { Button, Empty, ErrorState, Input, LinkButton, PageHeader, Select, Spinner } from '../../components/ui'
import { useCrops, useHomeLocation } from '../../lib/data'
import { cropName } from '../../lib/format'
import { useApi } from '../../lib/hooks'
import type { FarmerPublic, Listing, Page } from '../../lib/types'

export default function Browse() {
  const { t } = useTranslation()
  const [sp, setSp] = useSearchParams()
  const crops = useCrops()
  const home = useHomeLocation()
  const [view, setView] = useState<'list' | 'map'>('list')
  const q = sp.get('q') ?? ''
  const crop = sp.get('crop') ?? ''
  const radius = sp.get('radius') ?? '25'
  const sort = sp.get('sort') ?? 'distance'
  const page = Number(sp.get('page') ?? 1)
  const loc = home ? `&lat=${home.lat}&lng=${home.lng}&radius_km=${radius}` : ''
  const listings = useApi<Page<Listing>>(`/listings?sort=${sort}&page=${page}&size=12${crop ? `&crop_id=${crop}` : ''}${q ? `&q=${encodeURIComponent(q)}` : ''}${loc}`)
  const farmers = useApi<(FarmerPublic & { active_listings: number; crops_listed: string[] })[]>(
    view === 'map' && home ? `/farmers/nearby?lat=${home.lat}&lng=${home.lng}&radius_km=${radius}${crop ? `&crop_id=${crop}` : ''}` : null)
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); if (v) n.set(k, v); else n.delete(k); if (k !== 'page') n.delete('page'); setSp(n) }

  return (
    <div>
      <PageHeader title={t('browse')} subtitle="Harvested produce with confirmed availability. The farmer still confirms your order before it is final."
        action={<div className="flex gap-1 rounded-xl bg-white p-1 ring-1 ring-black/5">
          <Button size="sm" variant={view === 'list' ? 'primary' : 'ghost'} onClick={() => setView('list')}><List className="h-4 w-4" />List</Button>
          <Button size="sm" variant={view === 'map' ? 'primary' : 'ghost'} onClick={() => setView('map')}><MapIcon className="h-4 w-4" />Map</Button>
        </div>} />
      <DeliveringTo />
      <div className="mb-4 grid gap-2 sm:grid-cols-4">
        <Input placeholder={t('search')} defaultValue={q} onKeyDown={(e) => e.key === 'Enter' && set('q', (e.target as HTMLInputElement).value)} />
        <Select value={crop} onChange={(e) => set('crop', e.target.value)}>
          <option value="">All crops</option>
          {crops.map((c) => <option key={c.id} value={c.id}>{cropName(c)}</option>)}
        </Select>
        <Select value={radius} onChange={(e) => set('radius', e.target.value)} disabled={!home}>
          {[5, 10, 25, 50, 100].map((r) => <option key={r} value={r}>{t('radius')}: {r} km</option>)}
        </Select>
        <Select value={sort} onChange={(e) => set('sort', e.target.value)}>
          <option value="distance">Nearest first</option><option value="price">Lowest price</option><option value="harvest">Freshest harvest</option>
        </Select>
      </div>
      {!home && <p className="mb-3 text-sm text-turmeric-700">Add a delivery address in your <Link className="underline" to="/profile">profile</Link> to see distances and filter by radius.</p>}

      {view === 'map' ? (
        home ? (farmers.loading ? <Spinner /> : (
          <PointsMap height={480} points={[
            { id: 'me', lat: home.lat, lng: home.lng, icon: 'home', label: 'You' },
            ...(farmers.data ?? []).map((f) => ({ id: f.id, lat: f.approx_lat, lng: f.approx_lng, icon: 'farm' as const,
              label: <div><b>{f.name}</b><br />{f.village} · {f.distance_km} km<br />{f.crops_listed.join(', ') || 'No live listings'}<br /><Link to={`/farmers/${f.id}`}>View farmer</Link></div> })),
          ]} />
        )) : <Empty title="Set your address to use the map" />
      ) : listings.loading ? <Spinner /> : listings.error ? <ErrorState message={listings.error} onRetry={listings.reload} /> :
        listings.data?.items.length ? (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">{listings.data.items.map((l) => <ListingCard key={l.id} l={l} />)}</div>
            <div className="mt-4 flex items-center justify-center gap-3 text-sm">
              <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => set('page', String(page - 1))}>Previous</Button>
              <span>Page {page} of {Math.max(1, Math.ceil(listings.data.total / listings.data.size))}</span>
              <Button variant="secondary" size="sm" disabled={page * listings.data.size >= listings.data.total} onClick={() => set('page', String(page + 1))}>Next</Button>
            </div>
          </>
        ) : <Empty title="No matching produce listed right now" text="Try a larger radius, or post a request — farmers who grow it will be notified."
          action={<LinkButton to={`/consumer/requests/new${crop ? `?crop=${crop}` : ''}`}>{t('newRequest')}</LinkButton>} />}
    </div>
  )
}
