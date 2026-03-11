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

    # Mark parent task as completed (it's a batch trigger)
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
