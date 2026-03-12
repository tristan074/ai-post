export interface SettingItem {
  key: string
  value: string | null // JSON encoded string
  category: string
  updated_at: string
  description: string | null
}

export interface SettingsResponse {
  data: SettingItem[]
}

export interface SettingUpdate {
  key: string
  value: string // JSON encoded string
}
