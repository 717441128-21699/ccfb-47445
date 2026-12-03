import { ref, computed } from 'vue'
import type { Catalog } from './types'
import { api } from './api'

// 菜品目录全站只拉一次
const catalog = ref<Catalog | null>(null)
const loading = ref(false)
const loadError = ref<string | null>(null)
let inflight: Promise<void> | null = null

export function useCatalog() {
  async function load() {
    if (catalog.value) return
    if (inflight) return inflight
    loading.value = true
    inflight = api
      .catalog()
      .then((c) => {
        catalog.value = c
      })
      .catch((e: unknown) => {
        loadError.value = e instanceof Error ? e.message : String(e)
      })
      .finally(() => {
        loading.value = false
        inflight = null
      })
    return inflight
  }

  const dishById = computed(() => {
    const map = new Map<string, Catalog['dishes'][number]>()
    for (const d of catalog.value?.dishes ?? []) map.set(d.id, d)
    return map
  })

  return { catalog, loading, loadError, load, dishById }
}
