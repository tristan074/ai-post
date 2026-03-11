from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from src.schemas.material import (
    GenerateMaterialRequest,
    MaterialDetail,
    MaterialListItem,
    MaterialListResponse,
    MaterialTaskResponse,
    MaterialTopicInfo,
    MaterialUpdate,
)

NOW = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC)


def test_material_list_item_serialization() -> None:
    item = MaterialListItem(
        id=1,
        topic_id=10,
        platform="wechat",
        content_translated_preview="预览内容...",
        seo_titles=["标题1", "标题2"],
        images_count=3,
        ai_density_score=15.0,
        status="draft",
        created_at=NOW,
        updated_at=NOW,
    )
    data = item.model_dump()
    assert data["id"] == 1
    assert data["platform"] == "wechat"
    assert data["images_count"] == 3
    assert data["seo_titles"] == ["标题1", "标题2"]


def test_material_list_item_nullable_fields() -> None:
    item = MaterialListItem(
        id=1,
        topic_id=10,
        platform="wechat",
        content_translated_preview=None,
        seo_titles=None,
        images_count=0,
        ai_density_score=None,
        status="draft",
        created_at=NOW,
        updated_at=NOW,
    )
    data = item.model_dump()
    assert data["content_translated_preview"] is None
    assert data["seo_titles"] is None
    assert data["ai_density_score"] is None


def test_material_detail_with_topic() -> None:
    topic_info = MaterialTopicInfo(
        id=10,
        consensus_score=8.5,
        classification="hot",
        source_count=2,
        summary_zh="AI 技术突破",
    )
    detail = MaterialDetail(
        id=1,
        topic_id=10,
        platform="wechat",
        content_translated="翻译后内容",
        seo_titles=["标题1"],
        images=[{"original_url": "https://example.com/img.jpg", "local_path": "out/1/img.jpg", "filename": "img.jpg"}],
        ai_density_score=15.0,
        personal_comment=None,
        wave_number=1,
        status="draft",
        created_at=NOW,
        updated_at=NOW,
        topic=topic_info,
    )
    data = detail.model_dump()
    assert data["topic"]["id"] == 10
    assert data["topic"]["classification"] == "hot"
    assert len(data["images"]) == 1


def test_material_detail_topic_none() -> None:
    detail = MaterialDetail(
        id=1,
        topic_id=10,
        platform="wechat",
        content_translated=None,
        seo_titles=None,
        images=None,
        ai_density_score=None,
        personal_comment=None,
        wave_number=1,
        status="draft",
        created_at=NOW,
        updated_at=NOW,
        topic=None,
    )
    assert detail.topic is None


def test_material_update_partial_fields() -> None:
    update = MaterialUpdate(content_translated="新内容")
    data = update.model_dump(exclude_none=True)
    assert data == {"content_translated": "新内容"}
    assert "seo_titles" not in data
    assert "personal_comment" not in data


def test_material_update_all_none() -> None:
    update = MaterialUpdate()
    data = update.model_dump(exclude_none=True)
    assert data == {}


def test_material_update_multiple_fields() -> None:
    update = MaterialUpdate(content_translated="新内容", seo_titles=["标题1"])
    data = update.model_dump(exclude_none=True)
    assert data == {"content_translated": "新内容", "seo_titles": ["标题1"]}


def test_generate_material_request_valid() -> None:
    req = GenerateMaterialRequest(topic_ids=[1, 2, 3])
    assert req.topic_ids == [1, 2, 3]


def test_generate_material_request_empty_list() -> None:
    # Empty list is valid at schema level; router validates it
    req = GenerateMaterialRequest(topic_ids=[])
    assert req.topic_ids == []


def test_generate_material_request_missing_field() -> None:
    with pytest.raises(ValidationError):
        GenerateMaterialRequest()  # type: ignore[call-arg]


def test_material_task_response_with_topic_count() -> None:
    resp = MaterialTaskResponse(task_id="abc_123", status="started", topic_count=5)
    data = resp.model_dump()
    assert data["task_id"] == "abc_123"
    assert data["status"] == "started"
    assert data["topic_count"] == 5


def test_material_task_response_without_topic_count() -> None:
    resp = MaterialTaskResponse(task_id="abc_123", status="started")
    assert resp.topic_count is None


def test_material_list_response_structure() -> None:
    resp = MaterialListResponse(data=[], total=0, page=1, page_size=20)
    data = resp.model_dump()
    assert data["data"] == []
    assert data["total"] == 0
    assert data["page"] == 1
    assert data["page_size"] == 20
