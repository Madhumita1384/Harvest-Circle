import { Leaf } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { assetUrl } from '../lib/api'
import { cropName, dateOnly, qty, rupee } from '../lib/format'
import type { Listing } from '../lib/types'
import { FarmerChip } from './ui'

export default function ListingCard({ l }: { l: Listing }) {
  const { t } = useTranslation()
  return (
    <Link to={`/consumer/listings/${l.id}`} className="group flex flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-black/5 transition hover:shadow-md">
      <div className="flex h-28 items-center justify-center bg-gradient-to-br from-leaf-100 to-turmeric-50">
        {l.photo_url ? <img src={assetUrl(l.photo_url)} alt={l.crop.name} className="h-full w-full object-cover" /> : <Leaf className="h-10 w-10 text-leaf-400" />}
      </div>
      <div className="flex flex-1 flex-col gap-1 p-3">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="font-semibold text-gray-900">{cropName(l.crop)}</h3>
          <span className="font-bold text-leaf-700">{rupee(l.price_per_unit)}/{l.unit}</span>
        </div>
        {l.variety && <div className="text-xs text-gray-500">{l.variety}</div>}
        <div className="text-xs text-gray-600">{qty(l.quantity_available, l.unit)} available · {t('harvestDate')}: {dateOnly(l.harvest_date)}</div>
        <div className="mt-auto pt-2"><FarmerChip f={l.farmer} /></div>
      </div>
    </Link>
  )
}
