# Story 6.1: Source Service 与消息源 API

Status: done

## Story

As a 开发者（Tristan），
I want 将消息源查询逻辑封装为 service 并提供 API，
So that 前端可以展示消息源状态和成功率。

## Acceptance Criteria

**AC-1: Source Service — list_sources 函数**
**Given** 现有数据库中有 sources 表（含 success_count、fail_count、last_success_at 等字段）
**When** 调用 `list_sources(db_session)`
**Then** 返回所有消息源列表

**AC-2: list_sources 返回字段**
**Given** list_sources 执行查询
**When** 查看返回的每条源数据
**Then** 每条源包含：id, name, source_type, url, enabled, success_count, fail_count, last_success_at, success_rate（计算字段：success_count / (success_count + fail_count)，总数为 0 时返回 None）

**AC-3: Source Pydantic Schema**
**Given** API 需要定义响应格式
**When** 查看 `src/schemas/source.py`
**Then** 新增 SourceListItem 和 SourceListResponse Pydantic schema（不影响现有 SourceConfig、FeedsConfigFile）

**AC-4: Sources Router — 列表 API**
**Given** Source Service 和 Schema 已创建
**When** 发送 `GET /api/v1/sources`
**Then** 返回消息源列表，响应格式 `{ data: [...] }`

**AC-5: Router 注册**
**Given** Sources Router 已创建
**When** 启动 FastAPI 应用
**Then** `/api/v1/sources` 端点出现在 OpenAPI 文档中

## Tasks / Subtasks

### Task 1: 创建 Source API Pydantic Schema [AC-3] [x]

1.1. 在 `src/schemas/source.py` 中新增（保留现有 SourceConfig、FeedsConfigFile 不动）：

```python
from datetime import datetime

class SourceListItem(BaseModel):
    """Single source item for API response."""
    id: int
    name: str
    source_type: str
    url: str
    enabled: bool
    success_count: int
    fail_count: int
    last_success_at: datetime | None
    success_rate: float | None  # success_count / (success_count + fail_count), None if no attempts

class SourceListResponse(BaseModel):
    """Source list response."""
    data: list[SourceListItem]
```

**测试：** 编写 `tests/test_schemas_source.py`：
- 测试 SourceListItem 序列化/反序列化
- 测试 success_rate 为 None 时的序列化
- 测试 SourceListResponse 包含 data 列表

### Task 2: 创建 Source Service [AC-1, AC-2] [x]

2.1. 创建 `src/services/source_service.py`：

```python
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.source import Source
from src.schemas.source import SourceListItem, SourceListResponse


def list_sources(db: Session) -> SourceListResponse:
    """List all sources with computed success rate.

    Args:
        db: SQLAlchemy session.

    Returns:
        SourceListResponse with all sources.
    """
    stmt = select(Source).order_by(Source.name.asc())
    sources = db.scalars(stmt).all()

    items = [_source_to_list_item(s) for s in sources]
    return SourceListResponse(data=items)


def _source_to_list_item(source: Source) -> SourceListItem:
    """Convert a Source ORM object to SourceListItem schema."""
    total = source.success_count + source.fail_count
    success_rate = source.success_count / total if total > 0 else None

    return SourceListItem(
        id=source.id,
        name=source.name,
        source_type=source.source_type.value,
        url=source.url,
        enabled=source.enabled,
        success_count=source.success_count,
        fail_count=source.fail_count,
        last_success_at=source.last_success_at,
        success_rate=success_rate,
    )
```

**测试：** 编写 `tests/test_services_source.py`：
- 使用 SQLite 内存数据库 + fixture 创建 Source 测试数据
- 测试 `list_sources(db)` 返回正确的 SourceListResponse 结构
- 测试返回列表按 name 升序排列
- 测试 success_rate 计算正确（success_count=8, fail_count=2 → 0.8）
- 测试 success_rate 为 None（success_count=0, fail_count=0）
- 测试 last_success_at 为 None 的源正确返回
- 测试 source_type 返回字符串值（如 "discovery"，非枚举对象）
- 测试空数据库返回 `{ data: [] }`

### Task 3: 创建 Sources Router [AC-4, AC-5] [x]

3.1. 创建 `src/api/routers/sources.py`：

```python
from fastapi import APIRouter

from src.api.deps import DbSession
from src.schemas.source import SourceListResponse
from src.services.source_service import list_sources

router = APIRouter(prefix="/api/v1/sources", tags=["sources"])


@router.get("", response_model=SourceListResponse)
def get_sources(db: DbSession) -> SourceListResponse:
    """List all sources with status and success rate."""
    return list_sources(db)
```

3.2. 在 `src/api/main.py` 中注册 sources router：
```python
from src.api.routers.sources import router as sources_router

app.include_router(sources_router)
```

**测试：** 编写 `tests/test_api_sources.py`：
- 使用 FastAPI TestClient + 依赖覆盖
- 测试 `GET /api/v1/sources` 返回 200 + 正确 JSON 结构
- 测试响应 data 列表中每条包含 id, name, source_type, url, enabled, success_count, fail_count, last_success_at, success_rate 字段
- 测试响应字段为 snake_case
- 测试空数据库返回 `{ data: [] }`

### Task 4: 端到端验证 [AC-5] [x]

4.1. 确认 `src/api/main.py` 已包含 sources router（Task 3.2 完成）

4.2. 端到端验证流程：
  - 运行 `make lint` 通过
  - 运行 `make test` 通过
  - Terminal: `make dev-api`
  - 访问 `http://localhost:8000/docs` 确认 sources 端点出现在 OpenAPI 文档
  - `GET /api/v1/sources` 返回正确结构

4.3. CLI 兼容性验证：
  - `uv run python -c "from src.services.source_service import list_sources; print('OK')"`
  - `uv run python -c "from src.schemas.source import SourceListItem, SourceListResponse; print('OK')"`

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/sources.py` 只做 HTTP 参数解析和调用 service，不含业务逻辑
2. **Service 层边界：** `src/services/source_service.py` 封装查询逻辑，接收 db_session 参数，返回 Pydantic schema，不返回 SQLAlchemy model 对象
3. **全链路 snake_case：** API JSON 字段用 snake_case，Pydantic schema 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **依赖注入模式：** Router 通过 `DbSession`（`Annotated[Session, Depends(get_db_session)]`）获取 session，传给 service
6. **只读 API：** 消息源通过代码/配置管理，Web 端只提供只读查询

### 数据库表结构

**sources 表字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| name | String(255) | 消息源名称 |
| url | String(2048) | 消息源 URL |
| source_type | StrEnum(discovery/content/trigger/community/deep) | 源类型，存储为 VARCHAR |
| refresh_interval | Integer | 刷新间隔（秒），默认 3600 |
| priority | Integer | 优先级，默认 0 |
| enabled | Boolean | 是否启用，默认 True |
| success_count | Integer | 成功抓取次数，默认 0 |
| fail_count | Integer | 失败抓取次数，默认 0 |
| last_success_at | DateTime(tz) | 最近成功抓取时间，可为 NULL |
| created_at | DateTime(tz) | 创建时间 |
| updated_at | DateTime(tz) | 更新时间 |

**ORM 模型：** `src/db/models/source.py` — 使用 SQLAlchemy 2.0 Mapped 风格，SourceType 为 StrEnum

### 现有代码模式参考

**后端代码模式（前序 Story 建立）：**
- `src/api/deps.py` — `DbSession = Annotated[Session, Depends(get_db_session)]`
- `src/api/routers/topics.py` — Router 调用 service，返回 Pydantic schema（同为只读列表查询模式）
- `src/services/topic_service.py` — Service 接收 db 参数，使用 SQLAlchemy 2.0 select()，返回 Pydantic schema
- `src/schemas/source.py` — 现有 SourceConfig、FeedsConfigFile 用于配置验证，不是 API 响应 schema；新增的 SourceListItem 放在同一文件

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0
- SQLAlchemy 2.0 风格（select()，db.scalars()）
- Pydantic v2（BaseModel）

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_schemas_source.py` — schema 序列化验证
  - `tests/test_services_source.py` — service 层单元测试
  - `tests/test_api_sources.py` — API 端点集成测试（FastAPI TestClient）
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
│   └── source_service.py          # 新增：list_sources
├── schemas/
│   └── source.py                  # 修改：新增 SourceListItem, SourceListResponse
├── api/
│   ├── main.py                    # 修改：注册 sources router
│   └── routers/
│       └── sources.py             # 新增：GET /sources

tests/
├── test_schemas_source.py         # 新增
├── test_services_source.py        # 新增
├── test_api_sources.py            # 新增
```

修改的现有文件：
- `src/schemas/source.py` — 新增 SourceListItem, SourceListResponse（保留现有 SourceConfig, FeedsConfigFile）
- `src/api/main.py` — 添加 sources router 注册

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 6 > Story 6.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1（Service 层策略）、Decision 3（API 设计约定）、Decision 5（项目结构）
- PRD：`_bmad-output/planning-artifacts/prd.md` — FR20（消息源列表）、FR21（抓取时间和成功率）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- 前序 Story 参考：`_bmad-output/implementation-artifacts/3-1-topic-service-and-api.md` — Service + Router + Schema 模式参照（同为只读查询 API）
- 现有代码参考：
  - `src/db/models/source.py` — Source model（SourceType 枚举、各字段定义）
  - `src/schemas/source.py` — 现有 SourceConfig、FeedsConfigFile（配置验证 schema）
  - `src/api/main.py` — FastAPI app 入口、router 注册模式
  - `src/api/deps.py` — 依赖注入模式（DbSession）
  - `src/services/topic_service.py` — Service 层模式参照（select() 查询）
  - `src/api/routers/topics.py` — Router 模式参照（DbSession 注入）
