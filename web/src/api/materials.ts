import apiClient from './client'
import type { MaterialTaskResponse, GenerateMaterialRequest } from '@/types/material'

export async function generateMaterials(topicIds: number[]): Promise<MaterialTaskResponse> {
  const body: GenerateMaterialRequest = { topic_ids: topicIds }
  const response = await apiClient.post<MaterialTaskResponse>('/materials/generate', body)
  return response.data
}
