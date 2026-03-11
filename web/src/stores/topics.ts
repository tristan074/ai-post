import { ref, reactive } from 'vue'
import { defineStore } from 'pinia'
import type { TopicListItem, TopicDetail, TopicFilters } from '@/types/topic'
import { fetchTopics, fetchTopicDetail } from '@/api/topics'
import { generateMaterials } from '@/api/materials'

export const useTopicsStore = defineStore('topics', () => {
  const topics = ref<TopicListItem[]>([])
  const total = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Filter state with defaults
  const filters = reactive<TopicFilters>({
    classification: null,
    status: null,
    date_from: null,
    date_to: null,
    sort_by: 'consensus_score',
    sort_order: 'desc',
    page: 1,
    page_size: 20,
  })

  // Cache for expanded row details: topic_id -> TopicDetail
  const detailCache = ref<Record<number, TopicDetail>>({})
  const detailLoading = ref<Record<number, boolean>>({})

  // Batch operation state
  const selectedRowKeys = ref<number[]>([])
  const generating = ref(false)

  async function loadTopics() {
    loading.value = true
    error.value = null
    try {
      const response = await fetchTopics(filters)
      topics.value = response.data
      total.value = response.total
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load topics'
    } finally {
      loading.value = false
    }
  }

  async function loadTopicDetail(topicId: number) {
    // Skip if already cached
    if (detailCache.value[topicId]) return
    detailLoading.value[topicId] = true
    try {
      const detail = await fetchTopicDetail(topicId)
      detailCache.value[topicId] = detail
    } catch (e: unknown) {
      console.error(`[Topics Detail Error] ${topicId}`, e)
    } finally {
      detailLoading.value[topicId] = false
    }
  }

  function updateFilters(newFilters: Partial<TopicFilters>) {
    Object.assign(filters, newFilters)
    // Reset to page 1 when filters change (except page itself)
    if (!('page' in newFilters)) {
      filters.page = 1
    }
    loadTopics()
  }

  function changePage(page: number, pageSize: number) {
    filters.page = page
    filters.page_size = pageSize
    loadTopics()
  }

  function setSelectedRowKeys(keys: number[]) {
    selectedRowKeys.value = keys
  }

  function clearSelection() {
    selectedRowKeys.value = []
  }

  async function triggerGenerateMaterials(topicIds: number[]): Promise<boolean> {
    generating.value = true
    try {
      const result = await generateMaterials(topicIds)
      if (result.status === 'already_running') {
        // Not an error, but inform the user
        return false
      }
      return true
    } catch (e: unknown) {
      // Error already handled by API interceptor (message.error)
      return false
    } finally {
      generating.value = false
    }
  }

  return {
    topics,
    total,
    loading,
    error,
    filters,
    detailCache,
    detailLoading,
    selectedRowKeys,
    generating,
    loadTopics,
    loadTopicDetail,
    updateFilters,
    changePage,
    setSelectedRowKeys,
    clearSelection,
    triggerGenerateMaterials,
  }
})
