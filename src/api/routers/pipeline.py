from fastapi import APIRouter, BackgroundTasks, HTTPException

from src.api.tasks import (
    generate_task_id,
    is_step_running,
    set_task_status,
)
from src.schemas.pipeline import PipelineStatus, RunStepResponse, StepStatus
from src.services.pipeline_service import (
    PIPELINE_STEPS,
    get_pipeline_status,
    get_step_logs,
    run_step,
)

router = APIRouter(prefix="/api/v1/pipeline", tags=["pipeline"])


def _execute_step_background(step_name: str, task_id: str) -> None:
    """Background task: execute pipeline step with its own session."""
    from src.db.session import get_db_session

    gen = get_db_session()
    session = next(gen)
    try:
        result = run_step(step_name, session)
        set_task_status(
            task_id,
            status=result.status,
            result=result.model_dump(),
        )
    except Exception as exc:
        set_task_status(task_id, status="failed", error=str(exc))
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


@router.post("/{step}/run", response_model=RunStepResponse)
def trigger_step(
    step: str,
    background_tasks: BackgroundTasks,
) -> RunStepResponse:
    """Trigger a pipeline step execution in the background."""
    if step not in PIPELINE_STEPS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown step: {step}. Must be one of {PIPELINE_STEPS}",
        )

    running, existing_task_id = is_step_running(step)
    if running and existing_task_id:
        return RunStepResponse(task_id=existing_task_id, status="already_running")

    task_id = generate_task_id(step)
    set_task_status(task_id, status="running", step=step)
    background_tasks.add_task(_execute_step_background, step, task_id)
    return RunStepResponse(task_id=task_id, status="started")


@router.get("/status", response_model=PipelineStatus)
def pipeline_status() -> PipelineStatus:
    """Get current status of all pipeline steps."""
    return get_pipeline_status()


@router.get("/{step}/logs", response_model=StepStatus)
def step_logs(step: str) -> StepStatus:
    """Get detailed logs for a specific step."""
    if step not in PIPELINE_STEPS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown step: {step}. Must be one of {PIPELINE_STEPS}",
        )
    return get_step_logs(step)
