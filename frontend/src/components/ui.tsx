import clsx from 'clsx'
import { AlertTriangle, CheckCircle2, Info, Loader2, X } from 'lucide-react'
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'accent'

export function Button({ variant = 'primary', loading, className, children, disabled, size = 'md', ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean; size?: 'sm' | 'md' | 'lg' }) {
  return (
    <button
      {...p}
      disabled={disabled || loading}
      className={clsx(
        'inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition focus:outline-none focus-visible:ring-4 disabled:opacity-50 disabled:cursor-not-allowed',
        size === 'sm' && 'px-3 py-1.5 text-sm', size === 'md' && 'px-4 py-2.5 text-sm', size === 'lg' && 'px-6 py-3 text-base',
        variant === 'primary' && 'bg-leaf-600 text-white hover:bg-leaf-700 focus-visible:ring-leaf-200',
        variant === 'accent' && 'bg-turmeric-400 text-leaf-900 hover:bg-turmeric-500 focus-visible:ring-turmeric-100',
        variant === 'secondary' && 'bg-white text-leaf-700 ring-1 ring-leaf-200 hover:bg-leaf-50 focus-visible:ring-leaf-100',
        variant === 'ghost' && 'text-gray-700 hover:bg-gray-100',
        variant === 'danger' && 'bg-red-600 text-white hover:bg-red-700 focus-visible:ring-red-200',
        className,
      )}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  )
}

export function LinkButton({ to, children, variant = 'primary', className }: { to: string; children: ReactNode; variant?: Variant; className?: string }) {
  return (
    <Link to={to} className={clsx('inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition',
      variant === 'primary' && 'bg-leaf-600 text-white hover:bg-leaf-700',
      variant === 'accent' && 'bg-turmeric-400 text-leaf-900 hover:bg-turmeric-500',
      variant === 'secondary' && 'bg-white text-leaf-700 ring-1 ring-leaf-200 hover:bg-leaf-50',
      variant === 'ghost' && 'text-gray-700 hover:bg-gray-100', className)}>
      {children}
    </Link>
  )
}

export function Card({ children, className, title, action }: { children: ReactNode; className?: string; title?: ReactNode; action?: ReactNode }) {
  return (
    <section className={clsx('rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5 sm:p-5', className)}>
      {(title || action) && (
        <div className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="text-base font-semibold text-gray-900">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

const STATUS_TONE: Record<string, string> = {
  delivered: 'green', fulfilled: 'green', confirmed: 'green', approved: 'green', paid: 'green', resolved: 'green',
  awarded: 'green', allocated: 'green', active: 'green', completed: 'green',
  cancelled: 'gray', expired: 'gray', withdrawn: 'gray', rejected: 'gray', paused: 'gray', failed: 'gray',
  sold_out: 'gray', unallocated: 'gray',
  farmer_declined: 'red', disputed: 'red', declined: 'red', refunded: 'blue', partially_refunded: 'blue',
  out_for_delivery: 'blue', in_transit: 'blue', collected: 'blue', agent_assigned: 'blue', picked_up: 'blue',
  accepted: 'blue', selected: 'blue', offer_selected: 'blue', offers_open: 'blue', investigating: 'blue',
}

export function Badge({ children, tone = 'gray', className }: { children: ReactNode; tone?: string; className?: string }) {
  return (
    <span className={clsx('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap',
      tone === 'green' && 'bg-leaf-100 text-leaf-800', tone === 'gray' && 'bg-gray-100 text-gray-700',
      tone === 'red' && 'bg-red-100 text-red-700', tone === 'blue' && 'bg-sky-100 text-sky-800',
      tone === 'amber' && 'bg-turmeric-100 text-turmeric-700', className)}>
      {children}
    </span>
  )
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useTranslation()
  return <Badge tone={STATUS_TONE[status] ?? 'amber'}>{t(`status_${status}`, { defaultValue: status.replaceAll('_', ' ') })}</Badge>
}

export function DemoBadge({ show }: { show?: boolean }) {
  const { t } = useTranslation()
  if (!show) return null
  return <Badge tone="amber" className="uppercase tracking-wide">{t('demo')}</Badge>
}

export function Field({ label, hint, error, children, className }: { label: ReactNode; hint?: ReactNode; error?: string; children: ReactNode; className?: string }) {
  return (
    <label className={clsx('block', className)}>
      <span className="mb-1 block text-sm font-medium text-gray-800">{label}</span>
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-gray-500">{hint}</span>}
      {error && <span className="mt-1 block text-xs text-red-600">{error}</span>}
    </label>
  )
}

const inputCls = 'block w-full rounded-xl border-0 bg-white px-3 py-2.5 text-sm text-gray-900 ring-1 ring-gray-300 placeholder:text-gray-400 focus:ring-2 focus:ring-leaf-500 disabled:bg-gray-50'

export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={clsx(inputCls, p.className)} />
export const Textarea = (p: TextareaHTMLAttributes<HTMLTextAreaElement>) => <textarea rows={3} {...p} className={clsx(inputCls, p.className)} />
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={clsx(inputCls, 'pr-8', p.className)} />

export function Checkbox({ label, checked, onChange }: { label: ReactNode; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-start gap-2 text-sm text-gray-800">
      <input type="checkbox" className="mt-0.5 h-4 w-4 rounded accent-leaf-600" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}</span>
    </label>
  )
}

export function Spinner({ label }: { label?: string }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-gray-500" role="status">
      <Loader2 className="h-5 w-5 animate-spin" /> {label ?? t('loading')}
    </div>
  )
}

export function Alert({ tone = 'info', children, className }: { tone?: 'info' | 'error' | 'success' | 'warn'; children: ReactNode; className?: string }) {
  const Icon = tone === 'error' || tone === 'warn' ? AlertTriangle : tone === 'success' ? CheckCircle2 : Info
  return (
    <div role={tone === 'error' ? 'alert' : undefined} className={clsx('flex gap-2 rounded-xl p-3 text-sm',
      tone === 'info' && 'bg-sky-50 text-sky-900', tone === 'error' && 'bg-red-50 text-red-800',
      tone === 'success' && 'bg-leaf-50 text-leaf-800', tone === 'warn' && 'bg-turmeric-50 text-turmeric-700', className)}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { t } = useTranslation()
  return (
    <Alert tone="error">
      <div className="flex flex-wrap items-center gap-3">
        <span>{message}</span>
        {onRetry && <button className="font-semibold underline" onClick={onRetry}>{t('retry')}</button>}
      </div>
    </Alert>
  )
}

export function Empty({ icon, title, text, action }: { icon?: ReactNode; title: ReactNode; text?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-gray-200 px-6 py-10 text-center">
      {icon && <div className="text-leaf-500">{icon}</div>}
      <p className="font-semibold text-gray-800">{title}</p>
      {text && <p className="max-w-md text-sm text-gray-500">{text}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function Stat({ label, value, hint, icon }: { label: ReactNode; value: ReactNode; hint?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5">
      <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-gray-500">{label}{icon}</div>
      <div className="mt-1 text-2xl font-bold text-gray-900">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-gray-500">{hint}</div>}
    </div>
  )
}

export function PageHeader({ title, subtitle, action, back }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode; back?: string }) {
  const { t } = useTranslation()
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        {back && <Link to={back} className="mb-1 inline-block text-sm text-leaf-700 hover:underline">← {t('back')}</Link>}
        <h1 className="text-2xl font-bold tracking-tight text-gray-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-gray-600">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div role="dialog" aria-modal="true" className="max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:max-w-lg sm:rounded-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold">{title}</h3>
          <button onClick={onClose} aria-label="Close" className="rounded-lg p-1 hover:bg-gray-100"><X className="h-5 w-5" /></button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { id: T; label: ReactNode }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="mb-4 flex gap-1 overflow-x-auto rounded-xl bg-white p-1 ring-1 ring-black/5">
      {tabs.map((tb) => (
        <button key={tb.id} onClick={() => onChange(tb.id)}
          className={clsx('whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium transition',
            value === tb.id ? 'bg-leaf-600 text-white' : 'text-gray-600 hover:bg-gray-100')}>
          {tb.label}
        </button>
      ))}
    </div>
  )
}

export function FarmerChip({ f }: { f: { name: string; village: string; district: string; is_small_marginal: boolean; distance_km?: number; is_demo?: boolean } }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
      <span className="font-semibold text-gray-900">{f.name}</span>
      <span className="text-gray-500">{f.village}, {f.district}</span>
      {f.distance_km != null && <span className="text-gray-500">· {f.distance_km} {t('km')}</span>}
      {f.is_small_marginal && <Badge tone="green">🌱 {t('smallFarmer')}</Badge>}
      <DemoBadge show={f.is_demo} />
    </div>
  )
}
