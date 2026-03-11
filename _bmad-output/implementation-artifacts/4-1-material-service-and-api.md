# Story 4.1: Material Service 与素材 API

Status: done

## Story

As a 开发者（Tristan），
I want 将素材生成和编辑逻辑封装为 service 层并提供 API 端点，
So that 前端可以触发各步骤生成、获取素材详情、编辑保存素材。

## Acceptance Criteria

**AC-1: Material Service — generate_material 函数**
**Given** 现有 `src/platforms/wechat/preprocessor.py` 中有 `translate_topic_to_material(session, topic_id)` 函数
**When** 调用 `generate_material(topic_id, background_session_factory)` 在后台执行
**Then** 内部调用 `translate_topic_to_material(session=session, topic_id=topic_id)` 完成翻译，返回包含 material_id 和状态的结果 dict

**AC-2: Material Service — run_seo_titles 函数**
**Given** 现有 `src/platforms/wechat/seo_title_generator.py` 中有 `generate_seo_titles(session, material_id)` 函数
**When** 调用 `run_seo_titles(material_id, background_session_factory)` 在后台执行
**Then** 内部调用 `generate_seo_titles(session=session, material_id=material_id)` 生成 SEO 标题，返回包含 titles 列表的结果 dict

**AC-3: Material Service — run_extract_images 函数**
**Given** 现有 `src/platforms/wechat/image_extractor.py` 中有 `extract_images_for_material(session, material_id)` 函数
**When** 调用 `run_extract_images(material_id, background_session_factory)` 在后台执行
**Then** 内部调用 `extract_images_for_material(session=session, material_id=material_id)` 提取配图，返回包含 image_count 的结果 dict

**AC-4: Material Service — run_density_check 函数**
**Given** 现有 `src/platforms/wechat/density_checker.py` 中有 `check_ai_density(session, material_id)` 函数
**When** 调用 `run_density_check(material_id, background_session_factory)` 在后台执行
**Then** 内部调用 `check_ai_density(session=session, material_id=material_id)` 执行浓度检测，返回包含 ai_density_score 和 status_changed 的结果 dict

**AC-5: Material Service — get_material_detail 函数**
**Given** 数据库中有指定 material_id 的素材
**When** 调用 `get_material_detail(db_session, material_id)`
**Then** 返回 MaterialDetail（含 id, topic_id, content_translated, seo_titles, images, ai_density_score, status, created_at, updated_at，以及关联 topic 基本信息）

**AC-6: Material Service — get_material_detail 找不到素材**
**Given** 数据库中不存在指定 material_id
**When** 调用 `get_material_detail(db_session, material_id)`
**Then** 返回 None

**AC-7: Material Service — update_material 函数**
**Given** 数据库中有指定 material_id 的素材
**When** 调用 `update_material(db_session, material_id, updates)`
**Then** 部分更新素材字段（content_translated、seo_titles），返回更新后的 MaterialDetail

**AC-8: Material Service — list_materials 函数**
**Given** 数据库中有素材数据
**When** 调用 `list_materials(db_session, page, page_size, status, date_from, date_to)`
**Then** 返回分页素材列表，格式：`{ data: [...], total, page, page_size }`

**AC-9: Material Pydantic Schema**
**Given** API 需要定义响应格式
**When** 查看 `src/schemas/material.py`
**Then** 定义 MaterialListItem、MaterialListResponse、MaterialDetail、MaterialUpdate、MaterialTopicInfo schema

**AC-10: Materials Router — 批量生成**
**Given** Material Service 和 Schema 已创建
**When** 发送 `POST /api/v1/materials/generate`（body: `{ topic_ids: [int] }`）
**Then** 通过 BackgroundTasks 为每个 topic_id 触发翻译，返回 `{ task_id, status: "started", topic_count }` 或 `{ task_id, status: "already_running" }`

**AC-11: Materials Router — 详情 API**
**Given** Material Service 已创建
**When** 发送 `GET /api/v1/materials/{id}`
**Then** 返回 MaterialDetail

**AC-12: Materials Router — 详情 404**
**Given** 指定 material_id 不存在
**When** 发送 `GET /api/v1/materials/{id}`
**Then** 返回 404 错误

**AC-13: Materials Router — 部分更新**
**Given** Material Service 已创建
**When** 发送 `PATCH /api/v1/materials/{id}`（body: MaterialUpdate）
**Then** 部分更新素材字段，返回更新后的 MaterialDetail

**AC-14: Materials Router — SEO 标题生成**
**Given** Material Service 已创建
**When** 发送 `POST /api/v1/materials/{id}/seo-titles`
**Then** 通过 BackgroundTasks 触发 SEO 标题生成，返回 `{ task_id, status: "started" }`

**AC-15: Materials Router — 配图提取**
**Given** Material Service 已创建
**When** 发送 `POST /api/v1/materials/{id}/extract-images`
**Then** 通过 BackgroundTasks 触发配图提取，返回 `{ task_id, status: "started" }`

**AC-16: Materials Router — 浓度检测**
**Given** Material Service 已创建
**When** 发送 `POST /api/v1/materials/{id}/density-check`
**Then** 通过 BackgroundTasks 触发浓度检测，返回 `{ task_id, status: "started" }`

**AC-17: Materials Router — 列表 API**
**Given** Material Service 已创建
**When** 发送 `GET /api/v1/materials`（支持 query params 筛选/分页）
**Then** 返回分页素材列表

**AC-18: Router 注册**
**Given** Materials Router 已创建
**When** 启动 FastAPI 应用
**Then** `/api/v1/materials` 端点出现在 OpenAPI 文档中

**AC-19: CLI 兼容性**
**Given** 现有 CLI 命令正常运行
**When** 完成所有修改后
**Then** 现有 CLI 命令（make translate, make seo-titles 等）功能不受影响

## Tasks / Subtasks

### Task 1: 创建 Material Pydantic Schema [AC-9] [x]

1.1. 创建 `src/schemas/material.py`：

```python
from datetime import datetime
from pydantic import BaseModel


class MaterialTopicInfo(BaseModel):
    """Topic basic info embedded in material detail."""
    id: int
    consensus_score: float
    classification: str
    source_count: int
    summary_zh: str | None


class MaterialListItem(BaseModel):
    """Single material item in list response."""
    id: int
    topic_id: int
    platform: str
    content_translated_preview: str | None  # first 100 chars
    seo_titles: list[str] | None
    images_count: int
    ai_density_score: float | None
    status: str
    created_at: datetime
    updated_at: datetime


class MaterialListResponse(BaseModel):
    """Paginated material list response."""
    data: list[MaterialListItem]
    total: int
    page: int
    page_size: int


class MaterialDetail(BaseModel):
    """Full material detail with topic info."""
    id: int
    topic_id: int
    platform: str
    content_translated: str | None
    seo_titles: list[str] | None
    images: list[dict] | None  # [{original_url, local_path, filename}]
    ai_density_score: float | None
    personal_comment: str | None
    wave_number: int
    status: str
    created_at: datetime
    updated_at: datetime
    topic: MaterialTopicInfo | None


class MaterialUpdate(BaseModel):
    """Partial update for material fields."""
    content_translated: str | None = None
    seo_titles: list[str] | None = None
    personal_comment: str | None = None


class GenerateMaterialRequest(BaseModel):
    """Request body for POST /materials/generate."""
    topic_ids: list[int]


class MaterialTaskResponse(BaseModel):
    """Response for background task trigger endpoints."""
    task_id: str
    status: str  # "started" | "already_running"
    topic_count: int | None = None
```

**测试：** 编写 `tests/test_schemas_material.py`：
- 测试 MaterialListItem 序列化/反序列化
- 测试 MaterialDetail 包含 topic 字段
- 测试 MaterialUpdate 部分字段可选
- 测试 GenerateMaterialRequest 验证 topic_ids 非空
- 测试 MaterialTaskResponse 字段验证

### Task 2: 创建 Material Service — get_material_detail [AC-5, AC-6] [x]

2.1. 创建 `src/services/material_service.py`：

```python
from datetime import datetime

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.material import Material
from src.db.models.topic import Topic
from src.schemas.material import (
    MaterialDetail,
    MaterialListItem,
    MaterialListResponse,
    MaterialTopicInfo,
    MaterialUpdate,
)


def get_material_detail(db: Session, material_id: int) -> MaterialDetail | None:
    """Get full material detail including associated topic info.

    Args:
        db: SQLAlchemy session.
        material_id: Material primary key.

    Returns:
        MaterialDetail or None if not found.
    """
    material = db.get(Material, material_id)
    if not material:
        return None

    return _material_to_detail(material)


def _material_to_detail(material: Material) -> MaterialDetail:
    """Convert a Material ORM object to MaterialDetail schema."""
    # Load topic info via relationship
    topic_info = None
    if material.topic:
        topic_info = MaterialTopicInfo(
            id=material.topic.id,
            consensus_score=material.topic.consensus_score,
            classification=material.topic.classification.value,
            source_count=material.topic.source_count,
            summary_zh=material.topic.summary_zh,
        )

    return MaterialDetail(
        id=material.id,
        topic_id=material.topic_id,
        platform=material.platform.value,
        content_translated=material.content_translated,
        seo_titles=material.seo_titles,
        images=material.images,
        ai_density_score=material.ai_density_score,
        personal_comment=material.personal_comment,
        wave_number=material.wave_number,
        status=material.status.value,
        created_at=material.created_at,
        updated_at=material.updated_at,
        topic=topic_info,
    )
```

**关键 SQLAlchemy 查询说明：**
- `db.get(Material, material_id)` — 主键查询，先检查 identity map 缓存
- `material.topic` — 通过 `relationship("Topic")` 懒加载（默认 `lazy="select"`），首次访问时触发 SELECT
- Material model 上 `topic = relationship("Topic")` 已定义

**测试：** 编写 `tests/test_services_material.py`：
- 使用 SQLite 内存数据库 + fixture 创建 Material 和 Topic 测试数据
- 测试 `get_material_detail(db, existing_id)` 返回 MaterialDetail，包含 topic 信息
- 测试 `get_material_detail(db, nonexistent_id)` 返回 None
- 测试 topic 信息正确来自 Topic 表

### Task 3: 创建 Material Service — list_materials [AC-8] [x]

3.1. 在 `src/services/material_service.py` 中新增：

```python
def list_materials(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> MaterialListResponse:
    """List materials with pagination and filtering.

    Args:
        db: SQLAlchemy session.
        page: Page number (1-based).
        page_size: Items per page (max 100).
        status: Filter by material status.
        date_from: Filter materials created from this datetime.
        date_to: Filter materials created until this datetime.
    """
    page_size = min(page_size, 100)

    # Build base query
    base_query = select(Material)

    # Apply filters
    if status:
        base_query = base_query.where(Material.status == status)
    if date_from:
        base_query = base_query.where(Material.created_at >= date_from)
    if date_to:
        base_query = base_query.where(Material.created_at <= date_to)

    # Count total
    count_query = select(func.count()).select_from(base_query.subquery())
    total = db.scalar(count_query) or 0

    # Sort by created_at desc (newest first)
    base_query = base_query.order_by(Material.created_at.desc())

    # Apply pagination
    offset = (page - 1) * page_size
    base_query = base_query.offset(offset).limit(page_size)

    # Execute
    materials = db.scalars(base_query).all()

    items = [_material_to_list_item(m) for m in materials]

    return MaterialListResponse(
        data=items,
        total=total,
        page=page,
        page_size=page_size,
    )


def _material_to_list_item(material: Material) -> MaterialListItem:
    """Convert a Material ORM object to MaterialListItem schema."""
    preview = None
    if material.content_translated:
        preview = material.content_translated[:100]
        if len(material.content_translated) > 100:
            preview += "..."

    images_count = len(material.images) if material.images else 0

    return MaterialListItem(
        id=material.id,
        topic_id=material.topic_id,
        platform=material.platform.value,
        content_translated_preview=preview,
        seo_titles=material.seo_titles,
        images_count=images_count,
        ai_density_score=material.ai_density_score,
        status=material.status.value,
        created_at=material.created_at,
        updated_at=material.updated_at,
    )
```

**查询模式：** 同 Topic Service 的分页查询两次查询模式（先 count 再 fetch）。

**测试：** 在 `tests/test_services_material.py` 中新增：
- 测试 `list_materials(db)` 默认分页返回正确结构
- 测试 `list_materials(db, status="draft")` 筛选 draft 状态
- 测试 `list_materials(db, date_from=..., date_to=...)` 时间范围筛选
- 测试分页：page=1, page_size=2 时只返回 2 条，total 正确
- 测试 `_material_to_list_item` 的 content_translated_preview 截断逻辑
- 测试 images_count 计算正确

### Task 4: 创建 Material Service — update_material [AC-7] [x]

4.1. 在 `src/services/material_service.py` 中新增：

```python
def update_material(
    db: Session,
    material_id: int,
    updates: MaterialUpdate,
) -> MaterialDetail | None:
    """Partially update material fields.

    Args:
        db: SQLAlchemy session.
        material_id: Material primary key.
        updates: Fields to update (only non-None fields are applied).

    Returns:
        Updated MaterialDetail or None if not found.
    """
    material = db.get(Material, material_id)
    if not material:
        return None

    # Apply only provided (non-None) fields
    update_data = updates.model_dump(exclude_none=True)
    for field_name, value in update_data.items():
        setattr(material, field_name, value)

    db.flush()

    logger.info("Material {} 更新字段: {}", material_id, list(update_data.keys()))
    return _material_to_detail(material)
```

**关键点：**
- `updates.model_dump(exclude_none=True)` — 只取用户明确传入的字段，`None` 值视为"未提供"而非"清空"
- `setattr(material, field_name, value)` — 动态设置 ORM 属性
- `db.flush()` — 将变更写入数据库但不 commit，由 router 的 session 生命周期控制 commit
- Router 层的 `get_db_session` 依赖在请求结束时 close session，对于 POST/PATCH 请求需要在 service 或 router 中 commit

**测试：** 在 `tests/test_services_material.py` 中新增：
- 测试 `update_material(db, id, MaterialUpdate(content_translated="新内容"))` 更新成功
- 测试 `update_material(db, id, MaterialUpdate(seo_titles=["标题1"]))` 更新 seo_titles
- 测试 `update_material(db, nonexistent_id, ...)` 返回 None
- 测试只更新传入的字段，其他字段不变

### Task 5: 创建 Material Service — 后台任务函数 [AC-1, AC-2, AC-3, AC-4] [x]

5.1. 在 `src/services/material_service.py` 中新增后台任务执行函数：

**核心设计：** 后台任务函数需要使用独立 session（请求结束后 FastAPI Depends session 已关闭），参照 pipeline service 的 `_execute_step_background` 模式。

```python
import time

def generate_material_background(topic_id: int, task_id: str) -> None:
    """Background task: translate topic to material with its own session.

    Called by router via BackgroundTasks. Creates its own session because
    the request-scoped session is closed by the time this runs.
    """
    from src.api.tasks import set_task_status
    from src.db.session import get_db_session
    from src.platforms.wechat.preprocessor import translate_topic_to_material

    gen = get_db_session()
    session = next(gen)
    try:
        start = time.monotonic()
        material = translate_topic_to_material(session=session, topic_id=topic_id)
        session.commit()
        duration = round(time.monotonic() - start, 2)

        if material:
            set_task_status(
                task_id,
                status="completed",
                result={
                    "material_id": material.id,
                    "topic_id": topic_id,
                    "duration_seconds": duration,
                },
            )
            logger.info("后台翻译完成: topic_id={}, material_id={}", topic_id, material.id)
        else:
            set_task_status(
                task_id,
                status="failed",
                error=f"translate_topic_to_material returned None for topic_id={topic_id}",
            )
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("后台翻译失败: topic_id={}, error={}", topic_id, exc)
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


def run_seo_titles_background(material_id: int, task_id: str) -> None:
    """Background task: generate SEO titles with its own session."""
    from src.api.tasks import set_task_status
    from src.db.session import get_db_session
    from src.platforms.wechat.seo_title_generator import generate_seo_titles

    gen = get_db_session()
    session = next(gen)
    try:
        start = time.monotonic()
        result = generate_seo_titles(session=session, material_id=material_id)
        session.commit()
        duration = round(time.monotonic() - start, 2)

        set_task_status(
            task_id,
            status="completed",
            result={
                "material_id": result.material_id,
                "titles": result.titles,
                "duration_seconds": duration,
            },
        )
        logger.info("SEO 标题生成完成: material_id={}, titles={}", material_id, len(result.titles))
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("SEO 标题生成失败: material_id={}, error={}", material_id, exc)
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


def run_extract_images_background(material_id: int, task_id: str) -> None:
    """Background task: extract images with its own session."""
    from src.api.tasks import set_task_status
    from src.db.session import get_db_session
    from src.platforms.wechat.image_extractor import extract_images_for_material

    gen = get_db_session()
    session = next(gen)
    try:
        start = time.monotonic()
        result = extract_images_for_material(session=session, material_id=material_id)
        session.commit()
        duration = round(time.monotonic() - start, 2)

        set_task_status(
            task_id,
            status="completed",
            result={
                "material_id": material_id,
                "image_count": result.image_count,
                "skipped_count": result.skipped_count,
                "duration_seconds": duration,
            },
        )
        logger.info("配图提取完成: material_id={}, images={}", material_id, result.image_count)
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("配图提取失败: material_id={}, error={}", material_id, exc)
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


def run_density_check_background(material_id: int, task_id: str) -> None:
    """Background task: check AI density with its own session."""
    from src.api.tasks import set_task_status
    from src.db.session import get_db_session
    from src.platforms.wechat.density_checker import check_ai_density

    gen = get_db_session()
    session = next(gen)
    try:
        start = time.monotonic()
        result = check_ai_density(session=session, material_id=material_id)
        session.commit()
        duration = round(time.monotonic() - start, 2)

        set_task_status(
            task_id,
            status="completed",
            result={
                "material_id": result.material_id,
                "ai_density_score": result.ai_density_score,
                "status_changed": result.status_changed,
                "duration_seconds": duration,
            },
        )
        logger.info("浓度检测完成: material_id={}, score={}", material_id, result.ai_density_score)
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("浓度检测失败: material_id={}, error={}", material_id, exc)
    finally:
        try:
            next(gen)
        except StopIteration:
            pass
```

**后台任务 Session 管理模式（与 pipeline router 一致）：**

```
请求进入 → trigger endpoint → 创建 task_id → set_task_status("running")
                             → background_tasks.add_task(xxx_background, id, task_id)
                             → 返回 {"task_id": ..., "status": "started"}
请求结束 → FastAPI Depends session 关闭

后台任务执行 → xxx_background()
             → 通过 src.db.session.get_db_session() 获取新 session
             → 调用现有 wechat 模块函数（传入 session）
             → session.commit()
             → set_task_status("completed", result=...) 更新状态
             → session 在 finally 中关闭
```

**关键注意事项：**
- 所有现有 wechat 模块函数遵循 `session=None` 模式：传入 session 时不自行 commit/rollback/close
- 后台函数传入 session 后需要在调用成功后 `session.commit()`
- `translate_topic_to_material` 内部会 `session.flush()` 但不 commit（当 session 由外部传入时）
- `generate_seo_titles`、`extract_images_for_material`、`check_ai_density` 同理
- 异常时 `session.rollback()`，finally 中关闭 generator

**测试：** 在 `tests/test_services_material.py` 中新增：
- 测试 `generate_material_background` — mock `translate_topic_to_material`，验证 `set_task_status` 被调用（completed）
- 测试 `generate_material_background` 异常场景 — mock 抛出异常，验证 `set_task_status("failed")` 被调用
- 测试 `run_seo_titles_background` — mock `generate_seo_titles`，验证结果
- 测试 `run_extract_images_background` — mock `extract_images_for_material`，验证结果
- 测试 `run_density_check_background` — mock `check_ai_density`，验证结果

### Task 6: 创建 Materials Router [AC-10, AC-11, AC-12, AC-13, AC-14, AC-15, AC-16, AC-17] [x]

6.1. 创建 `src/api/routers/materials.py`：

```python
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from src.api.deps import DbSession
from src.api.tasks import generate_task_id, is_step_running, set_task_status
from src.schemas.material import (
    GenerateMaterialRequest,
    MaterialDetail,
    MaterialListResponse,
    MaterialTaskResponse,
    MaterialUpdate,
)
from src.services.material_service import (
    generate_material_background,
    get_material_detail,
    list_materials,
    run_density_check_background,
    run_extract_images_background,
    run_seo_titles_background,
    update_material,
)

router = APIRouter(prefix="/api/v1/materials", tags=["materials"])


@router.get("", response_model=MaterialListResponse)
def get_materials(
    db: DbSession,
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page"),
    status: str | None = Query(default=None, description="Filter by status"),
    date_from: datetime | None = Query(default=None, description="Filter from datetime (ISO 8601)"),
    date_to: datetime | None = Query(default=None, description="Filter to datetime (ISO 8601)"),
) -> MaterialListResponse:
    """List materials with pagination and filtering."""
    return list_materials(
        db,
        page=page,
        page_size=page_size,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/{material_id}", response_model=MaterialDetail)
def get_material(db: DbSession, material_id: int) -> MaterialDetail:
    """Get material detail by ID."""
    detail = get_material_detail(db, material_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Material {material_id} not found")
    return detail


@router.patch("/{material_id}", response_model=MaterialDetail)
def patch_material(
    db: DbSession,
    material_id: int,
    updates: MaterialUpdate,
) -> MaterialDetail:
    """Partially update material fields."""
    result = update_material(db, material_id, updates)
    if not result:
        raise HTTPException(status_code=404, detail=f"Material {material_id} not found")
    db.commit()
    return result


@router.post("/generate", response_model=MaterialTaskResponse)
def trigger_generate(
    body: GenerateMaterialRequest,
    background_tasks: BackgroundTasks,
) -> MaterialTaskResponse:
    """Trigger material generation (translation) for one or more topics."""
    if not body.topic_ids:
        raise HTTPException(status_code=400, detail="topic_ids cannot be empty")

    # Check if generate step is already running
    running, existing_task_id = is_step_running("material_generate")
    if running and existing_task_id:
        return MaterialTaskResponse(
            task_id=existing_task_id,
            status="already_running",
            topic_count=len(body.topic_ids),
        )

    task_id = generate_task_id("material_generate")
    set_task_status(task_id, status="running", step="material_generate")

    # Add one background task per topic_id
    for topic_id in body.topic_ids:
        per_topic_task_id = generate_task_id(f"material_generate_topic_{topic_id}")
        set_task_status(per_topic_task_id, status="running", step=f"material_generate_topic_{topic_id}")
        background_tasks.add_task(generate_material_background, topic_id, per_topic_task_id)

    # The parent task will be marked completed when all subtasks finish
    # For simplicity, mark parent as completed immediately (it's a batch trigger)
    set_task_status(
        task_id,
        status="completed",
        result={"topic_ids": body.topic_ids, "topic_count": len(body.topic_ids)},
    )

    return MaterialTaskResponse(
        task_id=task_id,
        status="started",
        topic_count=len(body.topic_ids),
    )


@router.post("/{material_id}/seo-titles", response_model=MaterialTaskResponse)
def trigger_seo_titles(
    material_id: int,
    background_tasks: BackgroundTasks,
) -> MaterialTaskResponse:
    """Trigger SEO title generation for a material."""
    step_name = f"seo_titles_{material_id}"
    running, existing_task_id = is_step_running(step_name)
    if running and existing_task_id:
        return MaterialTaskResponse(task_id=existing_task_id, status="already_running")

    task_id = generate_task_id(step_name)
    set_task_status(task_id, status="running", step=step_name)
    background_tasks.add_task(run_seo_titles_background, material_id, task_id)
    return MaterialTaskResponse(task_id=task_id, status="started")


@router.post("/{material_id}/extract-images", response_model=MaterialTaskResponse)
def trigger_extract_images(
    material_id: int,
    background_tasks: BackgroundTasks,
) -> MaterialTaskResponse:
    """Trigger image extraction for a material."""
    step_name = f"extract_images_{material_id}"
    running, existing_task_id = is_step_running(step_name)
    if running and existing_task_id:
        return MaterialTaskResponse(task_id=existing_task_id, status="already_running")

    task_id = generate_task_id(step_name)
    set_task_status(task_id, status="running", step=step_name)
    background_tasks.add_task(run_extract_images_background, material_id, task_id)
    return MaterialTaskResponse(task_id=task_id, status="started")


@router.post("/{material_id}/density-check", response_model=MaterialTaskResponse)
def trigger_density_check(
    material_id: int,
    background_tasks: BackgroundTasks,
) -> MaterialTaskResponse:
    """Trigger AI density check for a material."""
    step_name = f"density_check_{material_id}"
    running, existing_task_id = is_step_running(step_name)
    if running and existing_task_id:
        return MaterialTaskResponse(task_id=existing_task_id, status="already_running")

    task_id = generate_task_id(step_name)
    set_task_status(task_id, status="running", step=step_name)
    background_tasks.add_task(run_density_check_background, material_id, task_id)
    return MaterialTaskResponse(task_id=task_id, status="started")
```

**关键设计决策：**
- `POST /generate` 不注入 DbSession — 后台任务需要自己的 session
- `POST /{id}/seo-titles`、`/{id}/extract-images`、`/{id}/density-check` 同理不注入 DbSession
- `GET`、`PATCH` 端点注入 DbSession，同步操作
- `PATCH` 端点在 service 调用后需要 `db.commit()`
- 防重复：每个后台操作用 `is_step_running(step_name)` 检查，step_name 包含 material_id 确保不同素材可并行处理
- 批量生成（generate）为每个 topic_id 创建独立后台任务

6.2. 在 `src/api/main.py` 中注册 materials router：
```python
from src.api.routers.materials import router as materials_router

app.include_router(materials_router)
```

**测试：** 编写 `tests/test_api_materials.py`：
- 使用 FastAPI TestClient + 依赖覆盖
- 测试 `GET /api/v1/materials` 返回 200 + 正确分页 JSON 结构
- 测试 `GET /api/v1/materials?status=draft` 筛选生效
- 测试 `GET /api/v1/materials/{id}` 返回 200 + MaterialDetail 结构
- 测试 `GET /api/v1/materials/99999` 返回 404
- 测试 `PATCH /api/v1/materials/{id}` 部分更新成功
- 测试 `PATCH /api/v1/materials/99999` 返回 404
- 测试 `POST /api/v1/materials/generate` 返回 200 + MaterialTaskResponse
- 测试 `POST /api/v1/materials/generate` 空 topic_ids 返回 400
- 测试 `POST /api/v1/materials/{id}/seo-titles` 返回 200 + MaterialTaskResponse
- 测试 `POST /api/v1/materials/{id}/extract-images` 返回 200 + MaterialTaskResponse
- 测试 `POST /api/v1/materials/{id}/density-check` 返回 200 + MaterialTaskResponse
- 测试重复触发返回 `already_running`（mock `is_step_running` 返回 True）
- 注意：后台任务测试中 mock 后台函数避免实际执行 LLM 调用

### Task 7: 注册 Router 并端到端验证 [AC-18, AC-19] [x]

7.1. 确认 `src/api/main.py` 已包含 materials router（Task 6.2 完成）

7.2. 端到端验证流程：
  - 运行 `make lint` 通过
  - 运行 `make test` 通过
  - Terminal: `make dev-api`
  - 访问 `http://localhost:8000/docs` 确认 materials 端点出现在 OpenAPI 文档
  - `GET /api/v1/materials` 返回正确分页结构（数据库为空时返回 `{ data: [], total: 0, page: 1, page_size: 20 }`）
  - `GET /api/v1/materials/1` 返回 404（无数据时）

7.3. CLI 兼容性验证：
  - `uv run python -c "from src.platforms.wechat.preprocessor import translate_topic_to_material; print('OK')"`
  - `uv run python -c "from src.platforms.wechat.seo_title_generator import generate_seo_titles; print('OK')"`
  - `uv run python -c "from src.platforms.wechat.image_extractor import extract_images_for_material; print('OK')"`
  - `uv run python -c "from src.platforms.wechat.density_checker import check_ai_density; print('OK')"`
  - `uv run python -c "from src.services.material_service import get_material_detail, list_materials; print('OK')"`

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/materials.py` 只做 HTTP 参数解析、触发后台任务、调用 service 获取数据。不含业务逻辑
2. **Service 层边界：** `src/services/material_service.py` 封装素材查询和后台任务调度。同步查询函数接收 db_session 参数，返回 Pydantic schema。后台任务函数自行管理 session
3. **全链路 snake_case：** API JSON 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **后台任务独立 session：** 后台任务函数通过 `src.db.session.get_db_session()` 获取独立 session（不是 `src.api.deps.get_db_session`）
6. **不修改现有 wechat 模块：** Service 层是包装层，调用现有函数，不改动 `src/platforms/wechat/` 目录下的任何文件

### 现有 wechat 模块函数签名一览

| 函数 | 模块 | 签名 | 返回类型 |
|------|------|------|---------|
| `translate_topic_to_material` | `src.platforms.wechat.preprocessor` | `(session=None, topic_id=0, raw_content_id=None) -> Material \| None` | Material ORM 对象或 None |
| `translate_selected_topics` | `src.platforms.wechat.preprocessor` | `(session=None, limit=None) -> TranslateBatchResult` | TranslateBatchResult(translated_count, skipped_count, error_count, errors) |
| `generate_seo_titles` | `src.platforms.wechat.seo_title_generator` | `(session=None, material_id=None, topic_id=None, num_titles=3) -> SEOTitleResult` | SEOTitleResult(material_id, titles) |
| `extract_images_for_material` | `src.platforms.wechat.image_extractor` | `(session=None, material_id=None, topic_id=None, output_dir=DEFAULT) -> ImageExtractResult` | ImageExtractResult(image_count, skipped_count, error_count, images) |
| `check_ai_density` | `src.platforms.wechat.density_checker` | `(session=None, material_id=None, topic_id=None) -> DensityCheckResult` | DensityCheckResult(material_id, ai_density_score, status_changed) |

**Session 管理模式（所有函数统一）：**
- `session=None` 时函数自行创建 session，自行 commit/rollback/close
- `session=<传入值>` 时函数不 commit/rollback/close，由调用方控制事务
- 因此后台任务函数传入 session 后，必须在调用成功后手动 `session.commit()`

**翻译函数特殊逻辑：**
- `translate_topic_to_material` 要求 Topic 状态为 `selected`，否则返回 None 并跳过
- 翻译过程会将 Topic 状态改为 `processing`（`session.flush()`）
- 翻译成功后创建 Material（status=draft）并记录 ContentEvent
- 返回的是 Material ORM 对象（后台任务函数需要从中提取 `material.id`）

**SEO 标题函数特殊逻辑：**
- 要求 Material 状态为 `draft`，否则抛出 SEOTitleGenerationError
- 要求 `content_translated` 非空
- 调用 LLM 生成标题后，直接更新 `material.seo_titles` 字段（JSON 数组）
- 记录 ContentEvent

**配图提取函数特殊逻辑：**
- 通过 `material.topic_id` 关联 RawContent 获取原文 URL
- 抓取页面、解析图片、下载到本地 `output/images/{material_id}/` 目录
- 更新 `material.images` 字段（JSON 数组，每个元素含 original_url、local_path、filename）
- 记录 ContentEvent
- 不涉及 LLM 调用，但涉及 HTTP 请求（抓取页面和下载图片）

**浓度检测函数特殊逻辑：**
- 要求 Material 状态为 `draft`，否则抛出 DensityCheckError
- 要求 `content_translated` 非空
- 调用 LLM 返回 0-100 整数评分
- 评分 >= 20（DENSITY_THRESHOLD）时将 Material 状态改为 `needs_polish`
- 更新 `material.ai_density_score` 字段
- 记录 ContentEvent

### Material Model 字段

| 字段 | 类型 | 说明 |
|------|------|------|
| id | Integer PK | 自增主键 |
| topic_id | FK → topics.id | 关联话题 |
| platform | StrEnum(wechat/douyin) | 平台，存储为 VARCHAR |
| content_translated | Text | 翻译后的中文内容，可为 NULL |
| seo_titles | JSON | SEO 候选标题列表（JSON 数组），可为 NULL |
| images | JSON | 配图信息列表（JSON 数组），可为 NULL |
| ai_density_score | Float | AI 浓度评分（0-100），可为 NULL |
| personal_comment | Text | 个人评论，可为 NULL |
| wave_number | Integer | 批次号，默认 1 |
| status | StrEnum(draft/reviewed/approved/needs_polish/published) | 状态 |
| created_at | DateTime(tz) | 创建时间 |
| updated_at | DateTime(tz) | 更新时间 |

**ORM 关系：**
```python
topic = relationship("Topic")  # 默认 lazy="select"
```

**索引：**
- `ix_materials_status` — status 列索引
- `ix_materials_platform` — platform 列索引

### API tasks.py 接口（已有骨架）

`src/api/tasks.py` 提供以下接口（Story 1.1 已创建）：

```python
def generate_task_id(step: str) -> str
def get_task_status(task_id: str) -> dict | None
def set_task_status(task_id: str, status: str, *, step: str | None = None,
                    result: dict | None = None, error: str | None = None) -> None
def is_step_running(step: str) -> tuple[bool, str | None]
def get_all_step_statuses() -> dict[str, dict]
```

**使用方式（与 pipeline router 一致）：**
- 触发时：`generate_task_id(step_name)` → `set_task_status(task_id, "running", step=step_name)`
- 后台任务完成：`set_task_status(task_id, "completed", result=...)`
- 后台任务失败：`set_task_status(task_id, "failed", error=...)`
- 防重复：`is_step_running(step_name)` — step_name 包含 material_id 确保不同素材可并行

### 后台任务 Session 管理要点

与 Pipeline Router 完全一致的模式：

```
请求进入 → trigger endpoint → 创建 task_id → set_task_status("running")
                             → background_tasks.add_task(xxx_background, id, task_id)
                             → 返回 {"task_id": ..., "status": "started"}
请求结束 → FastAPI Depends session 关闭

后台任务执行 → xxx_background()
             → 通过 src.db.session.get_db_session() 获取新 session
             → 调用现有 wechat 模块函数（传入 session）
             → session.commit()
             → set_task_status("completed", result=...) 更新状态
             → session 在 finally 中通过 generator close
```

注意使用 `src.db.session.get_db_session()`（不是 `src.api.deps.get_db_session`），后者是 FastAPI Depends 包装。

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0（BackgroundTasks）
- SQLAlchemy 2.0 风格（select()，db.scalars()，db.get()）
- Pydantic v2（BaseModel, model_dump）

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_schemas_material.py` — schema 序列化验证
  - `tests/test_services_material.py` — service 层单元测试（后台任务函数 mock 底层 wechat 模块函数）
  - `tests/test_api_materials.py` — API 端点集成测试（FastAPI TestClient）
- Service 层测试：
  - 同步查询函数（get_material_detail、list_materials、update_material）使用 SQLite 内存数据库 + fixture 创建真实测试数据
  - 后台任务函数（xxx_background）mock 底层 wechat 模块函数和 db session，验证 task_status 更新逻辑
- API 层测试使用 FastAPI TestClient + 依赖覆盖
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

**测试 fixture 要点：**

Service 层测试需要构建 Material + Topic 关联数据：

```python
@pytest.fixture
def db_with_materials(db_session):
    """Create test data with materials and topics."""
    # 1. Create topic
    topic = Topic(
        consensus_score=8.5,
        source_count=2,
        heat_signals={"source_diversity": 0.8},
        classification=TopicClassification.hot,
        summary_zh="AI 技术突破...",
        status=TopicStatus.selected,
    )
    db_session.add(topic)
    db_session.flush()

    # 2. Create material
    material = Material(
        topic_id=topic.id,
        platform=MaterialPlatform.wechat,
        content_translated="翻译后的中文内容...",
        seo_titles=["AI 标题1", "AI 标题2"],
        images=[{"original_url": "https://example.com/img.jpg", "local_path": "output/images/1/abc.jpg", "filename": "abc.jpg"}],
        ai_density_score=15.0,
        status=MaterialStatus.draft,
    )
    db_session.add(material)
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
│   ├── topic_service.py           # 已存在（Story 3.1）
│   └── material_service.py        # 新增：素材查询/更新 + 后台任务调度
├── schemas/
│   ├── dashboard.py               # 已存在（Story 1.3）
│   ├── pipeline.py                # 已存在（Story 2.1）
│   ├── topic.py                   # 已存在（Story 3.1）
│   └── material.py                # 新增：MaterialDetail, MaterialUpdate, MaterialListItem 等
├── api/
│   ├── main.py                    # 修改：注册 materials router
│   └── routers/
│       ├── dashboard.py           # 已存在（Story 1.3）
│       ├── pipeline.py            # 已存在（Story 2.1）
│       ├── topics.py              # 已存在（Story 3.1）
│       └── materials.py           # 新增：GET/PATCH /materials, POST /generate, POST /seo-titles 等

tests/
├── test_schemas_material.py       # 新增
├── test_services_material.py      # 新增
├── test_api_materials.py          # 新增
```

修改的现有文件：
- `src/api/main.py` — 添加 materials router 注册

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 4 > Story 4.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1（Service 层策略）、Decision 2（异步任务管理）、Decision 3（API 设计约定）、Decision 5（项目结构）
- PRD：`_bmad-output/planning-artifacts/prd.md` — FR9（选取话题）、FR10（翻译改写）、FR11（SEO 标题）、FR12（配图提取）、FR13（浓度检测）、FR14（素材预览）、FR15（手动编辑）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- Story 1.1：`_bmad-output/implementation-artifacts/1-1-fastapi-app-entry-and-infrastructure.md` — 后端基础设施模式、tasks.py 接口
- Story 2.1：`_bmad-output/implementation-artifacts/2-1-pipeline-service-and-api.md` — BackgroundTasks 模式参考（`_execute_step_background` 独立 session 模式）
- Story 3.1：`_bmad-output/implementation-artifacts/3-1-topic-service-and-api.md` — Service + Router + Schema 模式参考（分页查询、DbSession 注入）
- 现有代码参考：
  - `src/api/main.py` — FastAPI app 入口、router 注册模式
  - `src/api/deps.py` — 依赖注入模式（DbSession）
  - `src/api/tasks.py` — 后台任务状态管理（generate_task_id、set_task_status、is_step_running）
  - `src/db/models/material.py` — Material model（MaterialStatus、MaterialPlatform 枚举、topic relationship）
  - `src/db/models/topic.py` — Topic model（TopicStatus 枚举、用于 translate 前置条件检查）
  - `src/platforms/wechat/preprocessor.py` — translate_topic_to_material() 函数签名和 TranslateBatchResult
  - `src/platforms/wechat/seo_title_generator.py` — generate_seo_titles() 函数签名和 SEOTitleResult
  - `src/platforms/wechat/image_extractor.py` — extract_images_for_material() 函数签名和 ImageExtractResult
  - `src/platforms/wechat/density_checker.py` — check_ai_density() 函数签名和 DensityCheckResult
  - `src/services/pipeline_service.py` — 后台任务 session 管理模式参照
  - `src/api/routers/pipeline.py` — 后台任务触发 + 防重复模式参照
  - `src/services/topic_service.py` — Service 层分页查询模式参照
  - `src/api/routers/topics.py` — Router 参数校验 + DbSession 注入模式参照
