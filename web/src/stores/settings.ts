import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import type { SettingItem, SettingUpdate } from '@/types/setting'
import { fetchSettings, updateSettings } from '@/api/settings'

export const useSettingsStore = defineStore('settings', () => {
  const allSettings = ref<SettingItem[]>([])
  const loading = ref(false)
  const saving = ref(false)
  const error = ref<string | null>(null)
  const pendingUpdates = ref<Map<string, string>>(new Map()) // key -> new JSON value

  // Computed: settings grouped by category
  const llmSettings = computed(() => allSettings.value.filter((s) => s.category === 'llm'))
  const pricingSettings = computed(() =>
    allSettings.value.filter((s) => s.category === 'pricing'),
  )
  const apiKeySettings = computed(() =>
    allSettings.value.filter((s) => s.category === 'api_keys'),
  )

  // Computed: whether there are pending changes
  const hasChanges = computed(() => pendingUpdates.value.size > 0)

  // Computed: default model value (parsed from JSON)
  const defaultModel = computed(() => {
    const item = llmSettings.value.find((s) => s.key === 'llm.default_model')
    if (!item?.value) return null
    try {
      return JSON.parse(item.value) as string
    } catch {
      return null
    }
  })

  // Computed: fallback chain (parsed from JSON)
  const fallbackChain = computed(() => {
    const item = llmSettings.value.find((s) => s.key === 'llm.fallback_chain')
    if (!item?.value) return []
    try {
      return JSON.parse(item.value) as string[]
    } catch {
      return []
    }
  })

  // Computed: model names from pricing keys (strip "pricing." prefix)
  const modelNames = computed(() => pricingSettings.value.map((s) => s.key.replace('pricing.', '')))

  async function loadSettings() {
    loading.value = true
    error.value = null
    try {
      const res = await fetchSettings()
      allSettings.value = res.data
      pendingUpdates.value = new Map()
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load settings'
    } finally {
      loading.value = false
    }
  }

  function setPendingUpdate(key: string, jsonValue: string) {
    pendingUpdates.value = new Map(pendingUpdates.value)
    pendingUpdates.value.set(key, jsonValue)
  }

  function clearPendingUpdate(key: string) {
    const next = new Map(pendingUpdates.value)
    next.delete(key)
    pendingUpdates.value = next
  }

  async function saveSettings() {
    if (!hasChanges.value) return
    saving.value = true
    error.value = null
    try {
      const updates: SettingUpdate[] = Array.from(pendingUpdates.value.entries()).map(
        ([key, value]) => ({ key, value }),
      )
      await updateSettings(updates)
      // Reload all settings to get fresh data (including re-masked api keys)
      await loadSettings()
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to save settings'
    } finally {
      saving.value = false
    }
  }

  return {
    allSettings,
    loading,
    saving,
    error,
    pendingUpdates,
    hasChanges,
    llmSettings,
    pricingSettings,
    apiKeySettings,
    defaultModel,
    fallbackChain,
    modelNames,
    loadSettings,
    saveSettings,
    setPendingUpdate,
    clearPendingUpdate,
  }
})
