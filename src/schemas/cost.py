from datetime import datetime

from pydantic import BaseModel


class CostGroupItem(BaseModel):
    """Single group item in cost report (by call_type or provider)."""

    name: str  # call_type or provider name
    calls: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    total_cost: float
    cost_percentage: float  # percentage of total cost


class CostReport(BaseModel):
    """Cost report response with summary and optional group breakdown."""

    date_from: datetime
    date_to: datetime
    total_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost: float
    group_by: str | None  # "call_type" | "provider" | None
    groups: list[CostGroupItem]
