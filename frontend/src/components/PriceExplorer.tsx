import { useEffect, useMemo, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useApi } from '../lib/hooks'
import { dateOnly, rupee } from '../lib/format'
import type { ForecastPoint } from '../lib/types'
import { Alert, Badge, Card, ErrorState, Field, Select, Spinner } from './ui'

interface Series { commodity: string; market: string; district: string; observations: number; first_date: string; last_date: string; forecast_supported: boolean }
interface History { points: { date: string; min: number; max: number; modal: number }[] }
interface Forecast {
  available: boolean; reason?: string; horizon: ForecastPoint[]; model_version: string; data_last_date: string; data_age_days: number
  inference_latency_ms: number; stale_warning: boolean; disclaimer: string
  test_metrics?: { mae: number; mape: number; persistence_mae: number; n_points: number } | null
}

/** Historical AGMARKNET prices + live GRU inference for a selected commodity/market (₹/quintal). */
export default function PriceExplorer({ defaultCommodity }: { defaultCommodity?: string }) {
  const series = useApi<Series[]>('/prices/series')
  const [commodity, setCommodity] = useState(defaultCommodity ?? 'Tomato')
  const [market, setMarket] = useState('')
  const [days, setDays] = useState('120')
  const commodities = useMemo(() => [...new Set((series.data ?? []).map((s) => s.commodity))].sort(), [series.data])
  const markets = (series.data ?? []).filter((s) => s.commodity === commodity).sort((a, b) => a.district.localeCompare(b.district) || a.market.localeCompare(b.market))
  useEffect(() => {
    if (markets.length && !markets.find((m) => m.market === market)) setMarket(markets.find((m) => m.forecast_supported)?.market ?? markets[0].market)
  }, [commodity, series.data]) // eslint-disable-line react-hooks/exhaustive-deps
  const q = market ? `commodity=${encodeURIComponent(commodity)}&market=${encodeURIComponent(market)}` : null
  const hist = useApi<History>(q ? `/prices/history?${q}&days=${days}` : null)
  const fc = useApi<Forecast>(q ? `/prices/forecast?${q}` : null)

  const chart = useMemo(() => {
    const rows: Record<string, Record<string, unknown>> = {}
    hist.data?.points.forEach((p) => { rows[p.date] = { date: p.date, modal: p.modal, range: [p.min, p.max] } })
    if (fc.data?.available) fc.data.horizon.forEach((h) => { rows[h.date] = { ...(rows[h.date] ?? { date: h.date }), p50: h.p50, band: [h.p10, h.p90] } })
    return Object.values(rows).sort((a, b) => String(a.date).localeCompare(String(b.date)))
  }, [hist.data, fc.data])

  if (series.loading) return <Spinner />
  if (series.error) return <ErrorState message={series.error} onRetry={series.reload} />
  if (!series.data?.length) return <Alert>No market price data loaded. Run the ML pipeline and seed script.</Alert>
  const m = markets.find((x) => x.market === market)
  return (
    <Card>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Commodity"><Select value={commodity} onChange={(e) => setCommodity(e.target.value)}>{commodities.map((c) => <option key={c}>{c}</option>)}</Select></Field>
        <Field label="Market"><Select value={market} onChange={(e) => setMarket(e.target.value)}>{markets.map((s) => <option key={s.market} value={s.market}>{s.district} · {s.market}{s.forecast_supported ? '' : ' (history only)'}</option>)}</Select></Field>
        <Field label="History"><Select value={days} onChange={(e) => setDays(e.target.value)}>{[30, 60, 120, 365, 900].map((d) => <option key={d} value={d}>{d} days</option>)}</Select></Field>
      </div>
      {m && <p className="mt-2 text-xs text-gray-500">{m.observations} daily observations from {dateOnly(m.first_date)} to {dateOnly(m.last_date)} (AGMARKNET, ₹/quintal; 1 quintal = 100 kg). Gaps are days without reported prices — never filled with invented values in the chart.</p>}
      <div className="mt-3 h-72">
        {hist.loading ? <Spinner /> : (
          <ResponsiveContainer>
            <ComposedChart data={chart} margin={{ left: 0, right: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#eee" />
              <XAxis dataKey="date" fontSize={11} tickFormatter={(d) => d.slice(2)} minTickGap={24} />
              <YAxis fontSize={11} domain={['auto', 'auto']} />
              <Tooltip formatter={(v) => (Array.isArray(v) ? `${rupee(v[0])}–${rupee(v[1])}` : rupee(Number(v)))} />
              <Legend />
              <Area dataKey="range" stroke="none" fill="#d6c3b3" fillOpacity={0.4} name="Daily min–max" connectNulls={false} isAnimationActive={false} />
              <Line dataKey="modal" stroke="#4a3527" dot={false} strokeWidth={1.5} name="Modal price (actual)" connectNulls={false} isAnimationActive={false} />
              <Area dataKey="band" stroke="none" fill="#7ccb8f" fillOpacity={0.45} name="Forecast P10–P90" isAnimationActive={false} />
              <Line dataKey="p50" stroke="#1f6b3a" strokeWidth={2.5} dot name="GRU forecast (P50)" isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        )}
      </div>
      {fc.data && (fc.data.available ? (
        <div className="mt-3 space-y-2 text-sm">
          <div className="flex flex-wrap gap-2">
            <Badge tone="green">Model {fc.data.model_version}</Badge>
            <Badge tone="blue">Data up to {dateOnly(fc.data.data_last_date)}</Badge>
            <Badge>Inference {fc.data.inference_latency_ms} ms</Badge>
            {fc.data.test_metrics && <Badge tone="amber">Test MAE here: {rupee(fc.data.test_metrics.mae)} (MAPE {fc.data.test_metrics.mape}%) vs. previous-day baseline {rupee(fc.data.test_metrics.persistence_mae)}</Badge>}
          </div>
          <table className="w-full text-left text-xs">
            <thead><tr className="text-gray-500"><th>Date</th><th>P10</th><th>P50</th><th>P90</th><th>≈ ₹/kg (P50)</th></tr></thead>
            <tbody>{fc.data.horizon.map((h) => <tr key={h.date} className="border-t border-gray-100"><td>{dateOnly(h.date)}</td><td>{rupee(h.p10)}</td><td className="font-semibold">{rupee(h.p50)}</td><td>{rupee(h.p90)}</td><td>{rupee(h.p50 / 100, 1)}</td></tr>)}</tbody>
          </table>
          {fc.data.stale_warning && <Alert tone="warn">The latest data is {fc.data.data_age_days} days old. Forecast reliability decreases with stale data.</Alert>}
          <p className="text-xs text-gray-500">{fc.data.disclaimer}</p>
        </div>
      ) : <Alert className="mt-3">Forecast not available: {fc.data.reason}</Alert>)}
    </Card>
  )
}
