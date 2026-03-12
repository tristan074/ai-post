export interface CostGroupItem {
  name: string
  calls: number
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  total_cost: number
  cost_percentage: number
}

export interface CostReport {
  date_from: string
  date_to: string
  total_calls: number
  total_prompt_tokens: number
  total_completion_tokens: number
  total_cost: number
  group_by: string | null
  groups: CostGroupItem[]
}
