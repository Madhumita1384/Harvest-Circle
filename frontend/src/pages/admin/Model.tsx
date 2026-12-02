import PriceExplorer from '../../components/PriceExplorer'
import { Alert, Card, ErrorState, PageHeader, Spinner } from '../../components/ui'
import { useApi } from '../../lib/hooks'

type M = { MAE: number; RMSE: number; 'MAPE_%': number; 'sMAPE_%': number }
interface Info {
  loaded: boolean; reason?: string; version?: string; selected_experiment?: string; trained_at?: string; data_source?: string; data_last_date?: string
  scope?: { districts: string[]; commodities: string[]; n_series: number; n_markets: number }
  splits?: { train: string; val: string; test: string; windows: Record<string, number> }
  features?: string[]; not_used?: string; window_days?: number; horizon_days?: number; hparams?: Record<string, number>
  training?: Record<string, unknown>; inference_latency_ms_cpu?: number; limitations?: string[]
  metrics?: Record<string, { n_points: number; overall: Record<string, M>; by_commodity: Record<string, Record<string, M>>; 'interval_p10_p90_coverage_%': number; 'gru_mae_improvement_vs_persistence_%': number; 'direction_accuracy_on_moves_gt2pct_%': number | null }>
}

const LABEL: Record<string, string> = { gru: 'GRU (P50)', persist: 'Previous day', ma7: '7-day mean', ma28: '28-day mean' }

export default function AdminModel() {
  const { data, loading, error } = useApi<Info>('/prices/model-info')
  if (loading) return <Spinner />
  if (error || !data) return <ErrorState message={error ?? 'Unavailable'} />
  if (!data.loaded) return <Alert tone="warn">Model not loaded: {data.reason}</Alert>
  const test = data.metrics?.test
  return (
    <div className="space-y-5">
      <PageHeader title="Price forecasting model" subtitle={`${data.version} · selected ${data.selected_experiment} · trained ${data.trained_at}`} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Data & setup">
          <ul className="space-y-1 text-sm">
            <li><b>Source:</b> {data.data_source}</li>
            <li><b>Scope:</b> {data.scope?.commodities.join(', ')} · {data.scope?.n_series} market series · districts {data.scope?.districts.join(', ')}</li>
            <li><b>Data up to:</b> {data.data_last_date}</li>
            <li><b>Chronological split:</b> train {data.splits?.train}, validation {data.splits?.val}, test {data.splits?.test}</li>
            <li><b>Windows:</b> {Object.entries(data.splits?.windows ?? {}).map(([k, v]) => `${k} ${v}`).join(', ')}</li>
            <li><b>Input:</b> {data.window_days} days → predicts next {data.horizon_days} days (P10/P50/P90)</li>
            <li><b>Features:</b> {data.features?.join('; ')}</li>
            <li><b>Not used:</b> {data.not_used}</li>
            <li><b>Inference latency:</b> {data.inference_latency_ms_cpu} ms (CPU, single series)</li>
          </ul>
        </Card>
        {test && (
          <Card title={`Test-set results (${test.n_points.toLocaleString()} forecast points)`}>
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-gray-500"><tr><th>Model</th><th>MAE ₹/q</th><th>RMSE</th><th>MAPE</th></tr></thead>
              <tbody>{Object.entries(test.overall).map(([k, v]) => <tr key={k} className={`border-t border-gray-100 ${k === 'gru' ? 'font-semibold text-leaf-800' : ''}`}><td className="py-1">{LABEL[k] ?? k}</td><td>{v.MAE}</td><td>{v.RMSE}</td><td>{v['MAPE_%']}%</td></tr>)}</tbody>
            </table>
            <ul className="mt-3 space-y-1 text-sm">
              <li>MAE change vs. previous-day baseline: <b>{test['gru_mae_improvement_vs_persistence_%']}%</b> improvement</li>
              <li>P10–P90 interval coverage: <b>{test['interval_p10_p90_coverage_%']}%</b> (ideal 80%)</li>
              <li>Direction accuracy on moves &gt; 2%: <b>{test['direction_accuracy_on_moves_gt2pct_%']}%</b></li>
            </ul>
          </Card>
        )}
      </div>
      {data.limitations && <Alert tone="warn"><b>Limitations:</b><ul className="ml-4 list-disc">{data.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Alert>}
      <PriceExplorer />
    </div>
  )
}
