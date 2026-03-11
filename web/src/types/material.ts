export interface GenerateMaterialRequest {
  topic_ids: number[]
}

export interface MaterialTaskResponse {
  task_id: string
  status: string // "started" | "already_running"
  topic_count: number | null
}
