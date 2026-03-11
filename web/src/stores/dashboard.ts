import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { DashboardData } from '@/types/dashboard'
import { fetchDashboard } from '@/api/dashboard'

export const useDashboardStore = defineStore('dashboard', () => {
  const data = ref<DashboardData | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function loadDashboard() {
    loading.value = true
    error.value = null
    try {
      data.value = await fetchDashboard()
    } catch (e: unknown) {
      const message = e instanceof Error ? e.message : 'Failed to load dashboard data'
      error.value = message
    } finally {
      loading.value = false
    }
  }

  return { data, loading, error, loadDashboard }
})
