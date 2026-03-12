# Story 6.3: Cost Service 与成本报告 API

Status: done

## Story

As a 开发者（Tristan），
I want 将成本聚合查询封装为 service 并提供 API，
So that 前端可以展示 LLM 成本汇总和分组明细。

## Acceptance Criteria

**AC-1: Cost Service — get_cost_report 函数**
**Given** 现有数据库中有 llm_usages 表（含 call_type, provider, model, prompt_tokens, completion_tokens, cost, created_at）
**When** 调用 `get_cost_report(db_session, date_from, date_to, group_by)`
**Then** 返回指定时间段内的成本报告数据

**AC-2: 汇总数据**
**Given** get_cost_report 执行查询
**When** 查看返回的汇总部分
**Then** 包含：总成本（total_cost）、总调用次数（total_calls）、总 prompt_tokens、总 completion_tokens

**AC-3: 按 call_type 分组**
**Given** get_cost_report 执行查询，group_by="call_type"
**When** 查看返回的分组数据
**Then** 按环节（如 cluster/summarize/translate/seo_title/density_check）分组返回各环节的成本、调用次数、token 用量、成本占比

**AC-4: 按 provider 分组**
**Given** get_cost_report 执行查询，group_by="provider"
**When** 查看返回的分组数据
**Then** 按提供商分组返回各提供商的成本、调用次数、token 用量、成本占比

**AC-5: Cost Pydantic Schema**
**Given** API 需要定义响应格式
**When** 查看 `src/schemas/cost.py`
**Then** 定义 CostGroupItem、CostReport Pydantic schema

**AC-6: Costs Router — 报告 API**
**Given** Cost Service 和 Schema 已创建
**When** 发送 `GET /api/v1/costs/report?date_from=2026-03-01&date_to=2026-03-12&group_by=call_type`
**Then** 返回成本报告，响应格式包含汇总和分组数据

**AC-7: Router 注册**
**Given** Costs Router 已创建
**When** 启动 FastAPI 应用
**Then** `/api/v1/costs/report` 端点出现在 OpenAPI 文档中

**AC-8: 默认时间范围**
**Given** 不传 date_from 和 date_to 参数
**When** 发送 `GET /api/v1/costs/report`
**Then** 默认查询当月数据（月初到当前）

## Tasks / Subtasks

### Task 1: 创建 Cost Pydantic Schema [AC-5] [x]

1.1. 创建 `src/schemas/cost.py`：

```python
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
```

**测试：** 编写 `tests/test_schemas_cost.py`：
- 测试 CostGroupItem 序列化/反序列化
- 测试 CostReport 完整结构序列化
- 测试 groups 为空列表时的序列化
- 测试 group_by 为 None 时的序列化

### Task 2: 创建 Cost Service [AC-1, AC-2, AC-3, AC-4, AC-8] [x]

2.1. 创建 `src/services/cost_service.py`：

```python
from datetime import UTC, datetime
from calendar import monthrange

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.llm_usage import LLMUsage
from src.schemas.cost import CostGroupItem, CostReport


def get_cost_report(
    db: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    group_by: str | None = None,
) -> CostReport:
    """Get cost report with summary and optional group breakdown.

    Args:
        db: SQLAlchemy session.
        date_from: Start date (inclusive). Defaults to first day of current month.
        date_to: End date (exclusive). Defaults to now.
        group_by: Group breakdown dimension: "call_type" or "provider". None for summary only.

    Returns:
        CostReport with summary and group items.
    """
    # Default to current month
    if date_from is None:
        now = datetime.now(tz=UTC)
        date_from = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if date_to is None:
        date_to = datetime.now(tz=UTC)

    # Query summary aggregation
    summary_stmt = select(
        func.count(LLMUsage.id).label("total_calls"),
        func.coalesce(func.sum(LLMUsage.prompt_tokens), 0).label("total_prompt_tokens"),
        func.coalesce(func.sum(LLMUsage.completion_tokens), 0).label("total_completion_tokens"),
        func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
    ).where(
        LLMUsage.created_at >= date_from,
        LLMUsage.created_at < date_to,
    )
    row = db.execute(summary_stmt).one()

    total_calls = row.total_calls
    total_prompt_tokens = int(row.total_prompt_tokens)
    total_completion_tokens = int(row.total_completion_tokens)
    total_cost = float(row.total_cost)

    # Query group breakdown
    groups: list[CostGroupItem] = []
    if group_by in ("call_type", "provider"):
        group_col = LLMUsage.call_type if group_by == "call_type" else LLMUsage.provider
        group_stmt = (
            select(
                group_col.label("name"),
                func.count(LLMUsage.id).label("calls"),
                func.coalesce(func.sum(LLMUsage.prompt_tokens), 0).label("prompt_tokens"),
                func.coalesce(func.sum(LLMUsage.completion_tokens), 0).label("completion_tokens"),
                func.coalesce(
                    func.sum(LLMUsage.prompt_tokens + LLMUsage.completion_tokens), 0
                ).label("total_tokens"),
                func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
            )
            .where(
                LLMUsage.created_at >= date_from,
                LLMUsage.created_at < date_to,
            )
            .group_by(group_col)
            .order_by(func.sum(LLMUsage.cost).desc())
        )
        rows = db.execute(group_stmt).all()

        # Calculate cost_percentage with remainder correction
        pct_sum = 0.0
        for i, r in enumerate(rows):
            cost = float(r.total_cost)
            if total_cost > 0 and i == len(rows) - 1:
                pct = round(100.0 - pct_sum, 1)
            elif total_cost > 0:
                pct = round(cost / total_cost * 100.0, 1)
                pct_sum += pct
            else:
                pct = 0.0
            groups.append(
                CostGroupItem(
                    name=r.name,
                    calls=r.calls,
                    prompt_tokens=int(r.prompt_tokens),
                    completion_tokens=int(r.completion_tokens),
                    total_tokens=int(r.total_tokens),
                    total_cost=cost,
                    cost_percentage=pct,
                )
            )

    return CostReport(
        date_from=date_from,
        date_to=date_to,
        total_calls=total_calls,
        total_prompt_tokens=total_prompt_tokens,
        total_completion_tokens=total_completion_tokens,
        total_cost=total_cost,
        group_by=group_by,
        groups=groups,
    )
```

**注意：** Cost Service 复用 `src/llm/cost_reporter.py` 中已验证的聚合查询逻辑（SUM + GROUP BY + 百分比补差），但不直接调用其函数，因为：
- cost_reporter 函数返回 dataclass，service 层需返回 Pydantic schema
- cost_reporter 函数有自行管理 session 的逻辑（own_session 模式），service 层统一接收外部 session
- cost_reporter 缺少 prompt_tokens/completion_tokens 分开返回的分组数据

**测试：** 编写 `tests/test_services_cost.py`：
- 使用 SQLite 内存数据库 + fixture 创建 LLMUsage 测试数据
- 测试 `get_cost_report(db)` 无 group_by 时返回正确汇总，groups 为空列表
- 测试 `get_cost_report(db, group_by="call_type")` 按 call_type 正确分组
- 测试 `get_cost_report(db, group_by="provider")` 按 provider 正确分组
- 测试分组数据的 cost_percentage 总和为 100%（补差法）
- 测试分组数据按 total_cost 降序排列
- 测试时间范围过滤正确（范围外记录不计入）
- 测试默认时间范围为当月（date_from 和 date_to 为 None 时）
- 测试空数据库返回零值汇总 + 空 groups
- 测试 prompt_tokens 和 completion_tokens 分开返回
- 测试 total_cost 全为 0 时 cost_percentage 全为 0

### Task 3: 创建 Costs Router [AC-6, AC-7] [x]

3.1. 创建 `src/api/routers/costs.py`：

```python
from datetime import datetime

from fastapi import APIRouter, Query

from src.api.deps import DbSession
from src.schemas.cost import CostReport
from src.services.cost_service import get_cost_report

router = APIRouter(prefix="/api/v1/costs", tags=["costs"])


@router.get("/report", response_model=CostReport)
def get_cost_report_endpoint(
    db: DbSession,
    date_from: datetime | None = Query(None, description="Start date (inclusive), ISO 8601"),
    date_to: datetime | None = Query(None, description="End date (exclusive), ISO 8601"),
    group_by: str | None = Query(None, description="Group by dimension: call_type or provider"),
) -> CostReport:
    """Get cost report with summary and optional group breakdown."""
    return get_cost_report(db, date_from=date_from, date_to=date_to, group_by=group_by)
```

3.2. 在 `src/api/main.py` 中注册 costs router：
```python
from src.api.routers.costs import router as costs_router

app.include_router(costs_router)
```

**测试：** 编写 `tests/test_api_costs.py`：
- 使用 FastAPI TestClient + 依赖覆盖
- 测试 `GET /api/v1/costs/report` 无参数返回 200 + 正确 JSON 结构
- 测试带 date_from + date_to + group_by=call_type 返回正确分组
- 测试带 group_by=provider 返回正确分组
- 测试响应字段为 snake_case
- 测试空数据库返回零值汇总

### Task 4: 端到端验证 [AC-7] [x]

4.1. 确认 `src/api/main.py` 已包含 costs router（Task 3.2 完成）

4.2. 端到端验证流程：
  - 运行 `make lint` 通过
  - 运行 `make test` 通过
  - Terminal: `make dev-api`
  - 访问 `http://localhost:8000/docs` 确认 costs 端点出现在 OpenAPI 文档
  - `GET /api/v1/costs/report` 返回正确结构
  - `GET /api/v1/costs/report?group_by=call_type` 返回按环节分组数据
  - `GET /api/v1/costs/report?group_by=provider` 返回按提供商分组数据

4.3. CLI 兼容性验证：
  - `uv run python -c "from src.services.cost_service import get_cost_report; print('OK')"`
  - `uv run python -c "from src.schemas.cost import CostReport, CostGroupItem; print('OK')"`

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/costs.py` 只做 HTTP 参数解析和调用 service，不含业务逻辑
2. **Service 层边界：** `src/services/cost_service.py` 封装聚合查询逻辑，接收 db_session 参数，返回 Pydantic schema，不返回 SQLAlchemy model 对象
3. **全链路 snake_case：** API JSON 字段用 snake_case，Pydantic schema 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **依赖注入模式：** Router 通过 `DbSession`（`Annotated[Session, Depends(get_db_session)]`）获取 session，传给 service
6. **只读 API：** 成本报告只提供只读聚合查询

### 数据库表结构

**llm_usages 表字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| call_type | String(64) | 调用环节：cluster/summarize/translate/seo_title/density_check 等 |
| provider | String(64) | 提供商：minimax/openai/anthropic 等 |
| model | String(128) | 模型名称 |
| prompt_tokens | Integer | 输入 token 数 |
| completion_tokens | Integer | 输出 token 数 |
| cost | Float | 调用成本（美元） |
| duration_ms | Integer | 调用耗时（毫秒） |
| content_ref | String(512) | 内容引用（可为 NULL） |
| created_at | DateTime(tz) | 创建时间 |

**ORM 模型：** `src/db/models/llm_usage.py` — 使用 SQLAlchemy 2.0 Mapped 风格

### 现有代码复用分析

**`src/llm/cost_reporter.py`（CLI 成本报告工具）：**

该模块已实现了核心聚合查询逻辑（Story 3.5），包含：
- `query_cost_summary()` — 总览聚合（SUM prompt_tokens/completion_tokens/cost, AVG duration_ms）
- `query_cost_by_call_type()` — 按 call_type GROUP BY，含百分比补差法
- `query_cost_by_provider()` — 按 provider GROUP BY

**Cost Service 与 cost_reporter 的关系：**
- Service 复用其验证过的 SQL 聚合模式，但不直接调用其函数
- 原因：cost_reporter 返回 dataclass，Service 需要返回 Pydantic schema；cost_reporter 有 own_session 管理模式不符合 Service 层约定
- 后续可考虑将 CLI 入口也迁移为调用 cost_service（渐进式迁移）

### 现有代码模式参考

**后端代码模式（前序 Story 建立）：**
- `src/api/deps.py` — `DbSession = Annotated[Session, Depends(get_db_session)]`
- `src/api/routers/sources.py` — Router 调用 service，返回 Pydantic schema（同为只读查询模式）
- `src/services/source_service.py` — Service 接收 db 参数，使用 SQLAlchemy 2.0 select()，返回 Pydantic schema

### 聚合查询关键点

1. **SUM + GROUP BY：** 使用 `func.sum()` 和 `.group_by()` 进行聚合
2. **COALESCE：** 使用 `func.coalesce(..., 0)` 处理 NULL 值（空数据时）
3. **百分比补差法：** 最后一项的百分比 = 100% - 前面所有项之和，确保总和严格等于 100%
4. **时间范围：** `created_at >= date_from AND created_at < date_to`（左闭右开）
5. **排序：** 分组数据按 total_cost 降序排列，方便前端展示

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0
- SQLAlchemy 2.0 风格（select()，db.scalars()，db.execute()）
- Pydantic v2（BaseModel）

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_schemas_cost.py` — schema 序列化验证
  - `tests/test_services_cost.py` — service 层单元测试（聚合查询正确性）
  - `tests/test_api_costs.py` — API 端点集成测试（FastAPI TestClient）
- Service 层测试需创建真实 SQLite 测试数据（不 mock ORM），验证实际 SQL 查询正确性
- API 层测试使用 FastAPI TestClient + 依赖覆盖
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

### Project Structure Notes

本 Story 创建的文件对齐架构文档中的项目结构：

```
src/
├── services/
│   ├── __init__.py                # 已存在
│   └── cost_service.py            # 新增：get_cost_report
├── schemas/
│   └── cost.py                    # 新增：CostGroupItem, CostReport
├── api/
│   ├── main.py                    # 修改：注册 costs router
│   └── routers/
│       └── costs.py               # 新增：GET /costs/report

tests/
├── test_schemas_cost.py           # 新增
├── test_services_cost.py          # 新增
├── test_api_costs.py              # 新增
```

修改的现有文件：
- `src/api/main.py` — 添加 costs router 注册

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 6 > Story 6.3
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1（Service 层策略）、Decision 3（API 设计约定）、Decision 5（项目结构）
- PRD：`_bmad-output/planning-artifacts/prd.md` — FR22（LLM 成本汇总）、FR23（按环节分组成本）、FR24（按提供商分组成本）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- 前序 Story 参考：
  - `_bmad-output/implementation-artifacts/6-1-source-service-and-api.md` — Service + Router + Schema 模式参照（同为只读查询 API）
  - `_bmad-output/implementation-artifacts/3-5-ai-cost-query-summary.md` — 现有 cost_reporter 的聚合查询逻辑
- 现有代码参考：
  - `src/db/models/llm_usage.py` — LLMUsage model（call_type、provider、prompt_tokens、completion_tokens、cost 等字段）
  - `src/llm/cost_reporter.py` — 现有聚合查询实现（query_cost_summary、query_cost_by_call_type、query_cost_by_provider）
  - `tests/test_cost_reporter.py` — 现有聚合查询测试（测试数据构造模式参照）
  - `src/api/main.py` — FastAPI app 入口、router 注册模式
  - `src/api/deps.py` — 依赖注入模式（DbSession）
  - `src/services/source_service.py` — Service 层模式参照（select() 查询、返回 Pydantic schema）
  - `src/api/routers/sources.py` — Router 模式参照（DbSession 注入）

## Dev Agent Record

### 实现概要

按 spec 逐 Task 实现，完全遵循现有代码模式（source_service / sources router 模式）。

### 新增文件

- `src/schemas/cost.py` — CostGroupItem + CostReport Pydantic schema
- `src/services/cost_service.py` — get_cost_report() 聚合查询函数
- `src/api/routers/costs.py` — GET /api/v1/costs/report 端点
- `tests/test_schemas_cost.py` — 4 个 schema 序列化测试
- `tests/test_services_cost.py` — 11 个 service 层单元测试（SQLite 内存数据库）
- `tests/test_api_costs.py` — 6 个 API 端点集成测试

### 修改文件

- `src/api/main.py` — 注册 costs_router

### 测试结果

- 新增 21 个测试全部通过
- lint 通过（ruff check）
- 注：`tests/test_llm_provider.py::TestUsageRecording::test_usage_persist_failure_raises_error` 为已有失败测试，与本 Story 无关
