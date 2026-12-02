// Thin fetch wrapper. The API base is same-origin by default (Vite proxy in dev); set VITE_API_URL in production.
export const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? ''

const TOKEN_KEY = 'hc_token'
export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number
  /** field name → message, for showing validation errors next to the right input */
  fields: Record<string, string>
  constructor(status: number, message: string, fields: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

export function fieldErrors(body: unknown): Record<string, string> {
  const out: Record<string, string> = {}
  if (body && typeof body === 'object' && 'detail' in body && Array.isArray((body as { detail: unknown }).detail)) {
    for (const e of (body as { detail: { loc?: unknown[]; msg?: string }[] }).detail) {
      const field = String((e.loc ?? []).filter((x) => x !== 'body').pop() ?? '')
      if (field && !out[field]) out[field] = (e.msg ?? 'Invalid value').replace('Value error, ', '')
    }
  }
  return out
}

export function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const d = (body as { detail: unknown }).detail
    if (typeof d === 'string') return d
    if (Array.isArray(d)) {
      return d
        .map((e: { loc?: unknown[]; msg?: string }) => {
          const field = (e.loc ?? []).filter((x) => x !== 'body').join('.')
          return field ? `${field}: ${(e.msg ?? '').replace('Value error, ', '')}` : e.msg
        })
        .join('; ')
    }
  }
  if (status === 0) return 'Network error — check your connection and try again.'
  return `Request failed (${status})`
}

export async function api<T = unknown>(path: string, opts: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  let res: Response
  try {
    res = await fetch(`${API_BASE}/api${path}`, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body })
  } catch {
    throw new ApiError(0, errorMessage(null, 0))
  }
  if (res.status === 204) return undefined as T
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) {
    if (res.status === 401 && token) {
      tokenStore.clear()
      window.dispatchEvent(new Event('hc:logout'))
    }
    throw new ApiError(res.status, errorMessage(data, res.status), fieldErrors(data))
  }
  return data as T
}

export const post = <T = unknown>(path: string, body?: unknown) => api<T>(path, { method: 'POST', body: body ?? {} })
export const patch = <T = unknown>(path: string, body: unknown) => api<T>(path, { method: 'PATCH', body })
export const del = (path: string) => api(path, { method: 'DELETE' })

export function wsUrl(path: string): string {
  const token = tokenStore.get() ?? ''
  const base = API_BASE || window.location.origin
  return `${base.replace(/^http/, 'ws')}/api${path}${path.includes('?') ? '&' : '?'}token=${encodeURIComponent(token)}`
}

export function assetUrl(u?: string | null): string | undefined {
  if (!u) return undefined
  return u.startsWith('http') ? u : `${API_BASE}${u}`
}

/** Stable key so a retried submit (double tap, flaky network) never creates a second order. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID()
}
