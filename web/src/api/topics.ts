import apiClient from './client'
import type { TopicListResponse, TopicDetail, TopicFilters, TopicTrace, RawContentTrace } from '@/types/topic'

export async function fetchTopics(filters: Partial<TopicFilters>): Promise<TopicListResponse> {
  const params: Record<string, string | number> = {}
  if (filters.page) params.page = filters.page
  if (filters.page_size) params.page_size = filters.page_size
  if (filters.classification) params.classification = filters.classification
  if (filters.status) params.status = filters.status
  if (filters.sort_by) params.sort_by = filters.sort_by
  if (filters.sort_order) params.sort_order = filters.sort_order
  if (filters.date_from) params.date_from = filters.date_from
  if (filters.date_to) params.date_to = filters.date_to

  const response = await apiClient.get<TopicListResponse>('/topics', { params })
  return response.data
}

export async function fetchTopicDetail(topicId: number): Promise<TopicDetail> {
  const response = await apiClient.get<TopicDetail>(`/topics/${topicId}`)
  return response.data
}

export async function fetchTopicTrace(topicId: number): Promise<TopicTrace> {
  const response = await apiClient.get<TopicTrace>(`/topics/${topicId}/trace`)
  return response.data
}

export async function fetchRawContentTrace(rawContentId: number): Promise<RawContentTrace> {
  const response = await apiClient.get<RawContentTrace>(`/raw-contents/${rawContentId}/trace`)
  return response.data
}
