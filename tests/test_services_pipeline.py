from dataclasses import dataclass, field
from unittest.mock import MagicMock, patch

import pytest

from src.schemas.pipeline import StepResult
from src.services.pipeline_service import (
    PIPELINE_STEPS,
    _convert_result,
    get_pipeline_status,
    get_step_logs,
    run_step,
)

# --- Fake Result dataclasses mirroring pipeline modules ---


@dataclass
class FakeFetchResult:
    total_sources: int = 3
    success_sources: int = 2
    failed_sources: int = 1
    new_items: int = 10
    skipped_items: int = 5
    errors: list[str] = field(default_factory=list)


@dataclass
class FakeDedupResult:
    total_candidates: int = 50
    url_duplicates: int = 5
    title_duplicates: int = 3
    deduplicated_count: int = 8
    kept_count: int = 42
    errors: list[str] = field(default_factory=list)


@dataclass
class FakeClusterResult:
    candidate_count: int = 40
    topic_count: int = 10
    updated_count: int = 35
    event_count: int = 5
    error_count: int = 1
    errors: list[str] = field(default_factory=list)


@dataclass
class FakeScoreResult:
    scored_count: int = 20
    skipped_count: int = 5
    top5: list[dict] = field(default_factory=list)
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


@dataclass
class FakeSummarizeResult:
    summarized_count: int = 15
    skipped_count: int = 3
    error_count: int = 1
    errors: list[str] = field(default_factory=list)


@dataclass
class FakeClassifyResult:
    classified_count: int = 12
    hot_count: int = 4
    warm_count: int = 8
    skipped_count: int = 2
    error_count: int = 0
    errors: list[str] = field(default_factory=list)


# --- Tests: run_step ---


def test_run_step_unknown_raises() -> None:
    session = MagicMock()
    with pytest.raises(ValueError, match="Unknown step"):
        run_step("unknown_step", session)


@patch("src.services.pipeline_service._dispatch_step")
def test_run_step_dedup_success(mock_dispatch: MagicMock) -> None:
    mock_dispatch.return_value = FakeDedupResult()
    session = MagicMock()

    result = run_step("dedup", session)

    assert isinstance(result, StepResult)
    assert result.step_name == "dedup"
    assert result.status == "completed"
    assert result.processed == 50
    assert result.created == 42
    session.commit.assert_called_once()
    session.rollback.assert_not_called()


@patch("src.services.pipeline_service._dispatch_step")
def test_run_step_fetch_rss_success(mock_dispatch: MagicMock) -> None:
    mock_dispatch.return_value = FakeFetchResult()
    session = MagicMock()

    result = run_step("fetch_rss", session)

    assert result.step_name == "fetch_rss"
    assert result.status == "completed"
    assert result.processed == 3
    assert result.created == 10
    assert result.failed == 1


@patch("src.services.pipeline_service._dispatch_step")
def test_run_step_exception_returns_failed(mock_dispatch: MagicMock) -> None:
    mock_dispatch.side_effect = RuntimeError("DB connection lost")
    session = MagicMock()

    result = run_step("dedup", session)

    assert result.status == "failed"
    assert result.error_message == "DB connection lost"
    session.rollback.assert_called_once()
    session.commit.assert_not_called()


@patch("src.services.pipeline_service._dispatch_step")
def test_run_step_has_duration(mock_dispatch: MagicMock) -> None:
    mock_dispatch.return_value = FakeDedupResult()
    session = MagicMock()

    result = run_step("dedup", session)

    assert result.duration_seconds >= 0.0


# --- Tests: _convert_result ---


def test_convert_fetch_rss() -> None:
    raw = FakeFetchResult(errors=["timeout on source 3"])
    result = _convert_result("fetch_rss", raw, 1.0)
    assert result.status == "completed"
    assert result.processed == 3
    assert result.created == 10
    assert result.error_message == "timeout on source 3"
    assert result.details["success_sources"] == 2


def test_convert_fetch_hn() -> None:
    raw = FakeFetchResult()
    result = _convert_result("fetch_hn", raw, 0.5)
    assert result.step_name == "fetch_hn"
    assert result.status == "completed"


def test_convert_dedup() -> None:
    raw = FakeDedupResult()
    result = _convert_result("dedup", raw, 1.0)
    assert result.processed == 50
    assert result.skipped == 8
    assert result.created == 42
    assert result.details["url_duplicates"] == 5


def test_convert_cluster() -> None:
    raw = FakeClusterResult()
    result = _convert_result("cluster", raw, 1.0)
    assert result.processed == 40
    assert result.skipped == 5  # 40 - 35
    assert result.created == 10
    assert result.failed == 1
    assert result.details["event_count"] == 5


def test_convert_score() -> None:
    raw = FakeScoreResult(top5=[{"id": 1}])
    result = _convert_result("score", raw, 1.0)
    assert result.processed == 25  # 20 + 5
    assert result.skipped == 5
    assert result.created == 20
    assert result.details["top5"] == [{"id": 1}]


def test_convert_summarize() -> None:
    raw = FakeSummarizeResult()
    result = _convert_result("summarize", raw, 1.0)
    assert result.processed == 18  # 15 + 3
    assert result.created == 15
    assert result.failed == 1


def test_convert_classify() -> None:
    raw = FakeClassifyResult()
    result = _convert_result("classify", raw, 1.0)
    assert result.processed == 14  # 12 + 2
    assert result.created == 12
    assert result.details["hot_count"] == 4
    assert result.details["warm_count"] == 8


def test_convert_unknown_raises() -> None:
    with pytest.raises(ValueError, match="Unknown step"):
        _convert_result("bad", object(), 1.0)


def test_convert_errors_joined() -> None:
    raw = FakeFetchResult(errors=["err1", "err2"])
    result = _convert_result("fetch_rss", raw, 1.0)
    assert result.error_message == "err1; err2"


def test_convert_no_errors_none() -> None:
    raw = FakeFetchResult(errors=[])
    result = _convert_result("fetch_rss", raw, 1.0)
    assert result.error_message is None


# --- Tests: get_pipeline_status ---


@patch("src.api.tasks.get_all_step_statuses")
def test_get_pipeline_status_all_idle(mock_statuses: MagicMock) -> None:
    mock_statuses.return_value = {}
    status = get_pipeline_status()
    assert len(status.steps) == 7
    for step in status.steps:
        assert step.status == "idle"


@patch("src.api.tasks.get_all_step_statuses")
def test_get_pipeline_status_with_completed(mock_statuses: MagicMock) -> None:
    mock_statuses.return_value = {
        "dedup": {
            "status": "completed",
            "task_id": "dedup_123",
            "started_at": "2026-03-12T10:00:00",
            "finished_at": "2026-03-12T10:00:05",
            "result": {
                "step_name": "dedup",
                "status": "completed",
                "processed": 50,
                "skipped": 8,
                "failed": 0,
                "created": 42,
                "duration_seconds": 1.5,
            },
            "error": None,
        }
    }
    status = get_pipeline_status()
    assert len(status.steps) == 7

    dedup_step = next(s for s in status.steps if s.step_name == "dedup")
    assert dedup_step.status == "completed"
    assert dedup_step.result is not None
    assert dedup_step.result.processed == 50

    idle_step = next(s for s in status.steps if s.step_name == "fetch_rss")
    assert idle_step.status == "idle"


# --- Tests: get_step_logs ---


def test_get_step_logs_unknown_raises() -> None:
    with pytest.raises(ValueError, match="Unknown step"):
        get_step_logs("bad_step")


@patch("src.api.tasks.get_all_step_statuses")
def test_get_step_logs_idle(mock_statuses: MagicMock) -> None:
    mock_statuses.return_value = {}
    status = get_step_logs("dedup")
    assert status.step_name == "dedup"
    assert status.status == "idle"


@patch("src.api.tasks.get_all_step_statuses")
def test_get_step_logs_with_data(mock_statuses: MagicMock) -> None:
    mock_statuses.return_value = {
        "dedup": {
            "status": "completed",
            "task_id": "dedup_123",
            "started_at": "2026-03-12T10:00:00",
            "finished_at": "2026-03-12T10:00:05",
            "result": {
                "step_name": "dedup",
                "status": "completed",
                "processed": 50,
            },
            "error": None,
        }
    }
    status = get_step_logs("dedup")
    assert status.status == "completed"
    assert status.task_id == "dedup_123"
    assert status.result is not None
    assert status.result.processed == 50


# --- Tests: PIPELINE_STEPS ---


def test_pipeline_steps_count() -> None:
    assert len(PIPELINE_STEPS) == 7
    assert "fetch_rss" in PIPELINE_STEPS
    assert "classify" in PIPELINE_STEPS
