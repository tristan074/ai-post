export interface GenerateMaterialRequest {
  topic_ids: number[]
}

export interface MaterialTaskResponse {
  task_id: string
  status: string // "started" | "already_running"
  topic_count: number | null
}

export interface MaterialTopicInfo {
  id: number
  consensus_score: number
  classification: string
  source_count: number
  summary_zh: string | null
}

export interface MaterialImage {
  original_url: string
  local_path: string
  filename: string
}

export interface MaterialUpdate {
  content_translated?: string | null
  seo_titles?: string[] | null
  personal_comment?: string | null
}

export interface MaterialDetail {
  id: number
  topic_id: number
  platform: string
  content_translated: string | null
  seo_titles: string[] | null
  images: MaterialImage[] | null
  ai_density_score: number | null
  personal_comment: string | null
  wave_number: number
  status: string
  created_at: string
  updated_at: string
  topic: MaterialTopicInfo | null
}
