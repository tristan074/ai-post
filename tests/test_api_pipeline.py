from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.pipeline import PipelineStatus, StepStatus

client = TestClient(app)


def test_trigger_step_returns_started() -> None:
    with (
        patch("src.api.routers.pipeline.is_step_running", return_value=(False, None)),
        patch("src.api.routers.pipeline.generate_task_id", return_value="dedup_123"),
        patch("src.api.routers.pipeline.set_task_status"),
        patch("src.api.routers.pipeline._execute_step_background"),
    ):
        response = client.post("/api/v1/pipeline/dedup/run")
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "dedup_123"
    assert data["status"] == "started"


def test_trigger_step_invalid_step() -> None:
    response = client.post("/api/v1/pipeline/invalid_step/run")
    assert response.status_code == 400


def test_trigger_step_already_running() -> None:
    with patch(
        "src.api.routers.pipeline.is_step_running", return_value=(True, "dedup_existing")
    ):
        response = client.post("/api/v1/pipeline/dedup/run")
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "dedup_existing"
    assert data["status"] == "already_running"


def test_get_pipeline_status_returns_200() -> None:
    mock_status = PipelineStatus(
        steps=[StepStatus(step_name=s, status="idle") for s in [
            "fetch_rss", "fetch_hn", "dedup", "cluster", "score", "summarize", "classify"
        ]]
    )
    with patch("src.api.routers.pipeline.get_pipeline_status", return_value=mock_status):
        response = client.get("/api/v1/pipeline/status")
    assert response.status_code == 200
    data = response.json()
    assert len(data["steps"]) == 7


def test_get_pipeline_status_snake_case() -> None:
    mock_status = PipelineStatus(
        steps=[StepStatus(step_name="dedup", status="idle")]
    )
    with patch("src.api.routers.pipeline.get_pipeline_status", return_value=mock_status):
        response = client.get("/api/v1/pipeline/status")
    data = response.json()
    assert "step_name" in data["steps"][0]
    assert "task_id" in data["steps"][0]


def test_get_step_logs_returns_200() -> None:
    mock_logs = StepStatus(step_name="dedup", status="idle")
    with patch("src.api.routers.pipeline.get_step_logs", return_value=mock_logs):
        response = client.get("/api/v1/pipeline/dedup/logs")
    assert response.status_code == 200
    data = response.json()
    assert data["step_name"] == "dedup"
    assert data["status"] == "idle"


def test_get_step_logs_invalid_step() -> None:
    response = client.get("/api/v1/pipeline/invalid_step/logs")
    assert response.status_code == 400


def test_trigger_all_valid_steps() -> None:
    """Verify all 7 steps are accepted by the trigger endpoint."""
    valid_steps = ["fetch_rss", "fetch_hn", "dedup", "cluster", "score", "summarize", "classify"]
    for step in valid_steps:
        with (
            patch("src.api.routers.pipeline.is_step_running", return_value=(False, None)),
            patch("src.api.routers.pipeline.generate_task_id", return_value=f"{step}_123"),
            patch("src.api.routers.pipeline.set_task_status"),
            patch("src.api.routers.pipeline._execute_step_background"),
        ):
            response = client.post(f"/api/v1/pipeline/{step}/run")
        assert response.status_code == 200, f"Step {step} should be accepted"
