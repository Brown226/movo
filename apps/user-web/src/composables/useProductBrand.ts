import { ref } from 'vue'
import { getProductCapabilities } from '../api/product'

export const DEFAULT_BRAND_NAME = '华数智能平台'

const brandName = ref(DEFAULT_BRAND_NAME)
let loaded = false
let inflight: Promise<void> | null = null

/** Reactive product brand name, defaulting to the built-in brand until the server answers. */
export function useProductBrand() {
  return brandName
}

/** Fetch the configured product brand once; failures keep the default and retry on the next call. */
export function loadProductBrand(): Promise<void> {
  if (loaded) return Promise.resolve()
  if (inflight) return inflight
  inflight = getProductCapabilities()
    .then((payload) => {
      const next = typeof payload?.brandName === 'string' ? payload.brandName.trim() : ''
      if (next) brandName.value = next
      loaded = true
    })
    .catch(() => {
      // keep the default brand; allow a later mount to retry
    })
    .finally(() => {
      inflight = null
    })
  return inflight
}