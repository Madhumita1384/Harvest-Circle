import { MapPin } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useHomeLocation } from '../lib/data'

/** Always shows which address searches and distances are based on, so a wrong address is easy to spot. */
export default function DeliveringTo() {
  const home = useHomeLocation()
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2 rounded-xl bg-white px-3 py-2 text-sm ring-1 ring-black/5">
      <MapPin className="h-4 w-4 shrink-0 text-turmeric-500" />
      {home ? (
        <span className="min-w-0 flex-1 truncate">
          Delivering to: <b>{home.address_line}</b>{home.neighbourhood && home.neighbourhood !== home.address_line ? `, ${home.neighbourhood}` : ''}
        </span>
      ) : <span className="flex-1 text-turmeric-700">No delivery address yet — farmers near you can’t be found until you add one.</span>}
      <Link to="/profile" className="font-semibold text-leaf-700 hover:underline">{home ? 'Change' : 'Add address'}</Link>
    </div>
  )
}
