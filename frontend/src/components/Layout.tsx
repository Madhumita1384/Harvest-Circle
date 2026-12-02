import clsx from 'clsx'
import {
  BarChart3, Bell, Bike, Boxes, ClipboardList, Gauge, HandCoins, Home, LifeBuoy, LineChart, LogOut, Package, Search,
  ShieldCheck, ShoppingBasket, Sprout, Truck, User as UserIcon, Users, UsersRound, type LucideIcon,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { LANGUAGES } from '../i18n'
import { api, patch } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useSocket } from '../lib/hooks'
import type { Role } from '../lib/types'

type NavItem = { to: string; label: string; icon: LucideIcon; mobile?: boolean }

const NAV: Record<Role, NavItem[]> = {
  consumer: [
    { to: '/consumer', label: 'home', icon: Home, mobile: true },
    { to: '/consumer/browse', label: 'browse', icon: Search, mobile: true },
    { to: '/consumer/requests', label: 'requests', icon: ClipboardList, mobile: true },
    { to: '/consumer/groups', label: 'groups', icon: UsersRound },
    { to: '/consumer/orders', label: 'orders', icon: Package, mobile: true },
    { to: '/prices', label: 'prices', icon: LineChart },
  ],
  farmer: [
    { to: '/farmer', label: 'dashboard', icon: Home, mobile: true },
    { to: '/farmer/requests', label: 'demand', icon: ClipboardList, mobile: true },
    { to: '/farmer/inventory', label: 'inventory', icon: Sprout, mobile: true },
    { to: '/farmer/orders', label: 'orders', icon: Package, mobile: true },
    { to: '/farmer/insights', label: 'insights', icon: LineChart },
  ],
  agent: [
    { to: '/agent', label: 'deliveries', icon: Truck, mobile: true },
    { to: '/agent/earnings', label: 'earnings', icon: HandCoins, mobile: true },
  ],
  admin: [
    { to: '/admin', label: 'dashboard', icon: Gauge, mobile: true },
    { to: '/admin/users', label: 'users', icon: Users, mobile: true },
    { to: '/admin/agents', label: 'agents', icon: Bike },
    { to: '/admin/orders', label: 'orders', icon: Package, mobile: true },
    { to: '/admin/deliveries', label: 'deliveries', icon: Truck },
    { to: '/admin/listings', label: 'listings', icon: Boxes },
    { to: '/admin/complaints', label: 'complaints', icon: ShieldCheck, mobile: true },
    { to: '/admin/model', label: 'model', icon: BarChart3 },
  ],
}

export function LanguageSwitch({ className }: { className?: string }) {
  const { i18n } = useTranslation()
  const { user, setUser } = useAuth()
  return (
    <select
      aria-label="Language"
      className={clsx('rounded-lg border-0 bg-transparent py-1 pl-2 pr-7 text-sm ring-1 ring-gray-200', className)}
      value={i18n.language}
      onChange={async (e) => {
        await i18n.changeLanguage(e.target.value)
        if (user) setUser(await patch('/me', { preferred_language: e.target.value }))
      }}
    >
      {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
    </select>
  )
}

export function Logo() {
  return (
    <Link to="/" className="flex items-center gap-2 font-bold text-leaf-700">
      <img src="/favicon.svg" alt="" className="h-8 w-8" />
      <span className="text-lg tracking-tight">Harvest<span className="text-turmeric-500">Circle</span></span>
    </Link>
  )
}

export default function Layout() {
  const { t } = useTranslation()
  const { user, logout } = useAuth()
  const nav = useNavigate()
  const [unread, setUnread] = useState(0)
  const [toast, setToast] = useState<{ title: string; body: string; link?: string } | null>(null)

  useEffect(() => {
    api<{ unread: number }>('/notifications?size=1').then((r) => setUnread(r.unread)).catch(() => {})
  }, [])

  useSocket(user ? '/ws' : null, (m) => {
    if (m.type === 'notification') {
      setUnread((u) => u + 1)
      setToast({ title: String(m.title), body: String(m.body), link: (m.link as string) ?? undefined })
      window.setTimeout(() => setToast(null), 6000)
    }
    window.dispatchEvent(new CustomEvent('hc:event', { detail: m }))
  })

  if (!user) return null
  const items = NAV[user.role]
  const roleLabel = t(user.role)

  return (
    <div className="min-h-screen pb-20 lg:pb-0 lg:pl-64">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-gray-200 bg-white lg:flex">
        <div className="px-5 py-5"><Logo /></div>
        <nav className="flex-1 space-y-1 px-3">
          {items.map((it) => (
            <NavLink key={it.to} to={it.to} end={it.to.split('/').length === 2}
              className={({ isActive }) => clsx('flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium',
                isActive ? 'bg-leaf-50 text-leaf-700' : 'text-gray-600 hover:bg-gray-50')}>
              <it.icon className="h-5 w-5" />{t(it.label)}
            </NavLink>
          ))}
          <div className="my-3 border-t border-gray-100" />
          {[{ to: '/notifications', label: 'notifications', icon: Bell }, { to: '/profile', label: 'profile', icon: UserIcon },
            { to: '/support', label: 'support', icon: LifeBuoy }].map((it) => (
            <NavLink key={it.to} to={it.to}
              className={({ isActive }) => clsx('flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium',
                isActive ? 'bg-leaf-50 text-leaf-700' : 'text-gray-600 hover:bg-gray-50')}>
              <it.icon className="h-5 w-5" />{t(it.label)}
              {it.to === '/notifications' && unread > 0 && <span className="ml-auto rounded-full bg-turmeric-400 px-2 text-xs font-bold text-leaf-900">{unread}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-gray-100 p-4 text-sm">
          <div className="font-semibold text-gray-900">{user.name}</div>
          <div className="mb-3 text-xs text-gray-500">{roleLabel}{user.is_demo && ' · DEMO'}</div>
          <div className="flex items-center justify-between">
            <LanguageSwitch />
            <button onClick={() => { logout(); nav('/') }} className="flex items-center gap-1 text-gray-600 hover:text-red-600"><LogOut className="h-4 w-4" />{t('logout')}</button>
          </div>
        </div>
      </aside>

      {/* mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-gray-200 bg-white/95 px-4 py-2.5 backdrop-blur lg:hidden">
        <Logo />
        <div className="flex items-center gap-2">
          <LanguageSwitch />
          <Link to="/notifications" className="relative rounded-lg p-2 hover:bg-gray-100" aria-label={t('notifications')}>
            <Bell className="h-5 w-5" />
            {unread > 0 && <span className="absolute -right-0.5 -top-0.5 rounded-full bg-turmeric-400 px-1.5 text-[10px] font-bold text-leaf-900">{unread}</span>}
          </Link>
          <Link to="/profile" className="rounded-lg p-2 hover:bg-gray-100" aria-label={t('profile')}><UserIcon className="h-5 w-5" /></Link>
        </div>
      </header>

      {user.is_demo && (
        <div className="bg-turmeric-50 px-4 py-1.5 text-center text-xs text-turmeric-700">
          Demonstration account — farmers, listings and orders marked DEMO are sample data. Market prices are real AGMARKNET records.
        </div>
      )}

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6"><Outlet /></main>

      {/* mobile bottom nav */}
      <nav className="fixed inset-x-0 bottom-0 z-30 grid border-t border-gray-200 bg-white lg:hidden"
        style={{ gridTemplateColumns: `repeat(${items.filter((i) => i.mobile).length}, minmax(0, 1fr))` }}>
        {items.filter((i) => i.mobile).map((it) => (
          <NavLink key={it.to} to={it.to} end={it.to.split('/').length === 2}
            className={({ isActive }) => clsx('flex flex-col items-center gap-0.5 py-2 text-[11px] font-medium',
              isActive ? 'text-leaf-700' : 'text-gray-500')}>
            <it.icon className="h-5 w-5" /><span className="truncate">{t(it.label)}</span>
          </NavLink>
        ))}
      </nav>

      {toast && (
        <button onClick={() => { setToast(null); if (toast.link) nav(toast.link) }}
          className="fixed bottom-24 right-4 z-50 max-w-sm rounded-2xl bg-leaf-800 p-4 text-left text-white shadow-xl lg:bottom-6">
          <div className="flex items-center gap-2 font-semibold"><ShoppingBasket className="h-4 w-4" />{toast.title}</div>
          <div className="mt-1 text-sm text-leaf-100">{toast.body}</div>
        </button>
      )}
    </div>
  )
}

/** Re-run a callback whenever a realtime order/notification event arrives. */
// eslint-disable-next-line react-refresh/only-export-components
export function useLiveRefresh(cb: () => void) {
  useEffect(() => {
    const h = () => cb()
    window.addEventListener('hc:event', h)
    return () => window.removeEventListener('hc:event', h)
  }, [cb])
}
