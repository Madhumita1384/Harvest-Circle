// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, errorMessage, newIdempotencyKey, tokenStore } from '../lib/api'
import { istToUtcIso, qty, rupee, timeOnly, windowText } from '../lib/format'

describe('format helpers', () => {
  it('formats rupees in Indian style', () => {
    expect(rupee(125000)).toBe('₹1,25,000')
    expect(rupee(null)).toBe('—')
    expect(rupee(22.456, 1)).toBe('₹22.5')
  })
  it('formats quantities with units', () => {
    expect(qty(5, 'kg')).toBe('5 kg')
    expect(qty(2.5, 'dozen')).toBe('2.5 dozen')
  })
  it('converts IST local date/time to UTC for the API', () => {
    expect(istToUtcIso('2026-12-02', '18:00')).toBe('2026-12-02T12:30:00.000Z')
    expect(istToUtcIso('2026-12-02', '03:00')).toBe('2026-12-01T21:30:00.000Z')
  })
  it('renders delivery windows', () => {
    expect(timeOnly('18:00:00')).toMatch(/6:00\s?pm/i)
    expect(windowText(null, '18:00:00')).toMatch(/before 6:00\s?pm/i)
  })
})

describe('API client', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    tokenStore.clear()
  })

  it('turns FastAPI validation errors into readable messages', () => {
    const body = { detail: [{ loc: ['body', 'quantity'], msg: 'Input should be greater than 0' }] }
    expect(errorMessage(body, 422)).toBe('quantity: Input should be greater than 0')
    expect(errorMessage({ detail: 'Not enough stock' }, 409)).toBe('Not enough stock')
    expect(errorMessage(null, 0)).toMatch(/Network error/)
  })

  it('sends the bearer token and JSON body', async () => {
    tokenStore.set('tok123')
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }))
    const r = await api<{ ok: boolean }>('/offers', { method: 'POST', body: { a: 1 } })
    expect(r.ok).toBe(true)
    const [url, init] = spy.mock.calls[0]
    expect(url).toBe('/api/offers')
    expect((init!.headers as Record<string, string>).Authorization).toBe('Bearer tok123')
    expect(init!.body).toBe('{"a":1}')
  })

  it('raises ApiError with status and clears the token on 401', async () => {
    tokenStore.set('expired')
    const events: string[] = []
    window.addEventListener('hc:logout', () => events.push('logout'))
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ detail: 'Invalid or expired token' }), { status: 401 }))
    await expect(api('/auth/me')).rejects.toBeInstanceOf(ApiError)
    expect(tokenStore.get()).toBeNull()
    expect(events).toEqual(['logout'])
  })

  it('reports network failures without throwing raw TypeErrors', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    await expect(api('/listings')).rejects.toMatchObject({ status: 0 })
  })

  it('creates unique idempotency keys for order submissions', () => {
    const a = newIdempotencyKey()
    const b = newIdempotencyKey()
    expect(a).not.toBe(b)
    expect(a).toMatch(/^[0-9a-f-]{36}$/)
  })
})
