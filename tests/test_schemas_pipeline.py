from src.schemas.pipeline import (
    PipelineStatus,
    RunStepResponse,
    StepResult,
    StepStatus,
)


def test_step_result_serialization() -> None:
    result = StepResult(
        step_name="dedup",
        status="completed",
        processed=100,
        skipped=10,
        failed=2,
        created=88,
        duration_seconds=1.5,
    )
    data = result.model_dump()
    assert data["step_name"] == "dedup"
    assert data["status"] == "completed"
    assert data["processed"] == 100
    assert data["created"] == 88
    assert data["error_message"] is None
    assert data["details"] is None


def test_step_result_with_details() -> None:
    result = StepResult(
        step_name="score",
        status="completed",
        processed=50,
        details={"top5": [{"id": 1, "score": 9.5}]},
    )
    assert result.details == {"top5": [{"id": 1, "score": 9.5}]}


def test_step_result_with_error() -> None:
    result = StepResult(
        step_name="fetch_rss",
        status="failed",
        error_message="Connection timeout",
    )
    assert result.status == "failed"
    assert result.error_message == "Connection timeout"


def test_step_result_defaults() -> None:
    result = StepResult(step_name="dedup", status="completed")
    assert result.processed == 0
    assert result.skipped == 0
    assert result.failed == 0
    assert result.created == 0
    assert result.duration_seconds == 0.0


def test_step_result_from_dict() -> None:
    data = {
        "step_name": "cluster",
        "status": "completed",
        "processed": 20,
        "skipped": 5,
        "failed": 1,
        "created": 14,
        "duration_seconds": 2.3,
    }
    result = StepResult.model_validate(data)
    assert result.step_name == "cluster"
    assert result.created == 14


def test_step_status_idle() -> None:
    status = StepStatus(step_name="dedup", status="idle")
    assert status.task_id is None
    assert status.result is None


def test_step_status_with_result() -> None:
    result = StepResult(step_name="dedup", status="completed", processed=10)
    status = StepStatus(
        step_name="dedup",
        status="completed",
        task_id="dedup_123",
        result=result,
    )
    assert status.result.processed == 10


def test_pipeline_status_steps_list() -> None:
    steps = [StepStatus(step_name=s, status="idle") for s in ["fetch_rss", "dedup", "cluster"]]
    ps = PipelineStatus(steps=steps)
    assert len(ps.steps) == 3
    data = ps.model_dump()
    assert len(data["steps"]) == 3
    assert data["steps"][0]["step_name"] == "fetch_rss"


def test_run_step_response_started() -> None:
    resp = RunStepResponse(task_id="dedup_20260312", status="started")
    data = resp.model_dump()
    assert data["task_id"] == "dedup_20260312"
    assert data["status"] == "started"


def test_run_step_response_already_running() -> None:
    resp = RunStepResponse(task_id="dedup_20260312", status="already_running")
    assert resp.status == "already_running"
