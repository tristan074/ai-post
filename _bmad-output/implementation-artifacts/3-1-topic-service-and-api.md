# Story 3.1: Topic Service 与话题列表 API

Status: done

## Story

As a 开发者（Tristan），
I want 将话题查询逻辑封装为 service 层并提供列表和详情 API，
So that 前端可以获取筛选、排序、分页的话题数据。

## Acceptance Criteria

**AC-1: Topic Service — list_topics 函数**
**Given** 现有数据库中有 topics、topic_raw_content、raw_contents、sources 表
**When** 调用 `list_topics(db_session, page, page_size, classification, status, sort_by, sort_order, date_from, date_to)`
**Then** 返回分页话题列表，格式：`{ data: [...], total, page, page_size }`

**AC-2: list_topics 返回字段**
**Given** list_topics 执行查询
**When** 查看返回的每条话题数据
**Then** 每条话题包含：id, title（summary_zh 截断 80 字，无 summary_zh 则取关联 raw_content 的 title）, consensus_score, classification, source_count, status, created_at

**AC-3: list_topics 筛选功能**
**Given** list_topics 接收筛选参数
**When** 传入 classification=hot|warm、status、date_from、date_to
**Then** 查询结果正确按条件筛选

**AC-4: list_topics 排序功能**
**Given** list_topics 接收排序参数
**When** 传入 sort_by=consensus_score|created_at、sort_order=desc|asc
**Then** 查询结果按指定字段和方向排序，默认 consensus_score desc

**AC-5: Topic Service — get_topic_detail 函数**
**Given** 数据库中有指定 topic_id 的话题
**When** 调用 `get_topic_detail(db_session, topic_id)`
**Then** 返回话题详情：话题基本信息 + 关联的 raw_contents 列表（含 source 名称、原文标题、URL）+ heat_signals 评分信号明细

**AC-6: get_topic_detail 找不到话题**
**Given** 数据库中不存在指定 topic_id
**When** 调用 `get_topic_detail(db_session, topic_id)`
**Then** 返回 None

**AC-7: Topic Pydantic Schema**
**Given** API 需要定义响应格式
**When** 查看 `src/schemas/topic.py`
**Then** 定义 TopicListItem、TopicListResponse、TopicDetail、TopicRawContent schema

**AC-8: Topics Router — 列表 API**
**Given** Topic Service 和 Schema 已创建
**When** 发送 `GET /api/v1/topics`（支持 query params 筛选/排序/分页）
**Then** 返回分页话题列表，响应格式 `{ data: [...], total, page, page_size }`

**AC-9: Topics Router — 详情 API**
**Given** Topic Service 和 Schema 已创建
**When** 发送 `GET /api/v1/topics/{id}`
**Then** 返回话题详情（含关联 raw_contents 和 heat_signals）

**AC-10: Topics Router — 详情 404**
**Given** 指定 topic_id 不存在
**When** 发送 `GET /api/v1/topics/{id}`
**Then** 返回 404 错误

**AC-11: Router 注册**
**Given** Topics Router 已创建
**When** 启动 FastAPI 应用
**Then** `/api/v1/topics` 端点出现在 OpenAPI 文档中

## Tasks / Subtasks

### Task 1: 创建 Topic Pydantic Schema [AC-7] [x]

1.1. 创建 `src/schemas/topic.py`：
  ```python
  from datetime import datetime
  from pydantic import BaseModel


  class TopicRawContent(BaseModel):
      """Raw content associated with a topic."""
      id: int
      source_name: str
      title: str
      url: str
      author: str | None
      published_at: datetime | None

  class TopicListItem(BaseModel):
      """Single topic item in list response."""
      id: int
      title: str  # summary_zh truncated to 80 chars, fallback to raw_content title
      consensus_score: float
      classification: str  # "hot" | "warm" | "unknown"
      source_count: int
      status: str
      created_at: datetime

  class TopicListResponse(BaseModel):
      """Paginated topic list response."""
      data: list[TopicListItem]
      total: int
      page: int
      page_size: int

  class TopicDetail(BaseModel):
      """Full topic detail with related raw contents and scoring signals."""
      id: int
      consensus_score: float
      classification: str
      source_count: int
      status: str
      summary_zh: str | None
      heat_signals: dict
      created_at: datetime
      updated_at: datetime
      raw_contents: list[TopicRawContent]
  ```

**测试：** 编写 `tests/test_schemas_topic.py`：
- 测试 TopicListItem 序列化/反序列化
- 测试 TopicListResponse 包含 data 列表和分页字段
- 测试 TopicDetail 包含 raw_contents 列表和 heat_signals
- 测试 TopicRawContent 字段验证

### Task 2: 创建 Topic Service — list_topics [AC-1, AC-2, AC-3, AC-4] [x]

2.1. 创建 `src/services/topic_service.py`：

```python
from datetime import datetime

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.topic import Topic, TopicClassification, TopicStatus
from src.schemas.topic import TopicListItem, TopicListResponse


def list_topics(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    classification: str | None = None,
    status: str | None = None,
    sort_by: str = "consensus_score",
    sort_order: str = "desc",
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> TopicListResponse:
    """List topics with pagination, filtering, and sorting.

    Args:
        db: SQLAlchemy session.
        page: Page number (1-based).
        page_size: Items per page (max 100).
        classification: Filter by classification (hot/warm).
        status: Filter by status.
        sort_by: Sort field (consensus_score or created_at).
        sort_order: Sort direction (desc or asc).
        date_from: Filter topics created from this datetime.
        date_to: Filter topics created until this datetime.
    """
    page_size = min(page_size, 100)

    # Build base query
    base_query = select(Topic)

    # Apply filters
    if classification:
        base_query = base_query.where(Topic.classification == classification)
    if status:
        base_query = base_query.where(Topic.status == status)
    if date_from:
        base_query = base_query.where(Topic.created_at >= date_from)
    if date_to:
        base_query = base_query.where(Topic.created_at <= date_to)

    # Count total (same filters, no pagination)
    count_query = select(func.count()).select_from(base_query.subquery())
    total = db.scalar(count_query) or 0

    # Apply sorting
    sort_column = Topic.consensus_score if sort_by == "consensus_score" else Topic.created_at
    if sort_order == "asc":
        base_query = base_query.order_by(sort_column.asc())
    else:
        base_query = base_query.order_by(sort_column.desc())

    # Apply pagination
    offset = (page - 1) * page_size
    base_query = base_query.offset(offset).limit(page_size)

    # Execute
    topics = db.scalars(base_query).all()

    # Convert to response items
    items = [_topic_to_list_item(t) for t in topics]

    return TopicListResponse(
        data=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def _topic_to_list_item(topic: Topic) -> TopicListItem:
    """Convert a Topic ORM object to TopicListItem schema.

    Title logic: use summary_zh truncated to 80 chars. If summary_zh is None/empty,
    use the first associated raw_content's title.
    """
    title = ""
    if topic.summary_zh:
        title = topic.summary_zh[:80]
        if len(topic.summary_zh) > 80:
            title += "..."
    elif topic.raw_contents:
        # Fallback: use first raw_content's title
        title = topic.raw_contents[0].title
    else:
        title = f"Topic #{topic.id}"

    return TopicListItem(
        id=topic.id,
        title=title,
        consensus_score=topic.consensus_score,
        classification=topic.classification.value,
        source_count=topic.source_count,
        status=topic.status.value,
        created_at=topic.created_at,
    )
```

**关键 SQLAlchemy 查询说明：**

**筛选查询构建（链式 where）：**
```python
# classification 筛选 — Topic.classification 是 StrEnum 字段，
# SQLAlchemy 的 SqlEnum(native_enum=False) 存储为 VARCHAR，
# 直接用字符串比较即可：
base_query = base_query.where(Topic.classification == "hot")

# status 筛选同理：
base_query = base_query.where(Topic.status == "scored")

# 时间范围筛选 — Topic.created_at 是 DateTime(timezone=True)：
base_query = base_query.where(Topic.created_at >= date_from)
base_query = base_query.where(Topic.created_at <= date_to)
```

**分页总数查询（两次查询模式）：**
```python
# 先用 subquery 计算总数，确保 where 条件生效但不受 offset/limit 影响：
count_query = select(func.count()).select_from(base_query.subquery())
total = db.scalar(count_query) or 0
```

**排序：**
```python
# 动态选择排序字段 — 只允许白名单字段（consensus_score 或 created_at）：
sort_column = Topic.consensus_score if sort_by == "consensus_score" else Topic.created_at
# desc()/asc() 方法由 SQLAlchemy Column 提供：
base_query = base_query.order_by(sort_column.desc())
```

**raw_contents 关联加载：**
```python
# Topic model 定义了 lazy="selectin"：
# raw_contents = relationship("RawContent", secondary=topic_raw_content, lazy="selectin")
# 这意味着查询 Topic 时会自动用 SELECT IN 加载 raw_contents
# 在 list_topics 中用于 title fallback（当 summary_zh 为空时取第一条 raw_content 的 title）
# 注意：selectin 策略每次主查询后会额外发一条 IN 查询加载关联数据
```

**测试：** 编写 `tests/test_services_topic.py`：
- 使用 SQLite 内存数据库 + fixture 创建 Topic 和 RawContent 测试数据
- 测试 `list_topics(db)` 默认分页返回正确结构
- 测试 `list_topics(db, classification="hot")` 筛选 hot 话题
- 测试 `list_topics(db, status="scored")` 筛选指定状态
- 测试 `list_topics(db, date_from=..., date_to=...)` 时间范围筛选
- 测试 `list_topics(db, sort_by="created_at", sort_order="asc")` 按创建时间升序
- 测试 `list_topics(db, sort_by="consensus_score", sort_order="desc")` 默认排序
- 测试分页：page=1, page_size=2 时只返回 2 条，total 正确
- 测试 page_size 上限 100 的限制
- 测试 `_topic_to_list_item` 的 title 截断逻辑（summary_zh 超过 80 字时加 "..."）
- 测试 `_topic_to_list_item` 的 title fallback（summary_zh 为空时取 raw_content title）

### Task 3: 创建 Topic Service — get_topic_detail [AC-5, AC-6] [x]

3.1. 在 `src/services/topic_service.py` 中新增：

```python
from src.db.models.raw_content import RawContent
from src.schemas.topic import TopicDetail, TopicRawContent


def get_topic_detail(db: Session, topic_id: int) -> TopicDetail | None:
    """Get full topic detail including associated raw contents.

    Args:
        db: SQLAlchemy session.
        topic_id: Topic primary key.

    Returns:
        TopicDetail or None if not found.
    """
    topic = db.get(Topic, topic_id)
    if not topic:
        return None

    # Build raw_contents list with source name
    raw_content_items = []
    for rc in topic.raw_contents:
        # rc.source is lazy loaded via relationship("Source") on RawContent model
        source_name = rc.source.name if rc.source else "Unknown"
        raw_content_items.append(
            TopicRawContent(
                id=rc.id,
                source_name=source_name,
                title=rc.title,
                url=rc.url,
                author=rc.author,
                published_at=rc.published_at,
            )
        )

    return TopicDetail(
        id=topic.id,
        consensus_score=topic.consensus_score,
        classification=topic.classification.value,
        source_count=topic.source_count,
        status=topic.status.value,
        summary_zh=topic.summary_zh,
        heat_signals=topic.heat_signals,
        created_at=topic.created_at,
        updated_at=topic.updated_at,
        raw_contents=raw_content_items,
    )
```

**关键 SQLAlchemy 查询说明：**

**主键查询 — db.get()：**
```python
# db.get(Model, pk) 是 SQLAlchemy 2.0 的主键查询方式
# 等价于 db.scalars(select(Topic).where(Topic.id == topic_id)).first()
# 但 db.get() 会先检查 session identity map（缓存），命中则不发 SQL
topic = db.get(Topic, topic_id)
```

**关联数据加载链路：**
```python
# 1. Topic.raw_contents — 通过多对多关联表 topic_raw_content 加载
#    关系定义：relationship("RawContent", secondary=topic_raw_content, lazy="selectin")
#    selectin 策略：主查询完成后，自动用 SELECT ... WHERE id IN (...) 批量加载
#
# 2. RawContent.source — 通过外键 source_id 加载
#    关系定义：relationship("Source")（默认 lazy="select"，即首次访问时加载）
#    首次访问 rc.source 时触发 SELECT ... WHERE id = rc.source_id
#    注意：在循环中访问多个 rc.source 会产生 N+1 查询
#    当前数据量小（每个 topic 通常关联 2-5 条 raw_content），N+1 问题可接受
```

**测试：** 在 `tests/test_services_topic.py` 中新增：
- 测试 `get_topic_detail(db, existing_id)` 返回 TopicDetail，包含 raw_contents 列表
- 测试 `get_topic_detail(db, nonexistent_id)` 返回 None
- 测试 raw_contents 列表中的 source_name 正确来自 Source 表
- 测试 heat_signals 字段正确返回 dict
- 创建测试数据时需建立完整关联：Source → RawContent → topic_raw_content → Topic

### Task 4: 创建 Topics Router [AC-8, AC-9, AC-10, AC-11] [x]

4.1. 创建 `src/api/routers/topics.py`：

```python
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from src.api.deps import DbSession
from src.schemas.topic import TopicDetail, TopicListResponse
from src.services.topic_service import get_topic_detail, list_topics

router = APIRouter(prefix="/api/v1/topics", tags=["topics"])


@router.get("", response_model=TopicListResponse)
def get_topics(
    db: DbSession,
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    classification: str | None = Query(default=None, description="Filter by classification: hot, warm"),
    status: str | None = Query(default=None, description="Filter by status"),
    sort_by: str = Query(default="consensus_score", description="Sort field: consensus_score, created_at"),
    sort_order: str = Query(default="desc", description="Sort direction: desc, asc"),
    date_from: datetime | None = Query(default=None, description="Filter from datetime (ISO 8601)"),
    date_to: datetime | None = Query(default=None, description="Filter to datetime (ISO 8601)"),
) -> TopicListResponse:
    """List topics with pagination, filtering, and sorting."""
    # Validate sort_by
    if sort_by not in ("consensus_score", "created_at"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort_by: {sort_by}. Must be 'consensus_score' or 'created_at'",
        )
    # Validate sort_order
    if sort_order not in ("desc", "asc"):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort_order: {sort_order}. Must be 'desc' or 'asc'",
        )
    return list_topics(
        db,
        page=page,
        page_size=page_size,
        classification=classification,
        status=status,
        sort_by=sort_by,
        sort_order=sort_order,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/{topic_id}", response_model=TopicDetail)
def get_topic(db: DbSession, topic_id: int) -> TopicDetail:
    """Get topic detail by ID."""
    detail = get_topic_detail(db, topic_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Topic {topic_id} not found")
    return detail
```

4.2. 在 `src/api/main.py` 中注册 topics router：
  ```python
  from src.api.routers.topics import router as topics_router

  app.include_router(topics_router)
  ```

**测试：** 编写 `tests/test_api_topics.py`：
- 使用 FastAPI TestClient + 依赖覆盖
- 测试 `GET /api/v1/topics` 返回 200 + 正确分页 JSON 结构
- 测试 `GET /api/v1/topics?classification=hot` 筛选生效
- 测试 `GET /api/v1/topics?sort_by=invalid` 返回 400
- 测试 `GET /api/v1/topics?sort_order=invalid` 返回 400
- 测试 `GET /api/v1/topics?page=1&page_size=5` 分页参数生效
- 测试 `GET /api/v1/topics/{id}` 返回 200 + TopicDetail 结构
- 测试 `GET /api/v1/topics/99999` 返回 404
- 测试响应字段为 snake_case

### Task 5: 注册 Router 并端到端验证 [AC-11] [x]

5.1. 确认 `src/api/main.py` 已包含 topics router（Task 4.2 完成）

5.2. 端到端验证流程：
  - 运行 `make lint` 通过
  - 运行 `make test` 通过
  - Terminal: `make dev-api`
  - 访问 `http://localhost:8000/docs` 确认 topics 端点出现在 OpenAPI 文档
  - `GET /api/v1/topics` 返回正确分页结构（数据库为空时返回 `{ data: [], total: 0, page: 1, page_size: 20 }`）
  - `GET /api/v1/topics/1` 返回 404（无数据时）

5.3. CLI 兼容性验证：
  - `uv run python -c "from src.services.topic_service import list_topics, get_topic_detail; print('OK')"`
  - `uv run python -c "from src.schemas.topic import TopicListItem, TopicDetail; print('OK')"`

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/topics.py` 只做 HTTP 参数解析和调用 service，不含业务逻辑。参数校验通过 FastAPI Query + HTTPException 处理
2. **Service 层边界：** `src/services/topic_service.py` 封装查询逻辑，接收 db_session 参数，返回 Pydantic schema，不返回 SQLAlchemy model 对象
3. **全链路 snake_case：** API JSON 字段用 snake_case，Pydantic schema 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **依赖注入模式：** Router 通过 `DbSession`（`Annotated[Session, Depends(get_db_session)]`）获取 session，传给 service

### 数据库表结构与关联关系

**涉及的 4 张表及关系图：**

```
sources (1) ──── (N) raw_contents (M) ──── (N) topics
                                    ↑
                              topic_raw_content
                              (多对多关联表)
```

**topics 表字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| consensus_score | Float | 综合评分，默认 0.0 |
| source_count | Integer | 关联消息源数量，默认 0 |
| heat_signals | JSON | 评分信号明细 dict，如 `{"source_diversity": 0.8, "freshness": 0.6, ...}` |
| classification | StrEnum(hot/warm/unknown) | 分类结果，存储为 VARCHAR |
| summary_zh | Text | 中文摘要，可能为 NULL（未生成摘要时） |
| status | StrEnum(scored/classified/selected/processing/completed) | 处理状态 |
| created_at | DateTime(tz) | 创建时间 |
| updated_at | DateTime(tz) | 更新时间 |

**索引：**
- `ix_topics_status` — status 列索引，用于状态筛选
- `ix_topics_consensus_score` — consensus_score 列索引，用于排序

**raw_contents 表关键字段（Topic 详情中需要的）：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| source_id | FK → sources.id | 消息源外键 |
| title | String(512) | 原文标题 |
| url | String(2048) | 原文 URL（唯一索引） |
| author | String(255) | 作者，可为 NULL |
| published_at | DateTime(tz) | 发布时间，可为 NULL |
| status | StrEnum(fetched/deduplicated/clustered) | 处理状态 |

**topic_raw_content 关联表：**

| 字段 | 类型 | 说明 |
|------|------|------|
| topic_id | FK → topics.id | 联合主键 |
| raw_content_id | FK → raw_contents.id | 联合主键 |

**sources 表关键字段（用于获取 source_name）：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| name | String(255) | 消息源名称 |

**ORM 关系定义：**

```python
# Topic model
raw_contents = relationship("RawContent", secondary=topic_raw_content, lazy="selectin")

# RawContent model
source = relationship("Source")  # 默认 lazy="select"
```

### 查询模式详解

**分页查询的两次查询模式：**

Service 层使用"先 count 再 fetch"模式实现分页。关键点：
1. 构建 base_query（含 where 条件，不含 offset/limit/order_by）
2. 用 `select(func.count()).select_from(base_query.subquery())` 获取总数
3. 在 base_query 上追加 order_by + offset + limit 获取当前页数据

这比 `query.count()` 更高效，因为 count 查询不加载实际行数据。

**StrEnum 筛选比较：**

Topic 的 classification 和 status 字段使用 `SqlEnum(..., native_enum=False)` 定义，实际存储为 VARCHAR。SQLAlchemy 会自动处理 Python StrEnum 值和数据库 VARCHAR 之间的转换。因此直接用字符串比较即可：

```python
# 以下两种写法都可以：
Topic.classification == "hot"
Topic.classification == TopicClassification.hot
```

**selectin 加载策略影响：**

Topic.raw_contents 使用 `lazy="selectin"` 策略。当执行 `db.scalars(select(Topic).limit(20))` 时，SQLAlchemy 会自动发出第二条 SELECT 查询来批量加载这 20 个 Topic 的所有 raw_contents。这比 `lazy="select"`（N+1 问题）好，但会多一条 SQL。在列表场景中，raw_contents 仅用于 title fallback，大部分 topic 有 summary_zh，额外 SQL 开销可接受。

### 现有代码模式参考

**后端代码模式（前序 Story 建立）：**
- `src/api/deps.py` — `DbSession = Annotated[Session, Depends(get_db_session)]`
- `src/api/routers/dashboard.py` — Router 调用 service，返回 Pydantic schema
- `src/api/routers/pipeline.py` — Router 参数校验 + HTTPException
- `src/services/dashboard_service.py` — Service 接收 db 参数，使用 SQLAlchemy 2.0 select()
- `src/services/pipeline_service.py` — Service 返回 Pydantic schema
- `src/schemas/dashboard.py` — Pydantic BaseModel 定义，snake_case 字段
- `src/schemas/pipeline.py` — Pydantic BaseModel 定义

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0
- SQLAlchemy 2.0 风格（select()，db.scalars()，db.get()）
- Pydantic v2（BaseModel）

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_schemas_topic.py` — schema 序列化验证
  - `tests/test_services_topic.py` — service 层单元测试（需 fixture 创建完整关联数据）
  - `tests/test_api_topics.py` — API 端点集成测试（FastAPI TestClient）
- Service 层测试需创建真实 SQLite 测试数据（不 mock ORM），验证实际 SQL 查询正确性
- API 层测试使用 FastAPI TestClient + 依赖覆盖
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

**测试 fixture 要点：**

Service 层测试需要构建多表关联数据。参考以下 fixture 结构：

```python
# conftest.py or test file
@pytest.fixture
def db_with_topics(db_session):
    """Create test data with topics, raw_contents, and sources."""
    # 1. Create sources
    source1 = Source(name="TechCrunch", url="https://tc.com/feed", source_type=SourceType.discovery)
    source2 = Source(name="HN", url="https://hn.com", source_type=SourceType.community)
    db_session.add_all([source1, source2])
    db_session.flush()  # flush to get IDs

    # 2. Create raw_contents
    rc1 = RawContent(
        source_id=source1.id, title="AI Breakthrough", url="https://tc.com/1",
        content_text="...", status=RawContentStatus.clustered,
    )
    rc2 = RawContent(
        source_id=source2.id, title="Same AI Story on HN", url="https://hn.com/1",
        content_text="...", status=RawContentStatus.clustered,
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    # 3. Create topics
    topic1 = Topic(
        consensus_score=8.5, source_count=2,
        heat_signals={"source_diversity": 0.8, "freshness": 0.6},
        classification=TopicClassification.hot,
        summary_zh="某 AI 公司发布了一项重大技术突破...",
        status=TopicStatus.classified,
    )
    db_session.add(topic1)
    db_session.flush()

    # 4. Create topic_raw_content associations
    db_session.execute(
        topic_raw_content.insert().values([
            {"topic_id": topic1.id, "raw_content_id": rc1.id},
            {"topic_id": topic1.id, "raw_content_id": rc2.id},
        ])
    )
    db_session.commit()

    return db_session
```

### Project Structure Notes

本 Story 创建的文件对齐架构文档中的项目结构：

```
src/
├── services/
│   ├── __init__.py                # 已存在
│   ├── dashboard_service.py       # 已存在（Story 1.3）
│   ├── pipeline_service.py        # 已存在（Story 2.1）
│   └── topic_service.py           # 新增：list_topics, get_topic_detail
├── schemas/
│   ├── dashboard.py               # 已存在（Story 1.3）
│   ├── pipeline.py                # 已存在（Story 2.1）
│   └── topic.py                   # 新增：TopicListItem, TopicListResponse, TopicDetail, TopicRawContent
├── api/
│   ├── main.py                    # 修改：注册 topics router
│   └── routers/
│       ├── dashboard.py           # 已存在（Story 1.3）
│       ├── pipeline.py            # 已存在（Story 2.1）
│       └── topics.py              # 新增：GET /topics, GET /topics/{id}

tests/
├── test_schemas_topic.py          # 新增
├── test_services_topic.py         # 新增
├── test_api_topics.py             # 新增
```

修改的现有文件：
- `src/api/main.py` — 添加 topics router 注册

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 3 > Story 3.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1（Service 层策略）、Decision 3（API 设计约定）、Decision 5（项目结构）
- PRD：`_bmad-output/planning-artifacts/prd.md` — FR6（查看候选话题列表）、FR7（筛选排序）、FR8（话题详情）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- Story 1.1：`_bmad-output/implementation-artifacts/1-1-fastapi-app-entry-and-infrastructure.md` — 后端基础设施模式
- Story 1.3：`_bmad-output/implementation-artifacts/1-3-dashboard-homepage.md` — Service + Router + Schema 模式参照
- Story 2.1：`_bmad-output/implementation-artifacts/2-1-pipeline-service-and-api.md` — Service + Router 模式参照
- 现有代码参考：
  - `src/api/main.py` — FastAPI app 入口、router 注册模式
  - `src/api/deps.py` — 依赖注入模式（DbSession）
  - `src/db/models/topic.py` — Topic model（TopicStatus、TopicClassification 枚举、topic_raw_content 关联表、raw_contents relationship）
  - `src/db/models/raw_content.py` — RawContent model（source_id 外键、source relationship）
  - `src/db/models/source.py` — Source model（name 字段）
  - `src/services/dashboard_service.py` — Service 层模式参照（select() 查询、func.count()）
  - `src/schemas/dashboard.py` — Schema 定义模式参照
  - `src/api/routers/dashboard.py` — Router 模式参照（DbSession 注入）
  - `src/api/routers/pipeline.py` — Router 参数校验 + HTTPException 模式参照

## Dev Agent Record

- 实现日期：2026-03-12
- 所有 5 个 Task 已完成，所有 11 个 AC 已满足
- 新增文件：
  - `src/schemas/topic.py` — TopicRawContent, TopicListItem, TopicListResponse, TopicDetail
  - `src/services/topic_service.py` — list_topics, get_topic_detail, _topic_to_list_item
  - `src/api/routers/topics.py` — GET /api/v1/topics, GET /api/v1/topics/{topic_id}
  - `tests/test_schemas_topic.py` — 7 个测试
  - `tests/test_services_topic.py` — 15 个测试
  - `tests/test_api_topics.py` — 11 个测试（含 mock service）
- 修改文件：
  - `src/api/main.py` — 注册 topics_router
- 测试结果：37 个新增测试全部通过，无回归
- lint：新增文件全部通过 ruff check（2 个预存 lint 错误不在本次范围内）
