import apiClient from './client'
import type { PipelineStatus, RunStepResponse, StepStatus } from '@/types/pipeline'

export async function fetchPipelineStatus(): Promise<PipelineStatus> {
  const response = await apiClient.get<PipelineStatus>('/pipeline/status')
  return response.data
}

export async function runStep(step: string): Promise<RunStepResponse> {
  const response = await apiClient.post<RunStepResponse>(`/pipeline/${step}/run`)
  return response.data
}

export async function fetchStepLogs(step: string): Promise<StepStatus> {
  const response = await apiClient.get<StepStatus>(`/pipeline/${step}/logs`)
  return response.data
}
