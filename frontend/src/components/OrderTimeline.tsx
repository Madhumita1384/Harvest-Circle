import clsx from 'clsx'
import { Check } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { dateTime } from '../lib/format'
import type { OrderEvent } from '../lib/types'

const FLOW = ['farmer_confirmation_pending', 'confirmed', 'agent_assigned', 'collected', 'out_for_delivery', 'delivered']
const PICKUP_FLOW = ['farmer_confirmation_pending', 'confirmed', 'delivered']

export function ProgressSteps({ status, selfPickup }: { status: string; selfPickup?: boolean }) {
  const { t } = useTranslation()
  const flow = selfPickup ? PICKUP_FLOW : FLOW
  const idx = flow.indexOf(status)
  const failed = ['cancelled', 'farmer_declined'].includes(status)
  return (
    <ol className="flex flex-wrap gap-x-1 gap-y-2">
      {flow.map((s, i) => (
        <li key={s} className="flex items-center gap-1">
          <span className={clsx('flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold',
            failed ? 'bg-gray-200 text-gray-500' : i <= idx ? 'bg-leaf-600 text-white' : 'bg-gray-100 text-gray-400')}>
            {i < idx || (i === idx && s === 'delivered') ? <Check className="h-3.5 w-3.5" /> : i + 1}
          </span>
          <span className={clsx('text-xs', i === idx ? 'font-semibold text-gray-900' : 'text-gray-500')}>{t(`status_${s}`)}</span>
          {i < flow.length - 1 && <span className="mx-1 h-px w-4 bg-gray-300" />}
        </li>
      ))}
    </ol>
  )
}

export function EventLog({ events }: { events: OrderEvent[] }) {
  const { t } = useTranslation()
  if (!events.length) return null
  return (
    <ul className="space-y-2 border-l-2 border-leaf-100 pl-4">
      {events.filter((e) => e.note !== 'aggregate status').map((e, i) => (
        <li key={e.id ?? i} className="relative text-sm">
          <span className="absolute -left-[22px] top-1.5 h-2.5 w-2.5 rounded-full bg-leaf-500" />
          <span className="font-medium">{t(`status_${e.to}`, { defaultValue: e.to })}</span>
          <span className="text-xs text-gray-500"> · {dateTime(e.at)} · by {e.actor_role ?? 'system'}</span>
          {e.note && <div className="text-xs text-gray-600">{e.note}</div>}
        </li>
      ))}
    </ul>
  )
}
