import apiClient from './client'
import type { SourceListResponse } from '@/types/source'

export async function fetchSources(): Promise<SourceListResponse> {
  const response = await apiClient.get<SourceListResponse>('/sources')
  return response.data
}
