import apiClient from './client'
import type { SettingsResponse, SettingUpdate } from '@/types/setting'

export async function fetchSettings(category?: string): Promise<SettingsResponse> {
  const params = category ? { category } : {}
  const response = await apiClient.get<SettingsResponse>('/settings', { params })
  return response.data
}

export async function updateSettings(updates: SettingUpdate[]): Promise<SettingsResponse> {
  const response = await apiClient.put<SettingsResponse>('/settings', updates)
  return response.data
}
