from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.material import Material, MaterialPlatform, MaterialStatus
from src.db.models.topic import Topic, TopicClassification, TopicStatus
from src.schemas.material import MaterialUpdate
from src.services.material_service import (
    _material_to_list_item,
    generate_material_background,
    get_material_detail,
    list_materials,
    run_density_check_background,
    run_extract_images_background,
    run_seo_titles_background,
    update_material,
)


@pytest.fixture()
def db_session() -> Session:
    """Create an in-memory SQLite session with all tables."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture()
def db_with_materials(db_session: Session) -> Session:
    """Create test data with materials and topics."""
    now = datetime.now(tz=UTC).replace(tzinfo=None)

    # Create topics
    topic1 = Topic(
        consensus_score=8.5,
        source_count=2,
        heat_signals={"source_diversity": 0.8},
        classification=TopicClassification.hot,
        summary_zh="AI 技术突破...",
        status=TopicStatus.selected,
        created_at=now,
        updated_at=now,
    )
    topic2 = Topic(
        consensus_score=5.0,
        source_count=1,
        heat_signals={"source_diversity": 0.3},
        classification=TopicClassification.warm,
        summary_zh=None,
        status=TopicStatus.selected,
        created_at=now - timedelta(hours=1),
        updated_at=now - timedelta(hours=1),
    )
    db_session.add_all([topic1, topic2])
    db_session.flush()

    # Create materials
    material1 = Material(
        topic_id=topic1.id,
        platform=MaterialPlatform.wechat,
        content_translated="翻译后的中文内容，这是一段比较长的内容用于测试预览截断功能。" * 5,
        seo_titles=["AI 标题1", "AI 标题2"],
        images=[
            {
                "original_url": "https://example.com/img.jpg",
                "local_path": "output/images/1/abc.jpg",
                "filename": "abc.jpg",
            }
        ],
        ai_density_score=15.0,
        status=MaterialStatus.draft,
        created_at=now,
        updated_at=now,
    )
    material2 = Material(
        topic_id=topic2.id,
        platform=MaterialPlatform.wechat,
        content_translated="短内容",
        seo_titles=None,
        images=None,
        ai_density_score=None,
        status=MaterialStatus.needs_polish,
        created_at=now - timedelta(hours=1),
        updated_at=now - timedelta(hours=1),
    )
    material3 = Material(
        topic_id=topic1.id,
        platform=MaterialPlatform.wechat,
        content_translated=None,
        seo_titles=None,
        images=None,
        ai_density_score=None,
        status=MaterialStatus.draft,
        created_at=now - timedelta(hours=2),
        updated_at=now - timedelta(hours=2),
    )
    db_session.add_all([material1, material2, material3])
    db_session.commit()

    return db_session


# --- get_material_detail tests ---


def test_get_material_detail_found(db_with_materials: Session) -> None:
    detail = get_material_detail(db_with_materials, 1)
    assert detail is not None
    assert detail.id == 1
    assert detail.platform == "wechat"
    assert detail.status == "draft"
    assert detail.seo_titles == ["AI 标题1", "AI 标题2"]
    assert detail.ai_density_score == 15.0
    assert detail.wave_number == 1


def test_get_material_detail_includes_topic(db_with_materials: Session) -> None:
    detail = get_material_detail(db_with_materials, 1)
    assert detail is not None
    assert detail.topic is not None
    assert detail.topic.consensus_score == 8.5
    assert detail.topic.classification == "hot"
    assert detail.topic.source_count == 2
    assert detail.topic.summary_zh == "AI 技术突破..."


def test_get_material_detail_not_found(db_with_materials: Session) -> None:
    detail = get_material_detail(db_with_materials, 99999)
    assert detail is None


def test_get_material_detail_nullable_fields(db_with_materials: Session) -> None:
    detail = get_material_detail(db_with_materials, 2)
    assert detail is not None
    assert detail.seo_titles is None
    assert detail.images is None
    assert detail.ai_density_score is None


# --- list_materials tests ---


def test_list_materials_default_pagination(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials)
    assert result.page == 1
    assert result.page_size == 20
    assert result.total == 3
    assert len(result.data) == 3


def test_list_materials_filter_status_draft(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials, status="draft")
    assert result.total == 2
    assert all(item.status == "draft" for item in result.data)


def test_list_materials_filter_status_needs_polish(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials, status="needs_polish")
    assert result.total == 1
    assert result.data[0].status == "needs_polish"


def test_list_materials_filter_date_range(db_with_materials: Session) -> None:
    now = datetime.now(tz=UTC)
    result = list_materials(db_with_materials, date_from=now - timedelta(minutes=30))
    assert result.total == 1  # only material1


def test_list_materials_pagination(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials, page=1, page_size=2)
    assert result.total == 3
    assert len(result.data) == 2
    assert result.page == 1
    assert result.page_size == 2


def test_list_materials_pagination_page_2(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials, page=2, page_size=2)
    assert result.total == 3
    assert len(result.data) == 1


def test_list_materials_page_size_cap(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials, page_size=200)
    assert result.page_size == 100


def test_list_materials_empty_db(db_session: Session) -> None:
    result = list_materials(db_session)
    assert result.total == 0
    assert result.data == []


def test_list_materials_sorted_newest_first(db_with_materials: Session) -> None:
    result = list_materials(db_with_materials)
    for i in range(len(result.data) - 1):
        assert result.data[i].created_at >= result.data[i + 1].created_at


# --- _material_to_list_item tests ---


def test_material_to_list_item_preview_truncation(db_with_materials: Session) -> None:
    material = db_with_materials.get(Material, 1)
    item = _material_to_list_item(material)
    assert item.content_translated_preview is not None
    assert len(item.content_translated_preview) == 103  # 100 chars + "..."
    assert item.content_translated_preview.endswith("...")


def test_material_to_list_item_short_content(db_with_materials: Session) -> None:
    material = db_with_materials.get(Material, 2)
    item = _material_to_list_item(material)
    assert item.content_translated_preview == "短内容"


def test_material_to_list_item_null_content(db_with_materials: Session) -> None:
    material = db_with_materials.get(Material, 3)
    item = _material_to_list_item(material)
    assert item.content_translated_preview is None


def test_material_to_list_item_images_count(db_with_materials: Session) -> None:
    material1 = db_with_materials.get(Material, 1)
    item1 = _material_to_list_item(material1)
    assert item1.images_count == 1

    material2 = db_with_materials.get(Material, 2)
    item2 = _material_to_list_item(material2)
    assert item2.images_count == 0


# --- update_material tests ---


def test_update_material_content(db_with_materials: Session) -> None:
    result = update_material(db_with_materials, 1, MaterialUpdate(content_translated="新内容"))
    assert result is not None
    assert result.content_translated == "新内容"
    # Other fields unchanged
    assert result.seo_titles == ["AI 标题1", "AI 标题2"]


def test_update_material_seo_titles(db_with_materials: Session) -> None:
    result = update_material(db_with_materials, 1, MaterialUpdate(seo_titles=["新标题1"]))
    assert result is not None
    assert result.seo_titles == ["新标题1"]


def test_update_material_personal_comment(db_with_materials: Session) -> None:
    result = update_material(db_with_materials, 1, MaterialUpdate(personal_comment="我的评论"))
    assert result is not None
    assert result.personal_comment == "我的评论"


def test_update_material_not_found(db_with_materials: Session) -> None:
    result = update_material(db_with_materials, 99999, MaterialUpdate(content_translated="x"))
    assert result is None


def test_update_material_empty_update(db_with_materials: Session) -> None:
    result = update_material(db_with_materials, 1, MaterialUpdate())
    assert result is not None
    # Nothing changed
    assert result.seo_titles == ["AI 标题1", "AI 标题2"]


# --- Background task tests ---


def _mock_session_generator():
    """Create a mock session generator that mimics get_db_session()."""
    mock_session = MagicMock()

    def gen():
        yield mock_session

    return gen(), mock_session


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.preprocessor.translate_topic_to_material")
def test_generate_material_background_success(
    mock_translate: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])

    mock_material = MagicMock()
    mock_material.id = 42
    mock_translate.return_value = mock_material

    generate_material_background(topic_id=10, task_id="test_task_1")

    mock_translate.assert_called_once_with(session=mock_session, topic_id=10)
    mock_session.commit.assert_called_once()

    # Check completed status was set
    calls = mock_set_status.call_args_list
    completed_call = [
        c for c in calls
        if c[1].get("status") == "completed" or (len(c[0]) > 1 and c[0][1] == "completed")
    ]
    assert len(completed_call) == 1


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.preprocessor.translate_topic_to_material")
def test_generate_material_background_returns_none(
    mock_translate: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_translate.return_value = None

    generate_material_background(topic_id=10, task_id="test_task_2")

    mock_set_status.assert_called_with(
        "test_task_2",
        status="failed",
        error="translate_topic_to_material returned None for topic_id=10",
    )


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.preprocessor.translate_topic_to_material")
def test_generate_material_background_exception(
    mock_translate: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_translate.side_effect = RuntimeError("LLM error")

    generate_material_background(topic_id=10, task_id="test_task_3")

    mock_session.rollback.assert_called_once()
    mock_set_status.assert_called_with("test_task_3", status="failed", error="LLM error")


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.seo_title_generator.generate_seo_titles")
def test_run_seo_titles_background_success(
    mock_seo: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_seo.return_value = SimpleNamespace(material_id=1, titles=["T1", "T2"])

    run_seo_titles_background(material_id=1, task_id="seo_task_1")

    mock_seo.assert_called_once_with(session=mock_session, material_id=1)
    mock_session.commit.assert_called_once()
    calls = mock_set_status.call_args_list
    completed_call = [
        c for c in calls
        if c[1].get("status") == "completed" or (len(c[0]) > 1 and c[0][1] == "completed")
    ]
    assert len(completed_call) == 1


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.seo_title_generator.generate_seo_titles")
def test_run_seo_titles_background_exception(
    mock_seo: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_seo.side_effect = RuntimeError("SEO error")

    run_seo_titles_background(material_id=1, task_id="seo_task_2")

    mock_session.rollback.assert_called_once()
    mock_set_status.assert_called_with("seo_task_2", status="failed", error="SEO error")


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.image_extractor.extract_images_for_material")
def test_run_extract_images_background_success(
    mock_extract: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_extract.return_value = SimpleNamespace(image_count=3, skipped_count=1)

    run_extract_images_background(material_id=1, task_id="img_task_1")

    mock_extract.assert_called_once_with(session=mock_session, material_id=1)
    mock_session.commit.assert_called_once()


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.image_extractor.extract_images_for_material")
def test_run_extract_images_background_exception(
    mock_extract: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_extract.side_effect = RuntimeError("fetch error")

    run_extract_images_background(material_id=1, task_id="img_task_2")

    mock_session.rollback.assert_called_once()
    mock_set_status.assert_called_with("img_task_2", status="failed", error="fetch error")


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.density_checker.check_ai_density")
def test_run_density_check_background_success(
    mock_density: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_density.return_value = SimpleNamespace(material_id=1, ai_density_score=25.0, status_changed=True)

    run_density_check_background(material_id=1, task_id="density_task_1")

    mock_density.assert_called_once_with(session=mock_session, material_id=1)
    mock_session.commit.assert_called_once()


@patch("src.api.tasks.set_task_status")
@patch("src.db.session.get_db_session")
@patch("src.platforms.wechat.density_checker.check_ai_density")
def test_run_density_check_background_exception(
    mock_density: MagicMock,
    mock_get_session: MagicMock,
    mock_set_status: MagicMock,
) -> None:
    mock_session = MagicMock()
    mock_get_session.return_value = iter([mock_session])
    mock_density.side_effect = RuntimeError("density error")

    run_density_check_background(material_id=1, task_id="density_task_2")

    mock_session.rollback.assert_called_once()
    mock_set_status.assert_called_with("density_task_2", status="failed", error="density error")
