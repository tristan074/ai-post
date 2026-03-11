export interface PipelineOverview {
  completed_steps: number
  total_steps: number
  last_run_at: string | null
}

export interface TopicStats {
  new_today: number
  pending: number
  materials_generated: number
}

export interface RecentActivity {
  id: number
  entity_type: string
  entity_id: number
  from_status: string | null
  to_status: string
  timestamp: string
}

export interface SourceStatus {
  total_sources: number
  healthy_sources: number
  unhealthy_sources: number
  unhealthy_source_names: string[]
}

export interface DashboardData {
  pipeline_overview: PipelineOverview
  topic_stats: TopicStats
  recent_activities: RecentActivity[]
  source_status: SourceStatus
}
