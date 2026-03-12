import apiClient from './client'
import type { CostReport } from '@/types/cost'

export interface FetchCostReportParams {
  date_from?: string // ISO 8601
  date_to?: string // ISO 8601
  group_by?: string // "call_type" | "provider"
}

export async function fetchCostReport(params: FetchCostReportParams = {}): Promise<CostReport> {
  const response = await apiClient.get<CostReport>('/costs/report', { params })
  return response.data
}
