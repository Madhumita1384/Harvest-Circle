import { TrendingUp } from 'lucide-react'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import PriceExplorer from '../../components/PriceExplorer'
import { Card, Empty, ErrorState, PageHeader, Select, Spinner } from '../../components/ui'
import { dateOnly, qty, rupee } from '../../lib/format'
import { useApi } from '../../lib/hooks'

interface Insights {
  radius_km: number
  window_days: number
  source: string
  crops: { crop: string; unit: string; requests: number; requested_qty: number; unfulfilled_qty: number; groups: number; group_qty: number; ordered_30d: number; median_budget: number | null; upcoming: { date: string; quantity: number }[] }[]
}

export default function FarmerInsights() {
  const [radius, setRadius] = useState('30')
  const { data, loading, error, reload } = useApi<Insights>(`/farmer/demand-insights?radius_km=${radius}`)
  return (
    <div className="space-y-6">
      <PageHeader title="Price & demand insights" subtitle="Demand from real HarvestCircle buyers near you, plus wholesale market prices with a deep-learning forecast." />
      <section>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Demand around your farm</h2>
          <Select className="w-40" value={radius} onChange={(e) => setRadius(e.target.value)}>{[10, 20, 30, 50, 100].map((r) => <option key={r} value={r}>within {r} km</option>)}</Select>
        </div>
        {loading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.crops.length ? (
          <Empty icon={<TrendingUp className="h-10 w-10" />} title="No buyer demand recorded in this area in the last 30 days" text="Insights are computed only from actual requests and orders — none are estimated." />
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Requested vs. unfulfilled (last 30 days)">
              <div className="h-60">
                <ResponsiveContainer>
                  <BarChart data={data.crops.map((c) => ({ crop: c.crop, requested: c.requested_qty + c.group_qty, unfulfilled: c.unfulfilled_qty, ordered: c.ordered_30d }))}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
                    <XAxis dataKey="crop" fontSize={11} /><YAxis fontSize={11} /><Tooltip /><Legend />
                    <Bar dataKey="requested" fill="#7ccb8f" name="Requested" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                    <Bar dataKey="unfulfilled" fill="#f2b632" name="Still unfulfilled" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                    <Bar dataKey="ordered" fill="#1f6b3a" name="Ordered" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card title="Crops in demand">
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-gray-500"><tr><th>Crop</th><th>Requests</th><th>Unfulfilled</th><th>Median budget</th><th>Upcoming</th></tr></thead>
                <tbody>
                  {data.crops.map((c) => (
                    <tr key={c.crop} className="border-t border-gray-100 align-top">
                      <td className="py-2 font-medium">{c.crop}</td>
                      <td>{c.requests}{c.groups > 0 && <span className="text-xs text-gray-500"> +{c.groups} group</span>}</td>
                      <td>{qty(c.unfulfilled_qty, c.unit)}</td>
                      <td>{c.median_budget ? `${rupee(c.median_budget)}/${c.unit}` : '—'}</td>
                      <td className="text-xs">{c.upcoming.slice(0, 3).map((u) => <div key={u.date}>{dateOnly(u.date)}: {qty(u.quantity, c.unit)}</div>)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-2 text-xs text-gray-500">{data.source}</p>
            </Card>
          </div>
        )}
      </section>
      <section>
        <h2 className="mb-2 text-lg font-semibold">Wholesale market prices & forecast</h2>
        <PriceExplorer />
      </section>
    </div>
  )
}
