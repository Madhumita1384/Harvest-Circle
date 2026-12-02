import { Brain, Info } from 'lucide-react'
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useAuth } from '../lib/auth'
import { useApi } from '../lib/hooks'
import { dateOnly, rupee } from '../lib/format'
import type { ForecastPoint } from '../lib/types'
import { Alert, Badge, Spinner } from './ui'

interface Reference {
  available: boolean
  reason?: string
  crop?: string
  commodity?: string
  market?: string
  market_distance_km?: number | null
  latest?: { date: string; modal_per_kg: number; min_per_kg: number; max_per_kg: number }
  forecast?: {
    model_version: string
    data_last_date: string
    data_age_days: number
    stale_warning: boolean
    inference_latency_ms: number
    horizon_per_kg: ForecastPoint[]
    test_metrics?: { mae: number; mape: number; persistence_mae: number; n_points: number } | null
  } | null
  forecast_note?: string | null
  disclaimer?: string
}

/** Indicative wholesale reference from AGMARKNET + GRU forecast. Never sets the farmer's price. */
export default function PriceInsight({ cropId, lat: latIn, lng: lngIn, compact, yourPrice }: { cropId?: number | null; lat?: number; lng?: number; compact?: boolean; yourPrice?: number | null }) {
  const { user } = useAuth()
  // default to the farmer's own farm so the nearest reference market is chosen
  const lat = latIn ?? user?.farmer?.lat
  const lng = lngIn ?? user?.farmer?.lng
  const q = cropId ? `/prices/reference?crop_id=${cropId}${lat != null ? `&lat=${lat}&lng=${lng}` : ''}` : null
  const { data, loading, error } = useApi<Reference>(q)
  if (!cropId) return null
  if (loading) return <Spinner label="Loading market reference…" />
  if (error) return <Alert tone="warn">Market reference unavailable: {error}</Alert>
  if (!data?.available) return <Alert>No market price reference for this crop yet. {data?.reason}</Alert>
  const fc = data.forecast
  const p = fc?.horizon_per_kg ?? []
  const chart = [
    ...(data.latest ? [{ date: data.latest.date, actual: data.latest.modal_per_kg }] : []),
    ...p.map((x) => ({ date: x.date, p50: x.p50, band: [x.p10, x.p90] as [number, number] })),
  ]
  const nextWeek = p.length ? p[p.length - 1] : null
  return (
    <div className="rounded-2xl bg-gradient-to-br from-leaf-50 to-white p-4 ring-1 ring-leaf-100">
      <div className="flex flex-wrap items-center gap-2">
        <Brain className="h-5 w-5 text-leaf-600" />
        <span className="font-semibold text-leaf-900">Wholesale market reference</span>
        <Badge tone="blue">{data.market}</Badge>
        {data.market_distance_km != null && <span className="text-xs text-gray-500">~{data.market_distance_km} km away</span>}
      </div>
      <div className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
        <div>
          <div className="text-xs text-gray-500">Latest modal price ({dateOnly(data.latest?.date)})</div>
          <div className="text-lg font-bold">{rupee(data.latest?.modal_per_kg, 1)}/kg</div>
          <div className="text-xs text-gray-500">range {rupee(data.latest?.min_per_kg, 1)}–{rupee(data.latest?.max_per_kg, 1)}</div>
        </div>
        {nextWeek && (
          <div>
            <div className="text-xs text-gray-500">GRU forecast for {dateOnly(nextWeek.date)}</div>
            <div className="text-lg font-bold text-leaf-700">{rupee(nextWeek.p50, 1)}/kg</div>
            <div className="text-xs text-gray-500">likely {rupee(nextWeek.p10, 1)}–{rupee(nextWeek.p90, 1)} (P10–P90)</div>
          </div>
        )}
        {yourPrice != null && yourPrice > 0 && data.latest && (
          <div>
            <div className="text-xs text-gray-500">Your asking price</div>
            <div className="text-lg font-bold">{rupee(yourPrice, 1)}/kg</div>
            <div className="text-xs text-gray-500">{yourPrice >= data.latest.modal_per_kg ? '+' : ''}{(((yourPrice - data.latest.modal_per_kg) / data.latest.modal_per_kg) * 100).toFixed(0)}% vs. mandi modal</div>
          </div>
        )}
      </div>
      {!compact && chart.length > 1 && (
        <div className="mt-3 h-44">
          <ResponsiveContainer>
            <ComposedChart data={chart} margin={{ left: -18, right: 6, top: 6 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
              <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} fontSize={11} />
              <YAxis fontSize={11} domain={['auto', 'auto']} />
              <Tooltip formatter={(v) => (Array.isArray(v) ? `${rupee(v[0], 1)}–${rupee(v[1], 1)}` : rupee(Number(v), 1))} />
              <Area dataKey="band" stroke="none" fill="#7ccb8f" fillOpacity={0.35} name="P10–P90" isAnimationActive={false} />
              <Line dataKey="p50" stroke="#1f6b3a" strokeWidth={2} dot name="Forecast (P50)" isAnimationActive={false} />
              <Line dataKey="actual" stroke="#4a3527" strokeWidth={0} dot={{ r: 5 }} name="Latest actual" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}
      {!fc && data.forecast_note && <p className="mt-2 text-xs text-gray-600">Forecast: {data.forecast_note}</p>}
      <p className="mt-2 flex gap-1 text-xs text-gray-500">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        <span>
          {data.disclaimer} Source: AGMARKNET (data.gov.in), data up to {dateOnly(fc?.data_last_date ?? data.latest?.date)}.
          {fc && ` Model ${fc.model_version}${fc.test_metrics ? `, test error here ≈ ${fc.test_metrics.mape}% (MAPE)` : ''}.`}
          {fc?.stale_warning && ' Data is more than 2 weeks old — treat with caution.'}
        </span>
      </p>
    </div>
  )
}
