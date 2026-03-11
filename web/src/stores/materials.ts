import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import type { MaterialDetail } from '@/types/material'
import type { TopicDetail } from '@/types/topic'
import {
  fetchMaterialDetail,
  generateMaterials,
  triggerSeoTitles,
  triggerExtractImages,
  triggerDensityCheck,
  updateMaterial,
} from '@/api/materials'
import { message } from 'ant-design-vue'
import { fetchTopicDetail } from '@/api/topics'

const POLL_INTERVAL = 3000 // 3 seconds

export const useMaterialsStore = defineStore('materials', () => {
  const materialDetail = ref<MaterialDetail | null>(null)
  const topicDetail = ref<TopicDetail | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Per-step task tracking: step_name -> { task_id, status }
  const stepTasks = ref<Record<string, { task_id: string; status: string }>>({})

  // Editing state
  const isEditing = ref(false)
  const editingContent = ref<string | null>(null)
  const editingTitles = ref<string[] | null>(null)
  const saving = ref(false)

  // Track unsaved changes
  const hasUnsavedChanges = computed(() => {
    if (!isEditing.value || !materialDetail.value) return false
    const contentChanged = editingContent.value !== materialDetail.value.content_translated
    const titlesChanged =
      JSON.stringify(editingTitles.value) !== JSON.stringify(materialDetail.value.seo_titles)
    return contentChanged || titlesChanged
  })

  let pollTimer: ReturnType<typeof setInterval> | null = null

  // Check if any step is running
  const hasRunningStep = computed(() => {
    return Object.values(stepTasks.value).some((t) => t.status === 'running')
  })

  async function loadMaterialDetail(materialId: number) {
    loading.value = true
    error.value = null
    try {
      materialDetail.value = await fetchMaterialDetail(materialId)
      // Also load full topic detail for sidebar
      if (materialDetail.value?.topic_id) {
        await loadTopicDetail(materialDetail.value.topic_id)
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load material detail'
    } finally {
      loading.value = false
    }
  }

  async function loadTopicDetail(topicId: number) {
    try {
      topicDetail.value = await fetchTopicDetail(topicId)
    } catch (e: unknown) {
      console.error(`[Material Store] Failed to load topic detail: ${topicId}`, e)
    }
  }

  async function refreshMaterialDetail() {
    // Silent refresh without loading flag (for polling)
    if (!materialDetail.value) return
    try {
      materialDetail.value = await fetchMaterialDetail(materialDetail.value.id)
    } catch (e: unknown) {
      console.error('[Material Store] Refresh error', e)
    }
  }

  async function triggerTranslate() {
    if (!materialDetail.value) return
    const stepName = 'translate'
    try {
      const result = await generateMaterials([materialDetail.value.topic_id])
      stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
      startPolling()
    } catch (_e: unknown) {
      // Error handled by interceptor
    }
  }

  async function triggerSeoTitlesAction() {
    if (!materialDetail.value) return
    const stepName = 'seo_titles'
    try {
      const result = await triggerSeoTitles(materialDetail.value.id)
      stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
      startPolling()
    } catch (_e: unknown) {
      // Error handled by interceptor
    }
  }

  async function triggerExtractImagesAction() {
    if (!materialDetail.value) return
    const stepName = 'extract_images'
    try {
      const result = await triggerExtractImages(materialDetail.value.id)
      stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
      startPolling()
    } catch (_e: unknown) {
      // Error handled by interceptor
    }
  }

  async function triggerDensityCheckAction() {
    if (!materialDetail.value) return
    const stepName = 'density_check'
    try {
      const result = await triggerDensityCheck(materialDetail.value.id)
      stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
      startPolling()
    } catch (_e: unknown) {
      // Error handled by interceptor
    }
  }

  function startPolling() {
    if (pollTimer) return // Already polling
    pollTimer = setInterval(async () => {
      await refreshMaterialDetail()
      checkAndStopPolling()
    }, POLL_INTERVAL)
  }

  function checkAndStopPolling() {
    // Detect completion by checking if previously empty fields now have data
    if (!materialDetail.value) return

    const m = materialDetail.value
    if (stepTasks.value['translate']?.status === 'running' && m.content_translated) {
      stepTasks.value['translate'] = { ...stepTasks.value['translate'], status: 'completed' }
    }
    if (
      stepTasks.value['seo_titles']?.status === 'running' &&
      m.seo_titles &&
      m.seo_titles.length > 0
    ) {
      stepTasks.value['seo_titles'] = { ...stepTasks.value['seo_titles'], status: 'completed' }
    }
    if (
      stepTasks.value['extract_images']?.status === 'running' &&
      m.images &&
      m.images.length > 0
    ) {
      stepTasks.value['extract_images'] = {
        ...stepTasks.value['extract_images'],
        status: 'completed',
      }
    }
    if (stepTasks.value['density_check']?.status === 'running' && m.ai_density_score !== null) {
      stepTasks.value['density_check'] = {
        ...stepTasks.value['density_check'],
        status: 'completed',
      }
    }

    // Stop polling if no step is running anymore
    if (!hasRunningStep.value) {
      stopPolling()
    }
  }

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  function startEditing() {
    if (!materialDetail.value) return
    isEditing.value = true
    // Copy current values as editing draft
    editingContent.value = materialDetail.value.content_translated
    editingTitles.value = materialDetail.value.seo_titles
      ? [...materialDetail.value.seo_titles]
      : null
  }

  function cancelEditing() {
    isEditing.value = false
    editingContent.value = null
    editingTitles.value = null
  }

  function updateEditingTitle(index: number, value: string) {
    if (!editingTitles.value) return
    editingTitles.value[index] = value
  }

  async function saveChanges() {
    if (!materialDetail.value || !hasUnsavedChanges.value) return

    saving.value = true
    try {
      const updates: Record<string, unknown> = {}

      // Only include changed fields
      if (editingContent.value !== materialDetail.value.content_translated) {
        updates.content_translated = editingContent.value
      }
      if (
        JSON.stringify(editingTitles.value) !==
        JSON.stringify(materialDetail.value.seo_titles)
      ) {
        updates.seo_titles = editingTitles.value
      }

      const updated = await updateMaterial(materialDetail.value.id, updates)
      materialDetail.value = updated
      isEditing.value = false
      editingContent.value = null
      editingTitles.value = null
      message.success('保存成功')
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '保存失败'
      message.error(msg)
      // Keep editing state so user can retry
    } finally {
      saving.value = false
    }
  }

  function resetState() {
    materialDetail.value = null
    topicDetail.value = null
    loading.value = false
    error.value = null
    stepTasks.value = {}
    isEditing.value = false
    editingContent.value = null
    editingTitles.value = null
    saving.value = false
    stopPolling()
  }

  return {
    materialDetail,
    topicDetail,
    loading,
    error,
    stepTasks,
    hasRunningStep,
    isEditing,
    editingContent,
    editingTitles,
    saving,
    hasUnsavedChanges,
    loadMaterialDetail,
    refreshMaterialDetail,
    triggerTranslate,
    triggerSeoTitlesAction,
    triggerExtractImagesAction,
    triggerDensityCheckAction,
    startPolling,
    stopPolling,
    startEditing,
    cancelEditing,
    updateEditingTitle,
    saveChanges,
    resetState,
  }
})
