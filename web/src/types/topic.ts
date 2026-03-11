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

export interface TraceEvent {
  id: number
  entity_type: string
  entity_id: number
  from_status: string | null
  to_status: string
  timestamp: string
  metadata: Record<string, unknown>
}

export interface TraceRawContentItem {
  id: number
  source_name: string
  source_type: string
  title: string
  url: string
  fetched_at: string
  status: string
  events: TraceEvent[]
}

export interface TraceStage {
  stage: string // "fetch" | "dedup" | "cluster" | "score" | "classify" | "material"
  timestamp: string | null
  summary: Record<string, unknown>
  events: TraceEvent[]
}

export interface TraceMaterialItem {
  id: number
  platform: string
  status: string
  created_at: string
  events: TraceEvent[]
}

export interface TopicTrace {
  topic_id: number
  consensus_score: number
  classification: string
  status: string
  created_at: string
  raw_contents: TraceRawContentItem[]
  stages: TraceStage[]
  materials: TraceMaterialItem[]
}

export interface RawContentTrace {
  id: number
  title: string
  url: string
  status: string
  source_name: string
  source_type: string
  fetched_at: string
  events: TraceEvent[]
  topic_id: number | null
  topic_title: string | null
  dedup_canonical_id: number | null
}
