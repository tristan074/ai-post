import time
from datetime import datetime

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.material import Material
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

    logger.info("Material {} updated fields: {}", material_id, list(update_data.keys()))
    return _material_to_detail(material)


# --- Background task functions ---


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
            logger.info("Background translate done: topic_id={}, material_id={}", topic_id, material.id)
        else:
            set_task_status(
                task_id,
                status="failed",
                error=f"translate_topic_to_material returned None for topic_id={topic_id}",
            )
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("Background translate failed: topic_id={}, error={}", topic_id, exc)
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
        logger.info("SEO titles done: material_id={}, count={}", material_id, len(result.titles))
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("SEO titles failed: material_id={}, error={}", material_id, exc)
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
        logger.info("Image extraction done: material_id={}, images={}", material_id, result.image_count)
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("Image extraction failed: material_id={}, error={}", material_id, exc)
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
        logger.info("Density check done: material_id={}, score={}", material_id, result.ai_density_score)
    except Exception as exc:
        session.rollback()
        set_task_status(task_id, status="failed", error=str(exc))
        logger.error("Density check failed: material_id={}, error={}", material_id, exc)
    finally:
        try:
            next(gen)
        except StopIteration:
            pass


# --- Internal helpers ---


def _material_to_detail(material: Material) -> MaterialDetail:
    """Convert a Material ORM object to MaterialDetail schema."""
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
