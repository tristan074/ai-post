from datetime import UTC, datetime

# In-memory task status store
# Structure: {task_id: {"status": "running"|"completed"|"failed", "step": str,
#   "started_at": str, "finished_at": str|None, "result": dict|None, "error": str|None}}
_task_store: dict[str, dict] = {}


def generate_task_id(step: str) -> str:
    """Generate a task ID based on step name and timestamp."""
    ts = datetime.now(tz=UTC).strftime("%Y%m%d%H%M%S%f")
    return f"{step}_{ts}"


def get_task_status(task_id: str) -> dict | None:
    """Get status of a specific task."""
    return _task_store.get(task_id)


def set_task_status(
    task_id: str,
    status: str,
    *,
    step: str | None = None,
    result: dict | None = None,
    error: str | None = None,
) -> None:
    """Update task status."""
    now = datetime.now(tz=UTC).isoformat()

    if task_id not in _task_store:
        _task_store[task_id] = {
            "status": status,
            "step": step or "",
            "started_at": now,
            "finished_at": None,
            "result": None,
            "error": None,
        }
    else:
        _task_store[task_id]["status"] = status

    if step is not None:
        _task_store[task_id]["step"] = step
    if result is not None:
        _task_store[task_id]["result"] = result
    if error is not None:
        _task_store[task_id]["error"] = error
    if status in ("completed", "failed"):
        _task_store[task_id]["finished_at"] = now


def is_step_running(step: str) -> tuple[bool, str | None]:
    """Check if a step is currently running. Returns (is_running, task_id)."""
    for task_id, info in _task_store.items():
        if info["step"] == step and info["status"] == "running":
            return True, task_id
    return False, None


def get_all_step_statuses() -> dict[str, dict]:
    """Get latest status for all steps.

    Returns a dict keyed by step name with the most recent task info for each step.
    """
    latest: dict[str, dict] = {}
    for task_id, info in _task_store.items():
        step = info["step"]
        if step not in latest or info["started_at"] > latest[step]["started_at"]:
            latest[step] = {**info, "task_id": task_id}
    return latest
