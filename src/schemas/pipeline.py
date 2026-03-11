from pydantic import BaseModel


class StepResult(BaseModel):
    """Single pipeline step execution result."""

    step_name: str
    status: str  # "completed" | "failed"
    processed: int = 0
    skipped: int = 0
    failed: int = 0
    created: int = 0
    error_message: str | None = None
    duration_seconds: float = 0.0
    details: dict | None = None  # step-specific extra info (e.g. top5 for score)


class StepStatus(BaseModel):
    """Status of a single pipeline step from task store."""

    step_name: str
    status: str  # "running" | "completed" | "failed" | "idle"
    task_id: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    result: StepResult | None = None
    error: str | None = None


class PipelineStatus(BaseModel):
    """All pipeline steps status overview."""

    steps: list[StepStatus]


class RunStepResponse(BaseModel):
    """Response for POST /pipeline/{step}/run."""

    task_id: str
    status: str  # "started" | "already_running"
