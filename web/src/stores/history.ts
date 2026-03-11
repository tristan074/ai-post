import { ref, reactive } from 'vue'
import { defineStore } from 'pinia'
import type {
  TopicListItem,
  TopicDetail,
  TopicFilters,
  TopicTrace,
  RawContentTrace,
} from '@/types/topic'
import { fetchTopics, fetchTopicDetail, fetchTopicTrace, fetchRawContentTrace } from '@/api/topics'

export const useHistoryStore = defineStore('history', () => {
  const topics = ref<TopicListItem[]>([])
  const total = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Filter state — history uses created_at desc by default
  const filters = reactive<TopicFilters>({
    classification: null,
    status: null,
    date_from: null,
    date_to: null,
    sort_by: 'created_at',
    sort_order: 'desc',
    page: 1,
    page_size: 20,
  })

  // Cache for expanded row details: topic_id -> TopicDetail
  const detailCache = ref<Record<number, TopicDetail>>({})
  const detailLoading = ref<Record<number, boolean>>({})

  // Trace data for detail page
  const traceData = ref<TopicTrace | null>(null)
  const traceLoading = ref(false)
  const traceError = ref<string | null>(null)

  // Raw content trace cache: raw_content_id -> RawContentTrace
  const rcTraceCache = ref<Record<number, RawContentTrace>>({})
  const rcTraceLoading = ref<Record<number, boolean>>({})

  async function loadTopics() {
    loading.value = true
    error.value = null
    try {
      const response = await fetchTopics(filters)
      topics.value = response.data
      total.value = response.total
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load history'
    } finally {
      loading.value = false
    }
  }

  async function loadTopicDetail(topicId: number) {
    if (detailCache.value[topicId]) return
    detailLoading.value[topicId] = true
    try {
      const detail = await fetchTopicDetail(topicId)
      detailCache.value[topicId] = detail
    } catch (e: unknown) {
      console.error(`[History Detail Error] ${topicId}`, e)
    } finally {
      detailLoading.value[topicId] = false
    }
  }

  async function loadTopicTrace(topicId: number) {
    traceLoading.value = true
    traceError.value = null
    traceData.value = null
    try {
      traceData.value = await fetchTopicTrace(topicId)
    } catch (e: unknown) {
      traceError.value = e instanceof Error ? e.message : 'Failed to load trace'
    } finally {
      traceLoading.value = false
    }
  }

  async function loadRawContentTrace(rawContentId: number) {
    if (rcTraceCache.value[rawContentId]) return
    rcTraceLoading.value[rawContentId] = true
    try {
      const trace = await fetchRawContentTrace(rawContentId)
      rcTraceCache.value[rawContentId] = trace
    } catch (e: unknown) {
      console.error(`[RC Trace Error] ${rawContentId}`, e)
    } finally {
      rcTraceLoading.value[rawContentId] = false
    }
  }

  function updateFilters(newFilters: Partial<TopicFilters>) {
    Object.assign(filters, newFilters)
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

  function resetTrace() {
    traceData.value = null
    traceError.value = null
    rcTraceCache.value = {}
  }

  return {
    topics,
    total,
    loading,
    error,
    filters,
    detailCache,
    detailLoading,
    traceData,
    traceLoading,
    traceError,
    rcTraceCache,
    rcTraceLoading,
    loadTopics,
    loadTopicDetail,
    loadTopicTrace,
    loadRawContentTrace,
    updateFilters,
    changePage,
    resetTrace,
  }
})
