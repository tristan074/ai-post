import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import type { PipelineStatus, StepStatus } from '@/types/pipeline'
import { fetchPipelineStatus, runStep as apiRunStep, fetchStepLogs } from '@/api/pipeline'

const POLL_INTERVAL = 3000 // 3 seconds

export const usePipelineStore = defineStore('pipeline', () => {
  const pipelineStatus = ref<PipelineStatus | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const expandedLogs = ref<Record<string, StepStatus | null>>({})

  let pollTimer: ReturnType<typeof setInterval> | null = null

  // Check if any step is running
  const hasRunningStep = computed(() => {
    if (!pipelineStatus.value) return false
    return pipelineStatus.value.steps.some((s) => s.status === 'running')
  })

  // Check if all steps are completed
  const allCompleted = computed(() => {
    if (!pipelineStatus.value) return false
    return pipelineStatus.value.steps.every((s) => s.status === 'completed')
  })

  async function loadStatus() {
    loading.value = true
    error.value = null
    try {
      pipelineStatus.value = await fetchPipelineStatus()
      // Auto-start polling if any step is running
      if (hasRunningStep.value) {
        startPolling()
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load pipeline status'
    } finally {
      loading.value = false
    }
  }

  async function triggerStep(stepName: string) {
    error.value = null
    try {
      await apiRunStep(stepName)
      // Immediately refresh status and start polling
      await loadStatusSilent()
      startPolling()
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : `Failed to trigger step: ${stepName}`
    }
  }

  async function loadStatusSilent() {
    // Refresh without setting loading flag (for polling)
    try {
      pipelineStatus.value = await fetchPipelineStatus()
      // Stop polling if no step is running
      if (!hasRunningStep.value) {
        stopPolling()
      }
    } catch (e: unknown) {
      // Polling errors don't set error state to avoid flickering
      console.error('[Pipeline Poll Error]', e)
    }
  }

  async function loadStepLogs(stepName: string) {
    try {
      const logs = await fetchStepLogs(stepName)
      expandedLogs.value[stepName] = logs
    } catch (e: unknown) {
      console.error(`[Pipeline Logs Error] ${stepName}`, e)
      expandedLogs.value[stepName] = null
    }
  }

  function startPolling() {
    if (pollTimer) return // Already polling
    pollTimer = setInterval(() => {
      loadStatusSilent()
    }, POLL_INTERVAL)
  }

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  return {
    pipelineStatus,
    loading,
    error,
    expandedLogs,
    hasRunningStep,
    allCompleted,
    loadStatus,
    triggerStep,
    loadStepLogs,
    startPolling,
    stopPolling,
  }
})
