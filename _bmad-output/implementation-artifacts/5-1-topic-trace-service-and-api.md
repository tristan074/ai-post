# Story 5.1: Topic Trace Service 与全链路 API

Status: done

## Story

As a 开发者（Tristan），
I want 提供话题全链路追踪和原始内容归属查询的 service 和 API，
So that 前端可以展示从抓取到分类的完整处理链路。

## Acceptance Criteria

**AC-1: get_topic_trace 函数**
**Given** 现有数据库中有 topics、raw_contents、content_events、sources、topic_raw_content 表
**When** 调用 `get_topic_trace(db_session, topic_id)`
**Then** 返回话题的完整处理链路，包含抓取、去重、聚类、评分、分类、素材生成各阶段数据

**AC-2: 抓取阶段数据**
**Given** 话题关联了 raw_contents，每条 raw_content 对应一个 source
**When** 查看 trace 的 fetch 阶段
**Then** 列出每条 raw_content 的来源名称、标题、URL、抓取时间，以及对应的 content_event（entity_type="raw_content", to_status="fetched"）时间戳

**AC-3: 去重阶段数据**
**Given** raw_content 可能经历过去重标记
**When** 查看 trace 的 dedup 阶段
**Then** 列出每条 raw_content 的去重 content_event（entity_type="raw_content", to_status="deduplicated"），包含 metadata 中的 reason、canonical_id、similarity_score

**AC-4: 聚类阶段数据**
**Given** raw_content 被聚类到 topic
**When** 查看 trace 的 cluster 阶段
**Then** 列出每条 raw_content 的聚类 content_event（entity_type="raw_content", to_status="clustered"），包含 metadata 中的 topic_id、reason、cluster_batch_id

**AC-5: 评分阶段数据**
**Given** topic 经历过评分
**When** 查看 trace 的 score 阶段
**Then** 列出 topic 的评分 content_event（entity_type="topic", to_status="scored"），包含 metadata 中的 consensus_score、reason，以及 topic 当前的 heat_signals 明细

**AC-6: 分类阶段数据**
**Given** topic 经历过分类
**When** 查看 trace 的 classify 阶段
**Then** 列出 topic 的分类 content_event（entity_type="topic", to_status="classified"），包含 metadata 中的 classification、consensus_score

**AC-7: 素材生成阶段数据（如有）**
**Given** topic 可能已进入素材生成流程
**When** 查看 trace 的 material 阶段
**Then** 如有 material 记录，列出关联的 material 基本信息（id、status、platform）及相关 content_event（entity_type="material"）

**AC-8: get_topic_trace 找不到话题**
**Given** 数据库中不存在指定 topic_id
**When** 调用 `get_topic_trace(db_session, topic_id)`
**Then** 返回 None

**AC-9: get_raw_content_trace 函数**
**Given** 数据库中有指定 raw_content_id 的记录
**When** 调用 `get_raw_content_trace(db_session, raw_content_id)`
**Then** 返回该条原始内容被哪些源抓到（source 信息）、去重结果（是否被标记为 deduplicated、canonical_id）、聚类归属（归入哪个 topic）

**AC-10: get_raw_content_trace 找不到记录**
**Given** 数据库中不存在指定 raw_content_id
**When** 调用 `get_raw_content_trace(db_session, raw_content_id)`
**Then** 返回 None

**AC-11: TopicTrace Pydantic Schema**
**Given** API 需要定义响应格式
**When** 查看 `src/schemas/topic.py`
**Then** 新增 TopicTrace、TraceStage、TraceEvent、RawContentTrace schema

**AC-12: Topics Router — trace API**
**Given** Topic trace service 已创建
**When** 发送 `GET /api/v1/topics/{id}/trace`
**Then** 返回话题全链路追踪数据

**AC-13: Topics Router — trace 404**
**Given** 指定 topic_id 不存在
**When** 发送 `GET /api/v1/topics/{id}/trace`
**Then** 返回 404 错误

**AC-14: Raw Content Router — trace API**
**Given** Raw content trace service 已创建
**When** 发送 `GET /api/v1/raw-contents/{id}/trace`
**Then** 返回单条原始内容的归属追溯数据

**AC-15: Raw Content Router — trace 404**
**Given** 指定 raw_content_id 不存在
**When** 发送 `GET /api/v1/raw-contents/{id}/trace`
**Then** 返回 404 错误

## Tasks / Subtasks

### Task 1: 新增 Trace Pydantic Schema [AC-11] [x]

1.1. 在 `src/schemas/topic.py` 中新增以下 schema：

```python
class TraceEvent(BaseModel):
    """Single content_event record in a trace stage."""
    id: int
    entity_type: str
    entity_id: int
    from_status: str | None
    to_status: str
    timestamp: datetime
    metadata: dict


class TraceRawContentItem(BaseModel):
    """Raw content item with source info for trace display."""
    id: int
    source_name: str
    source_type: str
    title: str
    url: str
    fetched_at: datetime
    status: str
    events: list[TraceEvent]


class TraceStage(BaseModel):
    """Single stage in the topic processing trace."""
    stage: str  # "fetch" | "dedup" | "cluster" | "score" | "classify" | "material"
    timestamp: datetime | None  # earliest event timestamp in this stage
    summary: dict  # stage-specific summary data
    events: list[TraceEvent]


class TraceMaterialItem(BaseModel):
    """Material info in trace."""
    id: int
    platform: str
    status: str
    created_at: datetime
    events: list[TraceEvent]


class TopicTrace(BaseModel):
    """Full topic processing trace across all stages."""
    topic_id: int
    consensus_score: float
    classification: str
    status: str
    created_at: datetime
    raw_contents: list[TraceRawContentItem]
    stages: list[TraceStage]
    materials: list[TraceMaterialItem]


class RawContentTrace(BaseModel):
    """Trace for a single raw content: source, dedup, cluster assignment."""
    id: int
    title: str
    url: str
    status: str
    source_name: str
    source_type: str
    fetched_at: datetime
    events: list[TraceEvent]
    topic_id: int | None  # which topic it was clustered into, if any
    topic_title: str | None  # topic summary_zh truncated
    dedup_canonical_id: int | None  # if deduplicated, the canonical record id
```

**测试：** 编写 `tests/test_schemas_topic_trace.py`：
- 测试 TraceEvent 序列化/反序列化
- 测试 TopicTrace 包含 stages 列表
- 测试 RawContentTrace 字段验证
- 测试 TraceStage 的 summary 是 dict 类型

### Task 2: 创建 get_topic_trace service 函数 [AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8] [x]

2.1. 在 `src/services/topic_service.py` 中新增：

```python
from src.db.models.content_event import ContentEvent
from src.db.models.material import Material
from src.schemas.topic import (
    TopicTrace,
    TraceMaterialItem,
    TraceEvent,
    TraceRawContentItem,
    TraceStage,
)


def get_topic_trace(db: Session, topic_id: int) -> TopicTrace | None:
    """Get full processing trace for a topic across all pipeline stages.

    Args:
        db: SQLAlchemy session.
        topic_id: Topic primary key.

    Returns:
        TopicTrace or None if topic not found.
    """
    topic = db.get(Topic, topic_id)
    if not topic:
        return None

    # 1. Collect raw_content IDs associated with this topic
    rc_ids = [rc.id for rc in topic.raw_contents]

    # 2. Query all content_events for these raw_contents
    rc_events = _query_events(db, entity_type="raw_content", entity_ids=rc_ids)

    # 3. Query all content_events for this topic
    topic_events = _query_events(db, entity_type="topic", entity_ids=[topic_id])

    # 4. Query materials for this topic
    materials = db.scalars(
        select(Material).where(Material.topic_id == topic_id)
    ).all()
    material_ids = [m.id for m in materials]
    material_events = _query_events(db, entity_type="material", entity_ids=material_ids) if material_ids else []

    # 5. Build raw_content trace items
    raw_content_items = _build_raw_content_items(topic, rc_events)

    # 6. Build stages
    stages = _build_stages(topic, rc_events, topic_events, material_events)

    # 7. Build material items
    material_items = _build_material_items(materials, material_events)

    return TopicTrace(
        topic_id=topic.id,
        consensus_score=topic.consensus_score,
        classification=topic.classification.value,
        status=topic.status.value,
        created_at=topic.created_at,
        raw_contents=raw_content_items,
        stages=stages,
        materials=material_items,
    )
```

2.2. 辅助函数 `_query_events`：

```python
def _query_events(
    db: Session, *, entity_type: str, entity_ids: list[int]
) -> list[ContentEvent]:
    """Query content_events for given entity type and IDs.

    Uses IN clause for batch loading. Returns events ordered by timestamp asc.
    """
    if not entity_ids:
        return []
    stmt = (
        select(ContentEvent)
        .where(
            ContentEvent.entity_type == entity_type,
            ContentEvent.entity_id.in_(entity_ids),
        )
        .order_by(ContentEvent.timestamp.asc())
    )
    return list(db.scalars(stmt).all())
```

**关键 SQLAlchemy 查询说明：**

**IN 子句批量查询 content_events：**
```python
# ContentEvent.entity_id.in_(entity_ids) 生成 SQL:
# SELECT * FROM content_events
# WHERE entity_type = 'raw_content' AND entity_id IN (1, 2, 3, ...)
# ORDER BY timestamp ASC
#
# 注意：SQLAlchemy 的 in_() 方法在空列表时会生成 FALSE 条件，
# 但为了可读性和避免无效 SQL，我们在函数入口处检查空列表直接返回。
```

**关联 Material 查询：**
```python
# Material.topic_id 是外键指向 topics.id
# 查询某个 topic 的所有 material：
select(Material).where(Material.topic_id == topic_id)
# Material model 没有 lazy relationship 到 Topic，需要显式查询
```

2.3. 辅助函数 `_build_raw_content_items`：

```python
def _build_raw_content_items(
    topic: Topic, rc_events: list[ContentEvent]
) -> list[TraceRawContentItem]:
    """Build raw content items with their events for trace display."""
    # Group events by entity_id
    events_by_rc: dict[int, list[ContentEvent]] = {}
    for evt in rc_events:
        events_by_rc.setdefault(evt.entity_id, []).append(evt)

    items = []
    for rc in topic.raw_contents:
        source_name = rc.source.name if rc.source else "Unknown"
        source_type = rc.source.source_type.value if rc.source else "unknown"
        rc_event_list = events_by_rc.get(rc.id, [])
        items.append(
            TraceRawContentItem(
                id=rc.id,
                source_name=source_name,
                source_type=source_type,
                title=rc.title,
                url=rc.url,
                fetched_at=rc.fetched_at,
                status=rc.status.value,
                events=[_event_to_schema(e) for e in rc_event_list],
            )
        )
    return items
```

2.4. 辅助函数 `_build_stages`：

```python
def _build_stages(
    topic: Topic,
    rc_events: list[ContentEvent],
    topic_events: list[ContentEvent],
    material_events: list[ContentEvent],
) -> list[TraceStage]:
    """Build ordered list of trace stages from events.

    Stages order: fetch -> dedup -> cluster -> score -> classify -> material
    Each stage groups relevant events and produces a summary.
    """
    stages: list[TraceStage] = []

    # --- Fetch stage: raw_content events with to_status="fetched" ---
    fetch_events = [e for e in rc_events if e.to_status == "fetched"]
    if fetch_events:
        stages.append(TraceStage(
            stage="fetch",
            timestamp=fetch_events[0].timestamp,
            summary={
                "source_count": len({e.entity_id for e in fetch_events}),
            },
            events=[_event_to_schema(e) for e in fetch_events],
        ))

    # --- Dedup stage: raw_content events with to_status="deduplicated" ---
    dedup_events = [e for e in rc_events if e.to_status == "deduplicated"]
    if dedup_events:
        stages.append(TraceStage(
            stage="dedup",
            timestamp=dedup_events[0].timestamp,
            summary={
                "deduplicated_count": len(dedup_events),
                "reasons": list({e.event_metadata.get("reason", "") for e in dedup_events}),
            },
            events=[_event_to_schema(e) for e in dedup_events],
        ))

    # --- Cluster stage: raw_content events with to_status="clustered" ---
    cluster_events = [e for e in rc_events if e.to_status == "clustered"]
    if cluster_events:
        batch_ids = list({
            e.event_metadata.get("cluster_batch_id", "")
            for e in cluster_events
            if e.event_metadata.get("cluster_batch_id")
        })
        stages.append(TraceStage(
            stage="cluster",
            timestamp=cluster_events[0].timestamp,
            summary={
                "raw_content_count": len(cluster_events),
                "cluster_batch_ids": batch_ids,
            },
            events=[_event_to_schema(e) for e in cluster_events],
        ))

    # --- Score stage: topic events with to_status="scored" ---
    score_events = [e for e in topic_events if e.to_status == "scored"]
    if score_events:
        latest_score = score_events[-1]
        stages.append(TraceStage(
            stage="score",
            timestamp=score_events[0].timestamp,
            summary={
                "consensus_score": topic.consensus_score,
                "heat_signals": topic.heat_signals,
                "score_event_count": len(score_events),
            },
            events=[_event_to_schema(e) for e in score_events],
        ))

    # --- Classify stage: topic events with to_status="classified" ---
    classify_events = [e for e in topic_events if e.to_status == "classified"]
    if classify_events:
        stages.append(TraceStage(
            stage="classify",
            timestamp=classify_events[0].timestamp,
            summary={
                "classification": topic.classification.value,
                "consensus_score": topic.consensus_score,
            },
            events=[_event_to_schema(e) for e in classify_events],
        ))

    # --- Material stage: material events ---
    if material_events:
        stages.append(TraceStage(
            stage="material",
            timestamp=material_events[0].timestamp,
            summary={
                "material_count": len({e.entity_id for e in material_events}),
            },
            events=[_event_to_schema(e) for e in material_events],
        ))

    return stages
```

2.5. 辅助函数 `_build_material_items` 和 `_event_to_schema`：

```python
def _build_material_items(
    materials: list[Material], material_events: list[ContentEvent]
) -> list[TraceMaterialItem]:
    """Build material items with their events for trace display."""
    events_by_mid: dict[int, list[ContentEvent]] = {}
    for evt in material_events:
        events_by_mid.setdefault(evt.entity_id, []).append(evt)

    return [
        TraceMaterialItem(
            id=m.id,
            platform=m.platform.value,
            status=m.status.value,
            created_at=m.created_at,
            events=[_event_to_schema(e) for e in events_by_mid.get(m.id, [])],
        )
        for m in materials
    ]


def _event_to_schema(event: ContentEvent) -> TraceEvent:
    """Convert ContentEvent ORM object to TraceEvent schema."""
    return TraceEvent(
        id=event.id,
        entity_type=event.entity_type,
        entity_id=event.entity_id,
        from_status=event.from_status,
        to_status=event.to_status,
        timestamp=event.timestamp,
        metadata=event.event_metadata,
    )
```

**测试：** 在 `tests/test_services_topic_trace.py` 中编写：
- 创建完整测试数据链：Source -> RawContent -> topic_raw_content -> Topic -> ContentEvent（各阶段）-> Material -> ContentEvent（素材阶段）
- 测试 `get_topic_trace(db, existing_id)` 返回 TopicTrace，stages 包含 fetch/cluster/score/classify
- 测试各 stage 的 summary 内容正确（source_count、consensus_score 等）
- 测试 raw_contents 列表中包含 source_name 和 events
- 测试 materials 列表在有素材时正确返回
- 测试 `get_topic_trace(db, nonexistent_id)` 返回 None
- 测试无 content_events 的话题返回空 stages 列表
- 测试去重 stage 包含 dedup_events 及 metadata 中的 reason 和 canonical_id

### Task 3: 创建 get_raw_content_trace service 函数 [AC-9, AC-10] [x]

3.1. 在 `src/services/topic_service.py` 中新增：

```python
from src.db.models.raw_content import RawContent
from src.db.models.topic import topic_raw_content
from src.schemas.topic import RawContentTrace


def get_raw_content_trace(db: Session, raw_content_id: int) -> RawContentTrace | None:
    """Get trace for a single raw content: source info, dedup result, cluster assignment.

    Args:
        db: SQLAlchemy session.
        raw_content_id: RawContent primary key.

    Returns:
        RawContentTrace or None if not found.
    """
    rc = db.get(RawContent, raw_content_id)
    if not rc:
        return None

    # Get source info
    source_name = rc.source.name if rc.source else "Unknown"
    source_type = rc.source.source_type.value if rc.source else "unknown"

    # Get all events for this raw_content
    events = _query_events(db, entity_type="raw_content", entity_ids=[raw_content_id])

    # Find topic assignment via topic_raw_content junction table
    topic_id = None
    topic_title = None
    stmt = (
        select(Topic)
        .join(topic_raw_content, Topic.id == topic_raw_content.c.topic_id)
        .where(topic_raw_content.c.raw_content_id == raw_content_id)
    )
    assigned_topic = db.scalars(stmt).first()
    if assigned_topic:
        topic_id = assigned_topic.id
        if assigned_topic.summary_zh:
            topic_title = assigned_topic.summary_zh[:80]
            if len(assigned_topic.summary_zh) > 80:
                topic_title += "..."
        else:
            topic_title = f"Topic #{assigned_topic.id}"

    # Find dedup canonical_id from events metadata
    dedup_canonical_id = None
    for evt in events:
        if evt.to_status == "deduplicated" and evt.event_metadata.get("canonical_id"):
            dedup_canonical_id = evt.event_metadata["canonical_id"]
            break

    return RawContentTrace(
        id=rc.id,
        title=rc.title,
        url=rc.url,
        status=rc.status.value,
        source_name=source_name,
        source_type=source_type,
        fetched_at=rc.fetched_at,
        events=[_event_to_schema(e) for e in events],
        topic_id=topic_id,
        topic_title=topic_title,
        dedup_canonical_id=dedup_canonical_id,
    )
```

**关键 SQLAlchemy 查询说明：**

**通过关联表查找 topic 归属：**
```python
# topic_raw_content 是 SQLAlchemy Table 对象（不是 ORM model），
# 需要用 .c 访问其列属性（c = columns）：
# topic_raw_content.c.topic_id
# topic_raw_content.c.raw_content_id
#
# JOIN 写法：
select(Topic)
    .join(topic_raw_content, Topic.id == topic_raw_content.c.topic_id)
    .where(topic_raw_content.c.raw_content_id == raw_content_id)
#
# 等价 SQL:
# SELECT topics.* FROM topics
# JOIN topic_raw_content ON topics.id = topic_raw_content.topic_id
# WHERE topic_raw_content.raw_content_id = :raw_content_id
#
# 一条 raw_content 通常只属于一个 topic（聚类结果），
# 但 schema 设计是多对多，因此取 .first() 即可。
```

**从 event_metadata 提取 canonical_id：**
```python
# content_events.metadata 是 JSON 列，SQLAlchemy 返回 Python dict。
# 去重事件的 metadata 结构：
# {"reason": "url_duplicate"|"title_duplicate", "canonical_id": 123, "similarity_score": 0.95}
# 直接用 dict.get() 访问即可。
```

**测试：** 在 `tests/test_services_topic_trace.py` 中新增：
- 测试 `get_raw_content_trace(db, existing_id)` 返回 RawContentTrace，包含 source_name、events
- 测试已聚类的 raw_content 返回正确的 topic_id 和 topic_title
- 测试被去重的 raw_content 返回 dedup_canonical_id
- 测试未聚类的 raw_content（topic_id 为 None）
- 测试 `get_raw_content_trace(db, nonexistent_id)` 返回 None

### Task 4: 创建 Topics Router — trace 端点 [AC-12, AC-13] [x]

4.1. 在 `src/api/routers/topics.py` 中新增：

```python
from src.schemas.topic import TopicTrace
from src.services.topic_service import get_topic_trace


@router.get("/{topic_id}/trace", response_model=TopicTrace)
def get_topic_trace_endpoint(db: DbSession, topic_id: int) -> TopicTrace:
    """Get full processing trace for a topic."""
    trace = get_topic_trace(db, topic_id)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Topic {topic_id} not found")
    return trace
```

**注意：** 此端点必须定义在 `/{topic_id}` 端点之前，或确保 FastAPI 路由匹配不冲突。由于 `/{topic_id}/trace` 比 `/{topic_id}` 更具体，FastAPI 会正确匹配。但为了清晰，建议放在 `get_topic` 端点之前。

**测试：** 在 `tests/test_api_topics.py` 中新增：
- 测试 `GET /api/v1/topics/{id}/trace` 返回 200 + TopicTrace 结构
- 测试 `GET /api/v1/topics/99999/trace` 返回 404
- 测试响应包含 stages 数组和 raw_contents 数组

### Task 5: 创建 Raw Contents Router — trace 端点 [AC-14, AC-15] [x]

5.1. 创建 `src/api/routers/raw_contents.py`：

```python
from fastapi import APIRouter, HTTPException

from src.api.deps import DbSession
from src.schemas.topic import RawContentTrace
from src.services.topic_service import get_raw_content_trace

router = APIRouter(prefix="/api/v1/raw-contents", tags=["raw-contents"])


@router.get("/{raw_content_id}/trace", response_model=RawContentTrace)
def get_raw_content_trace_endpoint(
    db: DbSession, raw_content_id: int
) -> RawContentTrace:
    """Get trace for a single raw content: source, dedup, cluster assignment."""
    trace = get_raw_content_trace(db, raw_content_id)
    if not trace:
        raise HTTPException(
            status_code=404, detail=f"RawContent {raw_content_id} not found"
        )
    return trace
```

5.2. 在 `src/api/main.py` 中注册 raw_contents router：
```python
from src.api.routers.raw_contents import router as raw_contents_router

app.include_router(raw_contents_router)
```

**测试：** 编写 `tests/test_api_raw_contents.py`：
- 测试 `GET /api/v1/raw-contents/{id}/trace` 返回 200 + RawContentTrace 结构
- 测试 `GET /api/v1/raw-contents/99999/trace` 返回 404
- 测试响应包含 source_name、events、topic_id 字段

### Task 6: 端到端验证 [x]

6.1. 运行 `make lint` 通过
6.2. 运行 `make test` 通过
6.3. CLI 兼容性验证：
  - `uv run python -c "from src.services.topic_service import get_topic_trace, get_raw_content_trace; print('OK')"`
  - `uv run python -c "from src.schemas.topic import TopicTrace, RawContentTrace; print('OK')"`
6.4. API 端到端验证（如有测试数据）：
  - `GET /api/v1/topics/{id}/trace` 返回完整链路
  - `GET /api/v1/raw-contents/{id}/trace` 返回归属追溯

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/topics.py` 和 `src/api/routers/raw_contents.py` 只做 HTTP 参数解析和调用 service，不含业务逻辑
2. **Service 层边界：** `src/services/topic_service.py` 封装查询逻辑，接收 db_session 参数，返回 Pydantic schema，不返回 SQLAlchemy model 对象
3. **全链路 snake_case：** API JSON 字段用 snake_case，Pydantic schema 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **依赖注入模式：** Router 通过 `DbSession`（`Annotated[Session, Depends(get_db_session)]`）获取 session，传给 service
6. **扩展现有文件：** 本 Story 是在 Story 3.1 基础上扩展 topic_service.py 和 topics router，不重建

### 数据库表结构与关联关系

**全链路涉及的 6 张表及关系图：**

```
sources (1) ──── (N) raw_contents (M) ──── (N) topics (1) ──── (N) materials
                         │                        │                    │
                         └─── content_events ──────┘────────────────────┘
                              (entity_type + entity_id 多态关联)
```

**content_events 表字段：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| entity_type | String(64) | 实体类型："raw_content" / "topic" / "material" |
| entity_id | Integer | 实体 ID（指向对应表的 PK） |
| from_status | String(64) | 变更前状态，可为 NULL（首次创建时） |
| to_status | String(64) | 变更后状态 |
| timestamp | DateTime(tz) | 事件时间 |
| metadata (event_metadata) | JSON | 事件附加数据（ORM 字段名 event_metadata，DB 列名 metadata） |

**索引：** `ix_content_events_entity_type_entity_id` — (entity_type, entity_id) 联合索引

**content_events 中已知的事件类型汇总：**

| entity_type | to_status | 来源模块 | metadata 示例 |
|-------------|-----------|---------|--------------|
| raw_content | fetched | rss_fetcher / hn_fetcher | `{}` |
| raw_content | deduplicated | dedup | `{"reason": "url_duplicate", "canonical_id": 123, "similarity_score": 0.95}` |
| raw_content | clustered | clustering | `{"topic_id": 5, "reason": "cluster_assigned", "cluster_batch_id": "uuid"}` |
| topic | scored | scoring | `{"consensus_score": 8.5, "reason": "consensus_scored"}` |
| topic | classified | classifier | `{"classification": "hot", "consensus_score": 8.5}` |
| topic | processing | preprocessor | `{"reason": "wechat_translation_started"}` |
| topic | classified | browser | `{"manual_override": true, "old_classification": "warm", "new_classification": "hot"}` |
| material | draft | preprocessor / seo_title_generator | `{"topic_id": 5, "raw_content_id": 10, ...}` |
| material | needs_polish | density_checker | `{"action": "density_check", "material_id": 1, "topic_id": 5, ...}` |
| material | (current) | image_extractor | `{"action": "image_extraction", "image_count": 3, ...}` |
| material | (current) | density_checker | `{"action": "density_check", ...}` |

**materials 表关键字段（用于 trace）：**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| topic_id | FK -> topics.id | 话题外键 |
| platform | StrEnum(wechat/douyin) | 平台 |
| status | StrEnum(draft/reviewed/approved/needs_polish/published) | 状态 |
| created_at | DateTime(tz) | 创建时间 |

**ORM 注意事项：**

```python
# ContentEvent.event_metadata 的 ORM 映射：
# Python 属性名：event_metadata
# 数据库列名：metadata
# 定义：mapped_column("metadata", JSON, nullable=False, insert_default=dict)
# 访问时用 event.event_metadata，不是 event.metadata
```

### 查询模式详解

**多态关联查询模式（content_events）：**

content_events 通过 (entity_type, entity_id) 实现多态关联，不使用外键。查询时需同时指定 entity_type 和 entity_id：

```python
# 查询某个 topic 的所有事件：
select(ContentEvent).where(
    ContentEvent.entity_type == "topic",
    ContentEvent.entity_id == topic_id,
)

# 批量查询多个 raw_content 的所有事件：
select(ContentEvent).where(
    ContentEvent.entity_type == "raw_content",
    ContentEvent.entity_id.in_(rc_ids),
)
```

**通过关联表反查 topic：**

```python
# raw_content 没有直接的 topic_id 外键，
# 需要通过 topic_raw_content 关联表反查：
from src.db.models.topic import topic_raw_content

select(Topic)
    .join(topic_raw_content, Topic.id == topic_raw_content.c.topic_id)
    .where(topic_raw_content.c.raw_content_id == raw_content_id)

# topic_raw_content 是 SQLAlchemy Table 对象（非 ORM Model），
# 用 .c（columns）访问列属性
```

**按 timestamp 排序构建时间线：**

```python
# 所有事件按 timestamp ASC 排序，
# 前端据此构建时间线展示。
# 同一秒内的事件顺序由 id 保证（autoincrement）。
.order_by(ContentEvent.timestamp.asc())
```

### 现有代码模式参考

**后端代码模式（前序 Story 建立）：**
- `src/services/topic_service.py` — 已有 `list_topics()`、`get_topic_detail()`，本 Story 在此文件中新增函数
- `src/api/routers/topics.py` — 已有 `GET /topics`、`GET /topics/{id}`，本 Story 新增 `GET /topics/{id}/trace`
- `src/schemas/topic.py` — 已有 TopicListItem、TopicDetail 等，本 Story 新增 Trace 相关 schema
- `src/api/deps.py` — `DbSession = Annotated[Session, Depends(get_db_session)]`
- `src/services/dashboard_service.py` — 有 content_events 查询模式参考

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
  - `tests/test_schemas_topic_trace.py` — trace schema 序列化验证
  - `tests/test_services_topic_trace.py` — trace service 层单元测试
  - `tests/test_api_raw_contents.py` — raw_contents router 集成测试
  - `tests/test_api_topics.py` — 扩展已有测试文件，新增 trace 端点测试
- Service 层测试需创建真实 SQLite 测试数据（不 mock ORM），验证实际 SQL 查询正确性
- API 层测试使用 FastAPI TestClient + 依赖覆盖
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

**测试 fixture 要点：**

Trace service 测试需要构建完整的多表关联数据和 content_events。参考以下 fixture：

```python
@pytest.fixture
def db_with_full_trace(db_session):
    """Create test data with full processing trace:
    Source -> RawContent -> dedup events -> cluster events ->
    Topic -> score events -> classify events -> Material -> material events
    """
    # 1. Create sources
    source1 = Source(name="TechCrunch", url="https://tc.com/feed", source_type=SourceType.discovery)
    source2 = Source(name="HN", url="https://hn.com", source_type=SourceType.community)
    db_session.add_all([source1, source2])
    db_session.flush()

    # 2. Create raw_contents
    rc1 = RawContent(
        source_id=source1.id, title="AI Breakthrough", url="https://tc.com/1",
        content_text="...", status=RawContentStatus.clustered,
    )
    rc2 = RawContent(
        source_id=source2.id, title="Same AI Story", url="https://hn.com/1",
        content_text="...", status=RawContentStatus.clustered,
    )
    db_session.add_all([rc1, rc2])
    db_session.flush()

    # 3. Create fetch events
    db_session.add(ContentEvent(
        entity_type="raw_content", entity_id=rc1.id,
        from_status=None, to_status="fetched",
    ))
    db_session.add(ContentEvent(
        entity_type="raw_content", entity_id=rc2.id,
        from_status=None, to_status="fetched",
    ))

    # 4. Create cluster events
    db_session.add(ContentEvent(
        entity_type="raw_content", entity_id=rc1.id,
        from_status="fetched", to_status="clustered",
        event_metadata={"topic_id": 1, "reason": "cluster_assigned", "cluster_batch_id": "batch-001"},
    ))
    db_session.add(ContentEvent(
        entity_type="raw_content", entity_id=rc2.id,
        from_status="fetched", to_status="clustered",
        event_metadata={"topic_id": 1, "reason": "cluster_assigned", "cluster_batch_id": "batch-001"},
    ))
    db_session.flush()

    # 5. Create topic
    topic = Topic(
        consensus_score=8.5, source_count=2,
        heat_signals={"source_diversity": 0.8, "freshness": 0.6},
        classification=TopicClassification.hot,
        summary_zh="AI 重大突破",
        status=TopicStatus.classified,
    )
    db_session.add(topic)
    db_session.flush()

    # 6. Link raw_contents to topic
    db_session.execute(
        topic_raw_content.insert().values([
            {"topic_id": topic.id, "raw_content_id": rc1.id},
            {"topic_id": topic.id, "raw_content_id": rc2.id},
        ])
    )

    # 7. Create topic score event
    db_session.add(ContentEvent(
        entity_type="topic", entity_id=topic.id,
        from_status=None, to_status="scored",
        event_metadata={"consensus_score": 8.5, "reason": "consensus_scored"},
    ))

    # 8. Create topic classify event
    db_session.add(ContentEvent(
        entity_type="topic", entity_id=topic.id,
        from_status="scored", to_status="classified",
        event_metadata={"classification": "hot", "consensus_score": 8.5},
    ))

    db_session.commit()
    return db_session, topic, rc1, rc2
```

### Project Structure Notes

本 Story 创建和修改的文件对齐架构文档中的项目结构：

```
src/
├── services/
│   └── topic_service.py           # 修改：新增 get_topic_trace, get_raw_content_trace 及辅助函数
├── schemas/
│   └── topic.py                   # 修改：新增 TopicTrace, TraceStage, TraceEvent, RawContentTrace 等 schema
├── api/
│   ├── main.py                    # 修改：注册 raw_contents router
│   └── routers/
│       ├── topics.py              # 修改：新增 GET /topics/{id}/trace
│       └── raw_contents.py        # 新增：GET /raw-contents/{id}/trace

tests/
├── test_schemas_topic_trace.py    # 新增
├── test_services_topic_trace.py   # 新增
├── test_api_raw_contents.py       # 新增
├── test_api_topics.py             # 修改：新增 trace 端点测试
```

修改的现有文件：
- `src/services/topic_service.py` — 新增 trace 相关函数
- `src/schemas/topic.py` — 新增 Trace schema
- `src/api/routers/topics.py` — 新增 trace 端点
- `src/api/main.py` — 注册 raw_contents router

新增文件：
- `src/api/routers/raw_contents.py` — raw-contents trace 端点

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 5 > Story 5.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1（Service 层策略）、Decision 3（API 设计约定）、Decision 5（项目结构）
- PRD：`_bmad-output/planning-artifacts/prd.md` — FR18（完整处理链路）、FR19（原始内容归属追溯）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- Story 3.1：`_bmad-output/implementation-artifacts/3-1-topic-service-and-api.md` — topic_service 和 topics router 的基础实现
- 现有代码参考：
  - `src/services/topic_service.py` — 已有 list_topics、get_topic_detail，本 Story 扩展此文件
  - `src/api/routers/topics.py` — 已有 GET /topics、GET /topics/{id}，本 Story 扩展此文件
  - `src/schemas/topic.py` — 已有 TopicListItem 等，本 Story 扩展此文件
  - `src/db/models/content_event.py` — ContentEvent model（entity_type、entity_id 多态关联、event_metadata 映射）
  - `src/db/models/topic.py` — Topic model、topic_raw_content 关联表
  - `src/db/models/raw_content.py` — RawContent model（source 关联、status 枚举）
  - `src/db/models/material.py` — Material model（topic_id 外键、platform/status 枚举）
  - `src/db/models/source.py` — Source model（name、source_type）
  - `src/pipeline/dedup.py` — 去重事件的 metadata 结构参考
  - `src/pipeline/clustering.py` — 聚类事件的 metadata 结构参考
  - `src/pipeline/scoring.py` — 评分事件的 metadata 结构参考
  - `src/pipeline/classifier.py` — 分类事件的 metadata 结构参考
  - `src/platforms/wechat/preprocessor.py` — 素材生成事件参考
  - `src/services/dashboard_service.py` — content_events 查询模式参考
