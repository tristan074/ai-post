import { ref } from 'vue'
import { defineStore } from 'pinia'
import type { CostReport } from '@/types/cost'
import { fetchCostReport } from '@/api/costs'

export const useCostsStore = defineStore('costs', () => {
  const report = ref<CostReport | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const groupBy = ref<string>('call_type')
  const dateRange = ref<[string, string] | null>(null) // [date_from, date_to] ISO strings

  async function loadReport() {
    loading.value = true
    error.value = null
    try {
      const params: Record<string, string> = { group_by: groupBy.value }
      if (dateRange.value) {
        params.date_from = dateRange.value[0]
        params.date_to = dateRange.value[1]
      }
      report.value = await fetchCostReport(params)
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load cost report'
    } finally {
      loading.value = false
    }
  }

  function setGroupBy(value: string) {
    groupBy.value = value
    loadReport()
  }

  function setDateRange(range: [string, string] | null) {
    dateRange.value = range
    loadReport()
  }

  return { report, loading, error, groupBy, dateRange, loadReport, setGroupBy, setDateRange }
})
