# Story 2.1: Pipeline Service 提取与管道执行 API

Status: done

## Story

As a 开发者（Tristan），
I want 将现有管道操作封装为 service 层并提供 API 端点，
So that Web 和 CLI 共用同一套管道执行逻辑。

## Acceptance Criteria

**AC-1: Pipeline Service 模块**
**Given** 现有 CLI 通过 `src/pipeline/` 和 `src/sources/` 中的函数执行管道步骤
**When** 创建 `src/services/pipeline_service.py`
**Then** 提供 `run_step(step_name, db_session)` 函数执行指定管道步骤，返回 StepResult

**AC-2: 支持的步骤名**
**Given** Pipeline Service 已创建
**When** 调用 `run_step(step_name, db_session)`
**Then** 支持的步骤名包括：fetch_rss, fetch_hn, dedup, cluster, score, summarize, classify

**AC-3: Service 函数调用现有模块**
**Given** Pipeline Service 已创建
**When** `run_step()` 执行时
**Then** 内部调用现有 `src/sources/` 和 `src/pipeline/` 模块的核心函数，将 db_session 传递给底层函数，不自行创建 session

**AC-4: Service 函数返回 dict 或 Pydantic schema**
**Given** Pipeline Service 已创建
**When** `run_step()` 执行完毕
**Then** 返回 StepResult（Pydantic schema），包含 step_name、status（completed/failed）、统计信息（processed、skipped、failed、created）、error_message、duration_seconds

**AC-5: get_pipeline_status 函数**
**Given** Pipeline Service 已创建
**When** 调用 `get_pipeline_status()`
**Then** 返回各步骤最近执行状态（从 `src/api/tasks.py` 的 `get_all_step_statuses()` 获取），封装为 PipelineStatus schema

**AC-6: get_step_logs 函数**
**Given** Pipeline Service 已创建
**When** 调用 `get_step_logs(step_name)`
**Then** 返回指定步骤最近一次执行的详细结果信息（从 task_store 中获取 result 字段）

**AC-7: Pipeline Pydantic Schema**
**Given** API 需要定义请求/响应格式
**When** 查看 `src/schemas/pipeline.py`
**Then** 定义 StepResult、StepStatus、PipelineStatus schema

**AC-8: Pipeline Router — 触发执行**
**Given** Pipeline Service 和 Schema 已创建
**When** 发送 `POST /api/v1/pipeline/{step}/run`
**Then** 通过 FastAPI BackgroundTasks 后台执行步骤，立即返回 `{ task_id, status: "started" }`

**AC-9: Pipeline Router — 防重复执行**
**Given** 某步骤正在后台执行
**When** 再次发送 `POST /api/v1/pipeline/{step}/run`
**Then** 返回 `{ task_id, status: "already_running" }`（不重复触发）

**AC-10: Pipeline Router — 获取状态**
**Given** Pipeline Router 已创建
**When** 发送 `GET /api/v1/pipeline/status`
**Then** 返回各步骤最新执行状态

**AC-11: Pipeline Router — 获取步骤日志**
**Given** Pipeline Router 已创建
**When** 发送 `GET /api/v1/pipeline/{step}/logs`
**Then** 返回指定步骤最近一次执行的详细结果信息

**AC-12: tasks.py 集成**
**Given** `src/api/tasks.py` 已有后台任务状态管理骨架
**When** 后台任务执行时
**Then** 通过 `set_task_status()` 更新执行状态（running → completed/failed），result 字段存放 StepResult 序列化后的 dict

**AC-13: CLI 兼容性**
**Given** 现有 CLI 命令正常运行
**When** 完成所有修改后
**Then** 现有 CLI 命令（make fetch-rss, make dedup 等）功能不受影响

## Tasks / Subtasks

### Task 1: 创建 Pipeline Pydantic Schema [AC-7] [x]

1.1. 创建 `src/schemas/pipeline.py`：
  ```python
  from datetime import datetime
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
  ```

**测试：** 编写 `tests/test_schemas_pipeline.py`：
- 测试 StepResult 序列化/反序列化
- 测试 PipelineStatus 包含 steps 列表
- 测试 RunStepResponse 字段验证

### Task 2: 创建 Pipeline Service [AC-1, AC-2, AC-3, AC-4, AC-5, AC-6] [x]

2.1. 创建 `src/services/pipeline_service.py`：

**核心函数 `run_step(step_name, db_session)` 实现：**

step_name 到现有函数的映射关系（这是本 Story 的核心封装逻辑）：

| step_name | 调用函数 | 来源模块 | 传参方式 |
|-----------|---------|---------|---------|
| `fetch_rss` | `fetch_rss_sources(session=db_session)` | `src.sources.rss_fetcher` | session 参数 |
| `fetch_hn` | `fetch_hn_sources(session=db_session)` | `src.sources.hn_fetcher` | session 参数 |
| `dedup` | `deduplicate_raw_contents(session=db_session)` | `src.pipeline.dedup` | session 参数 |
| `cluster` | `cluster_raw_contents(session=db_session)` | `src.pipeline.clustering` | session 参数 |
| `score` | `score_topics(session=db_session)` | `src.pipeline.scoring` | session 参数 |
| `summarize` | `summarize_topics(session=db_session)` | `src.pipeline.summarizer` | session 参数 |
| `classify` | `classify_topics(session=db_session)` | `src.pipeline.classifier` | session 参数 |

**关键注意事项：**
- 所有现有管道函数都支持 `session` 参数（传入时不自行创建 session，不自行 commit）
- 传入 session 后，事务控制由调用方负责（service 层需在调用后 `session.commit()`）
- 每个函数返回各自的 Result dataclass（DedupResult、ClusterResult、ScoreResult、SummarizeResult、ClassifyResult、FetchResult），需将其转换为统一的 StepResult

```python
import time
from loguru import logger
from sqlalchemy.orm import Session

from src.schemas.pipeline import StepResult

# Step name to handler function mapping
PIPELINE_STEPS = [
    "fetch_rss", "fetch_hn", "dedup", "cluster", "score", "summarize", "classify"
]


def run_step(step_name: str, db_session: Session) -> StepResult:
    """Execute a single pipeline step and return unified result.

    Args:
        step_name: One of PIPELINE_STEPS.
        db_session: SQLAlchemy session (caller manages transaction).
    """
    if step_name not in PIPELINE_STEPS:
        raise ValueError(f"Unknown step: {step_name}. Must be one of {PIPELINE_STEPS}")

    start = time.monotonic()
    try:
        result = _dispatch_step(step_name, db_session)
        db_session.commit()
        duration = time.monotonic() - start
        step_result = _convert_result(step_name, result, duration)
        logger.info("步骤执行成功: step={}, duration={:.1f}s", step_name, duration)
        return step_result
    except Exception as exc:
        db_session.rollback()
        duration = time.monotonic() - start
        logger.error("步骤执行失败: step={}, error={}", step_name, exc)
        return StepResult(
            step_name=step_name,
            status="failed",
            error_message=str(exc),
            duration_seconds=round(duration, 2),
        )


def _dispatch_step(step_name: str, db_session: Session):
    """Dispatch to the appropriate pipeline/source function."""
    if step_name == "fetch_rss":
        from src.sources.rss_fetcher import fetch_rss_sources
        return fetch_rss_sources(session=db_session)
    elif step_name == "fetch_hn":
        from src.sources.hn_fetcher import fetch_hn_sources
        return fetch_hn_sources(session=db_session)
    elif step_name == "dedup":
        from src.pipeline.dedup import deduplicate_raw_contents
        return deduplicate_raw_contents(session=db_session)
    elif step_name == "cluster":
        from src.pipeline.clustering import cluster_raw_contents
        return cluster_raw_contents(session=db_session)
    elif step_name == "score":
        from src.pipeline.scoring import score_topics
        return score_topics(session=db_session)
    elif step_name == "summarize":
        from src.pipeline.summarizer import summarize_topics
        return summarize_topics(session=db_session)
    elif step_name == "classify":
        from src.pipeline.classifier import classify_topics
        return classify_topics(session=db_session)
    else:
        raise ValueError(f"Unknown step: {step_name}")


def _convert_result(step_name: str, raw_result, duration: float) -> StepResult:
    """Convert step-specific Result dataclass to unified StepResult."""
    # ... 见 Task 2.2 详细转换逻辑
```

2.2. `_convert_result` 各步骤转换逻辑：

```python
def _convert_result(step_name: str, raw_result, duration: float) -> StepResult:
    """Convert step-specific Result dataclass to unified StepResult."""
    if step_name in ("fetch_rss", "fetch_hn"):
        # raw_result: FetchResult
        # Fields: total_sources, success_sources, failed_sources, new_items, skipped_items, errors
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.total_sources,
            skipped=raw_result.skipped_items,
            failed=raw_result.failed_sources,
            created=raw_result.new_items,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "success_sources": raw_result.success_sources,
                "total_sources": raw_result.total_sources,
            },
        )
    elif step_name == "dedup":
        # raw_result: DedupResult
        # Fields: total_candidates, url_duplicates, title_duplicates, deduplicated_count, kept_count, errors
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.total_candidates,
            skipped=raw_result.deduplicated_count,
            failed=0,
            created=raw_result.kept_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "url_duplicates": raw_result.url_duplicates,
                "title_duplicates": raw_result.title_duplicates,
            },
        )
    elif step_name == "cluster":
        # raw_result: ClusterResult
        # Fields: candidate_count, topic_count, updated_count, event_count, error_count, errors
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.candidate_count,
            skipped=raw_result.candidate_count - raw_result.updated_count,
            failed=raw_result.error_count,
            created=raw_result.topic_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "updated_count": raw_result.updated_count,
                "event_count": raw_result.event_count,
            },
        )
    elif step_name == "score":
        # raw_result: ScoreResult
        # Fields: scored_count, skipped_count, top5, error_count, errors
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.scored_count + raw_result.skipped_count,
            skipped=raw_result.skipped_count,
            failed=raw_result.error_count,
            created=raw_result.scored_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={"top5": raw_result.top5},
        )
    elif step_name == "summarize":
        # raw_result: SummarizeResult
        # Fields: summarized_count, skipped_count, error_count, errors
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.summarized_count + raw_result.skipped_count,
            skipped=raw_result.skipped_count,
            failed=raw_result.error_count,
            created=raw_result.summarized_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
        )
    elif step_name == "classify":
        # raw_result: ClassifyResult
        # Fields: classified_count, hot_count, warm_count, skipped_count, error_count, errors
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.classified_count + raw_result.skipped_count,
            skipped=raw_result.skipped_count,
            failed=raw_result.error_count,
            created=raw_result.classified_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "hot_count": raw_result.hot_count,
                "warm_count": raw_result.warm_count,
            },
        )
    else:
        raise ValueError(f"Unknown step: {step_name}")
```

2.3. `get_pipeline_status()` 函数：

```python
def get_pipeline_status() -> PipelineStatus:
    """Get current status of all pipeline steps from in-memory task store."""
    from src.api.tasks import get_all_step_statuses
    from src.schemas.pipeline import PipelineStatus, StepStatus, StepResult

    step_statuses = get_all_step_statuses()
    steps = []
    for step_name in PIPELINE_STEPS:
        if step_name in step_statuses:
            info = step_statuses[step_name]
            # Reconstruct StepResult from stored dict if available
            result = None
            if info.get("result"):
                try:
                    result = StepResult(**info["result"])
                except Exception:
                    pass
            steps.append(StepStatus(
                step_name=step_name,
                status=info["status"],
                task_id=info.get("task_id"),
                started_at=info.get("started_at"),
                finished_at=info.get("finished_at"),
                result=result,
                error=info.get("error"),
            ))
        else:
            steps.append(StepStatus(step_name=step_name, status="idle"))
    return PipelineStatus(steps=steps)
```

2.4. `get_step_logs(step_name)` 函数：

```python
def get_step_logs(step_name: str) -> StepStatus:
    """Get detailed logs/result for a specific step's latest execution."""
    if step_name not in PIPELINE_STEPS:
        raise ValueError(f"Unknown step: {step_name}. Must be one of {PIPELINE_STEPS}")

    from src.api.tasks import get_all_step_statuses
    from src.schemas.pipeline import StepStatus, StepResult

    step_statuses = get_all_step_statuses()
    if step_name in step_statuses:
        info = step_statuses[step_name]
        result = None
        if info.get("result"):
            try:
                result = StepResult(**info["result"])
            except Exception:
                pass
        return StepStatus(
            step_name=step_name,
            status=info["status"],
            task_id=info.get("task_id"),
            started_at=info.get("started_at"),
            finished_at=info.get("finished_at"),
            result=result,
            error=info.get("error"),
        )
    return StepStatus(step_name=step_name, status="idle")
```

**测试：** 编写 `tests/test_services_pipeline.py`：
- 测试 `run_step("dedup", session)` 调用 `deduplicate_raw_contents` 并返回 StepResult（mock 底层函数）
- 测试 `run_step("fetch_rss", session)` 调用 `fetch_rss_sources` 并返回 StepResult（mock 底层函数）
- 测试 `run_step("unknown_step", session)` 抛出 ValueError
- 测试 `_convert_result` 对每种 Result dataclass 的转换正确性
- 测试 `get_pipeline_status()` 返回包含 7 个步骤的 PipelineStatus
- 测试 `get_step_logs("dedup")` 从 task_store 返回正确数据
- 测试异常情况：底层函数抛出异常时 `run_step` 返回 status="failed" 的 StepResult

### Task 3: 创建 Pipeline Router [AC-8, AC-9, AC-10, AC-11, AC-12] [x]

3.1. 创建 `src/api/routers/pipeline.py`：

```python
from fastapi import APIRouter, BackgroundTasks, HTTPException

from src.api.deps import DbSession
from src.api.tasks import (
    generate_task_id,
    get_task_status,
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
        raise HTTPException(status_code=400, detail=f"Unknown step: {step}. Must be one of {PIPELINE_STEPS}")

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
        raise HTTPException(status_code=400, detail=f"Unknown step: {step}. Must be one of {PIPELINE_STEPS}")
    return get_step_logs(step)
```

**关键设计决策：**
- `POST /{step}/run` 不注入 DbSession —— 后台任务需要自己的 session（请求结束后 FastAPI 的 Depends session 会关闭）
- `_execute_step_background` 在后台任务内部通过 `src.db.session.get_db_session()` 获取独立 session
- 使用 `is_step_running()` 检查防止重复触发
- task_id 通过 `generate_task_id()` 生成，包含 step 名和时间戳

3.2. 在 `src/api/main.py` 中注册 pipeline router：
  ```python
  from src.api.routers.pipeline import router as pipeline_router

  app.include_router(pipeline_router)
  ```

**测试：** 编写 `tests/test_api_pipeline.py`：
- 使用 FastAPI TestClient
- 测试 `POST /api/v1/pipeline/dedup/run` 返回 200 + `{ task_id, status: "started" }`
- 测试 `POST /api/v1/pipeline/invalid_step/run` 返回 400
- 测试 `GET /api/v1/pipeline/status` 返回 200 + 包含 7 个 steps 的 PipelineStatus
- 测试 `GET /api/v1/pipeline/dedup/logs` 返回 200 + StepStatus
- 测试 `GET /api/v1/pipeline/invalid_step/logs` 返回 400
- 测试重复触发同一步骤返回 `already_running`（先 mock `is_step_running` 返回 True）
- 注意：后台任务测试中 mock `_execute_step_background` 避免实际执行管道逻辑

### Task 4: 注册 Router 并端到端验证 [AC-8, AC-10, AC-13] [x]

4.1. 确认 `src/api/main.py` 已包含 pipeline router（Task 3.2 完成）

4.2. CLI 兼容性验证：
  - `uv run python -c "from src.sources.rss_fetcher import fetch_rss_sources; print('OK')"`
  - `uv run python -c "from src.pipeline.dedup import deduplicate_raw_contents; print('OK')"`
  - `uv run python -c "from src.services.pipeline_service import run_step, PIPELINE_STEPS; print('OK', PIPELINE_STEPS)"`
  - `make lint` 通过
  - `make test` 通过

4.3. API 端到端验证（手动）：
  - 启动 `make dev-api`
  - 访问 `http://localhost:8000/docs` 确认 pipeline 端点出现在 OpenAPI 文档
  - `GET /api/v1/pipeline/status` 返回 7 个 idle 步骤
  - `GET /api/v1/pipeline/dedup/logs` 返回 idle 状态

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/pipeline.py` 只做 HTTP 参数解析、触发后台任务、调用 service 获取状态。不含业务逻辑
2. **Service 层边界：** `src/services/pipeline_service.py` 封装管道执行编排。接收 db_session 参数（`run_step`），或从 task_store 读取状态（`get_pipeline_status`/`get_step_logs`）。返回 Pydantic schema，不返回 SQLAlchemy model
3. **全链路 snake_case：** API JSON 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **依赖注入模式：** 后台任务使用独立 session（不通过 FastAPI Depends），因为 Depends session 在请求结束后关闭

### 现有管道代码结构（必须理解）

**核心函数签名一览：**

| 函数 | 模块 | 签名 | 返回类型 |
|------|------|------|---------|
| `fetch_rss_sources` | `src.sources.rss_fetcher` | `(session=None, source_ids=None, yaml_path=None) -> FetchResult` | FetchResult(total_sources, success_sources, failed_sources, new_items, skipped_items, errors) |
| `fetch_hn_sources` | `src.sources.hn_fetcher` | `(session=None, source_ids=None, yaml_path=None) -> FetchResult` | FetchResult(同上) |
| `deduplicate_raw_contents` | `src.pipeline.dedup` | `(session=None, threshold=None, source_ids=None) -> DedupResult` | DedupResult(total_candidates, url_duplicates, title_duplicates, deduplicated_count, kept_count, errors) |
| `cluster_raw_contents` | `src.pipeline.clustering` | `(session=None, min_cluster_size=2, source_ids=None) -> ClusterResult` | ClusterResult(candidate_count, topic_count, updated_count, event_count, error_count, errors) |
| `score_topics` | `src.pipeline.scoring` | `(session=None, top_n=5) -> ScoreResult` | ScoreResult(scored_count, skipped_count, top5, error_count, errors) |
| `summarize_topics` | `src.pipeline.summarizer` | `(session=None, force=False, top_n=None) -> SummarizeResult` | SummarizeResult(summarized_count, skipped_count, error_count, errors) |
| `classify_topics` | `src.pipeline.classifier` | `(session=None, force=False) -> ClassifyResult` | ClassifyResult(classified_count, hot_count, warm_count, skipped_count, error_count, errors) |

**Session 管理模式（所有函数统一）：**
- `session=None` 时函数自行创建 session，自行 commit/rollback/close
- `session=<传入值>` 时函数不 commit/rollback/close，由调用方控制事务
- 因此 service 层传入 session 后，必须在调用成功后手动 `session.commit()`

**CLI 入口不改动：**
- 现有 CLI（Makefile 的 make dedup 等）直接调用各模块的 `main()` 函数
- 本 Story 不修改 CLI 入口，保持现有工作方式
- Epic 定义中提到"渐进式迁移至少一个步骤"——本 Story 先建立 service 层，CLI 迁移可后续进行

### API tasks.py 接口（已有骨架）

`src/api/tasks.py` 提供以下接口（Story 1.1 已创建）：

```python
# 已有函数签名
def generate_task_id(step: str) -> str
def get_task_status(task_id: str) -> dict | None
def set_task_status(task_id: str, status: str, *, step: str | None = None,
                    result: dict | None = None, error: str | None = None) -> None
def is_step_running(step: str) -> tuple[bool, str | None]
def get_all_step_statuses() -> dict[str, dict]
```

**使用方式：**
- Router 触发时：`generate_task_id(step)` 生成 ID → `set_task_status(task_id, "running", step=step)` 标记开始
- 后台任务完成时：`set_task_status(task_id, "completed", result=step_result.model_dump())` 存储结果
- 后台任务失败时：`set_task_status(task_id, "failed", error=str(exc))` 存储错误
- 查询状态：`get_all_step_statuses()` 获取所有步骤最新状态
- 防重复：`is_step_running(step)` 检查是否有 running 状态的同名步骤

### 后台任务 Session 管理要点

Router 的 `trigger_step()` 不注入 DbSession，因为后台任务需要自己的独立 session：

```
请求进入 → trigger_step() → 创建 task_id → set_task_status("running")
                           → background_tasks.add_task(...)
                           → 返回 {"task_id": ..., "status": "started"}
请求结束 → FastAPI Depends session 关闭

后台任务执行 → _execute_step_background()
             → 通过 src.db.session.get_db_session() 获取新 session
             → run_step(step_name, session) 执行管道逻辑
             → set_task_status("completed", result=...) 更新状态
             → session 在 finally 中关闭
```

注意使用 `src.db.session.get_db_session()`（不是 `src.api.deps.get_db_session`），因为后者是 FastAPI Depends 包装。

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0（BackgroundTasks）
- SQLAlchemy 2.0 风格（已有）
- Pydantic v2（BaseModel, model_dump）

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_schemas_pipeline.py` — schema 序列化验证
  - `tests/test_services_pipeline.py` — service 层单元测试（mock 底层管道函数）
  - `tests/test_api_pipeline.py` — API 端点集成测试（FastAPI TestClient）
- Service 层测试 **必须 mock 底层管道函数**（不实际调用 LLM 或网络请求）
- API 层测试 mock service 或 mock 底层函数，使用 FastAPI TestClient
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

### Project Structure Notes

本 Story 创建的文件对齐架构文档中的项目结构：

```
src/
├── services/
│   ├── __init__.py                # 已存在
│   ├── dashboard_service.py       # 已存在（Story 1.3）
│   └── pipeline_service.py        # 新增：管道执行编排
├── schemas/
│   ├── dashboard.py               # 已存在（Story 1.3）
│   └── pipeline.py                # 新增：StepResult, StepStatus, PipelineStatus, RunStepResponse
├── api/
│   ├── main.py                    # 修改：注册 pipeline router
│   ├── tasks.py                   # 已存在（不修改，已满足需求）
│   └── routers/
│       ├── dashboard.py           # 已存在（Story 1.3）
│       └── pipeline.py            # 新增：POST /{step}/run, GET /status, GET /{step}/logs

tests/
├── test_schemas_pipeline.py       # 新增
├── test_services_pipeline.py      # 新增
├── test_api_pipeline.py           # 新增
```

修改的现有文件：
- `src/api/main.py` — 添加 pipeline router 注册

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 2 > Story 2.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1（Service 层策略）、Decision 2（异步任务管理）、Decision 3（API 设计约定）、Decision 5（项目结构）
- PRD：`_bmad-output/planning-artifacts/prd.md` — FR1-FR5（管道执行与控制）、NFR1（CLI 兼容性）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- Story 1.1：`_bmad-output/implementation-artifacts/1-1-fastapi-app-entry-and-infrastructure.md` — 后端基础设施模式、tasks.py 接口
- Story 1.3：`_bmad-output/implementation-artifacts/1-3-dashboard-homepage.md` — Service + Router + Schema 模式参照
- 现有代码参考：
  - `src/api/main.py` — FastAPI app 入口
  - `src/api/deps.py` — 依赖注入模式（DbSession）
  - `src/api/tasks.py` — 后台任务状态管理（generate_task_id、set_task_status、is_step_running、get_all_step_statuses）
  - `src/sources/rss_fetcher.py` — fetch_rss_sources() 函数签名和 FetchResult
  - `src/sources/hn_fetcher.py` — fetch_hn_sources() 函数签名
  - `src/pipeline/dedup.py` — deduplicate_raw_contents() 函数签名和 DedupResult
  - `src/pipeline/clustering.py` — cluster_raw_contents() 函数签名和 ClusterResult
  - `src/pipeline/scoring.py` — score_topics() 函数签名和 ScoreResult
  - `src/pipeline/summarizer.py` — summarize_topics() 函数签名和 SummarizeResult
  - `src/pipeline/classifier.py` — classify_topics() 函数签名和 ClassifyResult
  - `src/services/dashboard_service.py` — Service 层模式参照
  - `src/schemas/dashboard.py` — Schema 定义模式参照
  - `src/api/routers/dashboard.py` — Router 模式参照

## Dev Agent Record

### 新增文件
- `src/schemas/pipeline.py` — StepResult, StepStatus, PipelineStatus, RunStepResponse
- `src/services/pipeline_service.py` — run_step, get_pipeline_status, get_step_logs
- `src/api/routers/pipeline.py` — POST /{step}/run, GET /status, GET /{step}/logs
- `tests/test_schemas_pipeline.py` — 10 tests
- `tests/test_services_pipeline.py` — 21 tests
- `tests/test_api_pipeline.py` — 8 tests

### 修改文件
- `src/api/main.py` — 注册 pipeline_router

### 实现说明
- 严格按 spec 实现，service 层封装现有管道函数，router 层只做参数解析和后台任务调度
- 后台任务通过 `src.db.session.get_db_session()` 获取独立 session，避免请求结束后 session 关闭
- `_convert_result` 将各步骤特定的 Result dataclass 转换为统一的 StepResult
- 测试中 mock 底层管道函数，不实际调用 LLM 或网络请求
- CLI 兼容性验证通过，现有 import 路径不受影响

## Code Review Record

### AC 逐项检查
- [x] AC-1: `src/services/pipeline_service.py` 提供 `run_step(step_name, db_session)` 返回 StepResult
- [x] AC-2: 支持 fetch_rss, fetch_hn, dedup, cluster, score, summarize, classify
- [x] AC-3: 内部调用现有模块核心函数，传递 db_session
- [x] AC-4: 返回 StepResult（Pydantic schema），含 step_name, status, 统计信息, error_message, duration_seconds
- [x] AC-5: `get_pipeline_status()` 从 task_store 获取状态，封装为 PipelineStatus
- [x] AC-6: `get_step_logs(step_name)` 返回指定步骤最近执行详情
- [x] AC-7: `src/schemas/pipeline.py` 定义 StepResult, StepStatus, PipelineStatus, RunStepResponse
- [x] AC-8: `POST /api/v1/pipeline/{step}/run` 后台执行，立即返回 task_id + status
- [x] AC-9: 重复触发返回 already_running
- [x] AC-10: `GET /api/v1/pipeline/status` 返回各步骤状态
- [x] AC-11: `GET /api/v1/pipeline/{step}/logs` 返回步骤详情
- [x] AC-12: 后台任务通过 `set_task_status()` 更新状态，result 存 StepResult 序列化 dict
- [x] AC-13: CLI 兼容性不受影响

### 代码质量
- [x] Router 不含业务逻辑
- [x] Service 函数返回 Pydantic schema，不返回 SQLAlchemy model
- [x] 后台任务使用独立 db session
- [x] 代码注释使用英文
- [x] 全链路 snake_case
- [x] 39 个新测试全部通过
- [x] 无 lint 错误（新文件）
