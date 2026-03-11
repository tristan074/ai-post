export interface TopicRawContent {
  id: number
  source_name: string
  title: string
  url: string
  author: string | null
  published_at: string | null
}

export interface TopicListItem {
  id: number
  title: string
  consensus_score: number
  classification: string // "hot" | "warm" | "unknown"
  source_count: number
  status: string // "scored" | "classified" | "selected" | "processing" | "completed"
  created_at: string
}

export interface TopicListResponse {
  data: TopicListItem[]
  total: number
  page: number
  page_size: number
}

export interface TopicDetail {
  id: number
  consensus_score: number
  classification: string
  source_count: number
  status: string
  summary_zh: string | null
  heat_signals: Record<string, number>
  created_at: string
  updated_at: string
  raw_contents: TopicRawContent[]
}

export interface TopicFilters {
  classification: string | null
  status: string | null
  date_from: string | null
  date_to: string | null
  sort_by: string
  sort_order: string
  page: number
  page_size: number
}
