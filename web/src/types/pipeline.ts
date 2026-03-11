export interface StepResult {
  step_name: string
  status: string // "completed" | "failed"
  processed: number
  skipped: number
  failed: number
  created: number
  error_message: string | null
  duration_seconds: number
  details: Record<string, unknown> | null
}

export interface StepStatus {
  step_name: string
  status: string // "running" | "completed" | "failed" | "idle"
  task_id: string | null
  started_at: string | null
  finished_at: string | null
  result: StepResult | null
  error: string | null
}

export interface PipelineStatus {
  steps: StepStatus[]
}

export interface RunStepResponse {
  task_id: string
  status: string // "started" | "already_running"
}
