import { useCallback, useEffect, useRef, useState } from 'react'
import { api, wsUrl } from './api'

/** Load data from the API with loading/error state and a reload function. */
export function useApi<T>(path: string | null, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(!!path)
  const seq = useRef(0)
  const loadedPath = useRef<string | null>(null)
  const load = useCallback(async () => {
    if (!path) return
    const n = ++seq.current
    // spinner only for the first load of a path; later reloads refresh in place (forms keep their state)
    if (loadedPath.current !== path) setLoading(true)
    setError(null)
    try {
      const d = await api<T>(path)
      if (n === seq.current) {
        setData(d)
        loadedPath.current = path
      }
    } catch (e) {
      if (n === seq.current) setError((e as Error).message)
    } finally {
      if (n === seq.current) setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps])
  useEffect(() => {
    load()
  }, [load])
  return { data, error, loading, reload: load, setData }
}

export type GeoState = { lat: number; lng: number; accuracy?: number } | null

/** One-shot GPS read. Only called after the user taps a button that explains why location is needed. */
export function requestPosition(): Promise<{ lat: number; lng: number; accuracy: number }> {
  return new Promise((resolve, reject) => {
    if (!('geolocation' in navigator)) return reject(new Error('Location is not supported on this device. Please pick on the map.'))
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy }),
      (err) =>
        reject(new Error(err.code === err.PERMISSION_DENIED
          ? 'Location permission was denied. You can enter your address and pick the point on the map instead.'
          : 'Could not get your location (GPS unavailable). Please pick on the map instead.')),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 },
    )
  })
}

/** Subscribe to a server WebSocket channel with auto-reconnect and keep-alive. */
export function useSocket(path: string | null, onMessage: (msg: Record<string, unknown>) => void) {
  const handler = useRef(onMessage)
  handler.current = onMessage
  const [connected, setConnected] = useState(false)
  useEffect(() => {
    if (!path) return
    let ws: WebSocket | null = null
    let closed = false
    let retry: number | undefined
    let ping: number | undefined
    const connect = () => {
      ws = new WebSocket(wsUrl(path))
      ws.onopen = () => {
        setConnected(true)
        ping = window.setInterval(() => ws?.readyState === 1 && ws.send('ping'), 25000)
      }
      ws.onmessage = (e) => {
        try {
          handler.current(JSON.parse(e.data))
        } catch {
          /* ignore malformed */
        }
      }
      ws.onclose = (e) => {
        setConnected(false)
        window.clearInterval(ping)
        if (!closed && e.code !== 4401 && e.code !== 4403) retry = window.setTimeout(connect, 4000)
      }
    }
    connect()
    return () => {
      closed = true
      window.clearTimeout(retry)
      window.clearInterval(ping)
      ws?.close()
    }
  }, [path])
  return connected
}
