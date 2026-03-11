from datetime import UTC, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api.main import app
from src.schemas.material import (
    MaterialDetail,
    MaterialListItem,
    MaterialListResponse,
    MaterialTopicInfo,
)

client = TestClient(app)

NOW = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC)

MOCK_TOPIC_INFO = MaterialTopicInfo(
    id=10,
    consensus_score=8.5,
    classification="hot",
    source_count=2,
    summary_zh="AI 技术突破",
)

MOCK_DETAIL = MaterialDetail(
    id=1,
    topic_id=10,
    platform="wechat",
    content_translated="翻译后的内容",
    seo_titles=["标题1", "标题2"],
    images=[{"original_url": "https://example.com/img.jpg", "local_path": "out/1/img.jpg", "filename": "img.jpg"}],
    ai_density_score=15.0,
    personal_comment=None,
    wave_number=1,
    status="draft",
    created_at=NOW,
    updated_at=NOW,
    topic=MOCK_TOPIC_INFO,
)

MOCK_LIST_ITEMS = [
    MaterialListItem(
        id=1,
        topic_id=10,
        platform="wechat",
        content_translated_preview="预览内容...",
        seo_titles=["标题1"],
        images_count=1,
        ai_density_score=15.0,
        status="draft",
        created_at=NOW,
        updated_at=NOW,
    ),
]

MOCK_LIST_RESPONSE = MaterialListResponse(
    data=MOCK_LIST_ITEMS,
    total=1,
    page=1,
    page_size=20,
)

MOCK_EMPTY_RESPONSE = MaterialListResponse(
    data=[],
    total=0,
    page=1,
    page_size=20,
)


# --- GET /api/v1/materials ---


def test_get_materials_returns_200() -> None:
    with patch("src.api.routers.materials.list_materials", return_value=MOCK_LIST_RESPONSE):
        response = client.get("/api/v1/materials")
    assert response.status_code == 200


def test_get_materials_json_structure() -> None:
    with patch("src.api.routers.materials.list_materials", return_value=MOCK_LIST_RESPONSE):
        response = client.get("/api/v1/materials")
    data = response.json()
    assert "data" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert len(data["data"]) == 1


def test_get_materials_snake_case_fields() -> None:
    with patch("src.api.routers.materials.list_materials", return_value=MOCK_LIST_RESPONSE):
        response = client.get("/api/v1/materials")
    data = response.json()
    item = data["data"][0]
    assert "content_translated_preview" in item
    assert "images_count" in item
    assert "ai_density_score" in item
    assert "created_at" in item
    # No camelCase
    assert "imagesCount" not in item
    assert "createdAt" not in item


def test_get_materials_empty() -> None:
    with patch("src.api.routers.materials.list_materials", return_value=MOCK_EMPTY_RESPONSE):
        response = client.get("/api/v1/materials")
    data = response.json()
    assert data["data"] == []
    assert data["total"] == 0


def test_get_materials_with_status_filter() -> None:
    with patch("src.api.routers.materials.list_materials", return_value=MOCK_LIST_RESPONSE) as mock:
        response = client.get("/api/v1/materials?status=draft")
    assert response.status_code == 200
    call_kwargs = mock.call_args
    assert call_kwargs.kwargs["status"] == "draft"


def test_get_materials_with_pagination() -> None:
    with patch("src.api.routers.materials.list_materials", return_value=MOCK_LIST_RESPONSE) as mock:
        response = client.get("/api/v1/materials?page=2&page_size=5")
    assert response.status_code == 200
    call_kwargs = mock.call_args
    assert call_kwargs.kwargs["page"] == 2
    assert call_kwargs.kwargs["page_size"] == 5


# --- GET /api/v1/materials/{id} ---


def test_get_material_detail_returns_200() -> None:
    with patch("src.api.routers.materials.get_material_detail", return_value=MOCK_DETAIL):
        response = client.get("/api/v1/materials/1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["platform"] == "wechat"
    assert data["topic"]["classification"] == "hot"


def test_get_material_detail_snake_case() -> None:
    with patch("src.api.routers.materials.get_material_detail", return_value=MOCK_DETAIL):
        response = client.get("/api/v1/materials/1")
    data = response.json()
    assert "content_translated" in data
    assert "seo_titles" in data
    assert "ai_density_score" in data
    assert "personal_comment" in data
    assert "wave_number" in data


def test_get_material_detail_404() -> None:
    with patch("src.api.routers.materials.get_material_detail", return_value=None):
        response = client.get("/api/v1/materials/99999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


# --- PATCH /api/v1/materials/{id} ---


def test_patch_material_returns_200() -> None:
    with patch("src.api.routers.materials.update_material", return_value=MOCK_DETAIL):
        response = client.patch("/api/v1/materials/1", json={"content_translated": "新内容"})
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1


def test_patch_material_404() -> None:
    with patch("src.api.routers.materials.update_material", return_value=None):
        response = client.patch("/api/v1/materials/99999", json={"content_translated": "x"})
    assert response.status_code == 404


# --- POST /api/v1/materials/generate ---


def test_trigger_generate_returns_200() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(False, None)):
        response = client.post("/api/v1/materials/generate", json={"topic_ids": [1, 2]})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "started"
    assert data["topic_count"] == 2
    assert "task_id" in data


def test_trigger_generate_empty_topic_ids() -> None:
    response = client.post("/api/v1/materials/generate", json={"topic_ids": []})
    assert response.status_code == 400
    assert "empty" in response.json()["detail"]


def test_trigger_generate_already_running() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(True, "existing_task_123")):
        response = client.post("/api/v1/materials/generate", json={"topic_ids": [1]})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "already_running"
    assert data["task_id"] == "existing_task_123"


# --- POST /api/v1/materials/{id}/seo-titles ---


def test_trigger_seo_titles_returns_200() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(False, None)):
        response = client.post("/api/v1/materials/1/seo-titles")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "started"
    assert "task_id" in data


def test_trigger_seo_titles_already_running() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(True, "seo_task_existing")):
        response = client.post("/api/v1/materials/1/seo-titles")
    assert response.status_code == 200
    assert response.json()["status"] == "already_running"


# --- POST /api/v1/materials/{id}/extract-images ---


def test_trigger_extract_images_returns_200() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(False, None)):
        response = client.post("/api/v1/materials/1/extract-images")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "started"


def test_trigger_extract_images_already_running() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(True, "img_task_existing")):
        response = client.post("/api/v1/materials/1/extract-images")
    assert response.status_code == 200
    assert response.json()["status"] == "already_running"


# --- POST /api/v1/materials/{id}/density-check ---


def test_trigger_density_check_returns_200() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(False, None)):
        response = client.post("/api/v1/materials/1/density-check")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "started"


def test_trigger_density_check_already_running() -> None:
    with patch("src.api.routers.materials.is_step_running", return_value=(True, "density_task_existing")):
        response = client.post("/api/v1/materials/1/density-check")
    assert response.status_code == 200
    assert response.json()["status"] == "already_running"
