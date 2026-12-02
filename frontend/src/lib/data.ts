import { useEffect, useState } from 'react'
import { api } from './api'
import { useAuth } from './auth'
import type { Address, Crop } from './types'

let cropCache: Promise<Crop[]> | null = null

export function useCrops(): Crop[] {
  const [crops, setCrops] = useState<Crop[]>([])
  useEffect(() => {
    cropCache ??= api<Crop[]>('/crops').catch((e) => {
      cropCache = null
      throw e
    })
    cropCache.then(setCrops).catch(() => {})
  }, [])
  return crops
}

/** The consumer's default saved address (used as the centre for nearby searches). */
export function useHomeLocation(): Address | null {
  const { user } = useAuth()
  const addrs = user?.addresses ?? []
  return addrs.find((a) => a.is_default) ?? addrs[0] ?? null
}
