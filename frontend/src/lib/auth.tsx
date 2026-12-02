import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, post, tokenStore } from './api'
import type { User } from './types'
import i18n from '../i18n'

interface AuthState {
  user: User | null
  loading: boolean
  login: (identifier: string, password: string) => Promise<User>
  register: (role: 'farmer' | 'consumer' | 'agent', data: Record<string, unknown>) => Promise<User>
  logout: () => void
  refresh: () => Promise<void>
  setUser: (u: User) => void
}

const Ctx = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const setUser = useCallback((u: User) => {
    setUserState(u)
    if (u.preferred_language && i18n.language !== u.preferred_language) i18n.changeLanguage(u.preferred_language)
  }, [])

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setUserState(null)
      setLoading(false)
      return
    }
    try {
      setUser(await api<User>('/auth/me'))
    } catch {
      setUserState(null)
    } finally {
      setLoading(false)
    }
  }, [setUser])

  useEffect(() => {
    refresh()
    const onLogout = () => setUserState(null)
    window.addEventListener('hc:logout', onLogout)
    return () => window.removeEventListener('hc:logout', onLogout)
  }, [refresh])

  const login = async (identifier: string, password: string) => {
    const r = await post<{ access_token: string; user: User }>('/auth/login', { identifier, password })
    tokenStore.set(r.access_token)
    setUser(r.user)
    return r.user
  }

  const register = async (role: string, data: Record<string, unknown>) => {
    const r = await post<{ access_token: string; user: User }>(`/auth/register/${role}`, data)
    tokenStore.set(r.access_token)
    setUser(r.user)
    return r.user
  }

  const logout = () => {
    tokenStore.clear()
    setUserState(null)
  }

  return <Ctx.Provider value={{ user, loading, login, register, logout, refresh, setUser }}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useAuth outside provider')
  return v
}

export const homeFor = (role: string) =>
  ({ farmer: '/farmer', consumer: '/consumer', agent: '/agent', admin: '/admin' })[role] ?? '/'
