from src.api.tasks import (
    _task_store,
    generate_task_id,
    get_all_step_statuses,
    get_task_status,
    is_step_running,
    set_task_status,
)


def setup_function() -> None:
    """Clear task store before each test."""
    _task_store.clear()


def test_generate_task_id_contains_step_name() -> None:
    tid = generate_task_id("dedup")
    assert tid.startswith("dedup_")


def test_generate_task_id_unique() -> None:
    ids = {generate_task_id("score") for _ in range(100)}
    assert len(ids) == 100


def test_set_and_get_task_status() -> None:
    set_task_status("t1", "running", step="dedup")
    info = get_task_status("t1")
    assert info is not None
    assert info["status"] == "running"
    assert info["step"] == "dedup"
    assert info["started_at"] is not None
    assert info["finished_at"] is None


def test_set_task_status_completed() -> None:
    set_task_status("t1", "running", step="dedup")
    set_task_status("t1", "completed", result={"count": 5})
    info = get_task_status("t1")
    assert info is not None
    assert info["status"] == "completed"
    assert info["finished_at"] is not None
    assert info["result"] == {"count": 5}


def test_set_task_status_failed() -> None:
    set_task_status("t1", "running", step="cluster")
    set_task_status("t1", "failed", error="timeout")
    info = get_task_status("t1")
    assert info is not None
    assert info["status"] == "failed"
    assert info["error"] == "timeout"
    assert info["finished_at"] is not None


def test_get_task_status_nonexistent() -> None:
    assert get_task_status("nonexistent") is None


def test_is_step_running_true() -> None:
    set_task_status("t1", "running", step="dedup")
    running, tid = is_step_running("dedup")
    assert running is True
    assert tid == "t1"


def test_is_step_running_false_when_completed() -> None:
    set_task_status("t1", "running", step="dedup")
    set_task_status("t1", "completed")
    running, tid = is_step_running("dedup")
    assert running is False
    assert tid is None


def test_is_step_running_false_when_no_tasks() -> None:
    running, tid = is_step_running("dedup")
    assert running is False
    assert tid is None


def test_get_all_step_statuses() -> None:
    set_task_status("t1", "completed", step="dedup")
    set_task_status("t2", "running", step="cluster")
    statuses = get_all_step_statuses()
    assert "dedup" in statuses
    assert "cluster" in statuses
    assert statuses["dedup"]["status"] == "completed"
    assert statuses["cluster"]["status"] == "running"


def test_get_all_step_statuses_returns_latest() -> None:
    set_task_status("t1", "completed", step="dedup")
    set_task_status("t2", "running", step="dedup")
    statuses = get_all_step_statuses()
    # t2 started later, should be the latest
    assert statuses["dedup"]["task_id"] == "t2"
