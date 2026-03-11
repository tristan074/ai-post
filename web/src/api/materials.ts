import apiClient from './client'
import type {
  MaterialTaskResponse,
  GenerateMaterialRequest,
  MaterialDetail,
  MaterialUpdate,
} from '@/types/material'

export async function generateMaterials(topicIds: number[]): Promise<MaterialTaskResponse> {
  const body: GenerateMaterialRequest = { topic_ids: topicIds }
  const response = await apiClient.post<MaterialTaskResponse>('/materials/generate', body)
  return response.data
}

export async function fetchMaterialDetail(materialId: number): Promise<MaterialDetail> {
  const response = await apiClient.get<MaterialDetail>(`/materials/${materialId}`)
  return response.data
}

export async function triggerSeoTitles(materialId: number): Promise<MaterialTaskResponse> {
  const response = await apiClient.post<MaterialTaskResponse>(
    `/materials/${materialId}/seo-titles`,
  )
  return response.data
}

export async function triggerExtractImages(materialId: number): Promise<MaterialTaskResponse> {
  const response = await apiClient.post<MaterialTaskResponse>(
    `/materials/${materialId}/extract-images`,
  )
  return response.data
}

export async function triggerDensityCheck(materialId: number): Promise<MaterialTaskResponse> {
  const response = await apiClient.post<MaterialTaskResponse>(
    `/materials/${materialId}/density-check`,
  )
  return response.data
}

export async function updateMaterial(
  materialId: number,
  updates: MaterialUpdate,
): Promise<MaterialDetail> {
  const response = await apiClient.patch<MaterialDetail>(
    `/materials/${materialId}`,
    updates,
  )
  return response.data
}
