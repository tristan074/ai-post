import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { SourceListItem } from '@/types/source'
import { fetchSources } from '@/api/sources'

export const useSourcesStore = defineStore('sources', () => {
  const sources = ref<SourceListItem[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function loadSources() {
    loading.value = true
    error.value = null
    try {
      const response = await fetchSources()
      sources.value = response.data
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load sources'
    } finally {
      loading.value = false
    }
  }

  return { sources, loading, error, loadSources }
})
