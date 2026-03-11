export interface SourceListItem {
  id: number
  name: string
  source_type: string
  url: string
  enabled: boolean
  success_count: number
  fail_count: number
  last_success_at: string | null
  success_rate: number | null
}

export interface SourceListResponse {
  data: SourceListItem[]
}
