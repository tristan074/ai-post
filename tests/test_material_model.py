from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from src.db.models import Base, Material, MaterialPlatform, MaterialStatus


def _memory_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return Session(bind=engine)


def test_material_platform_enum_values() -> None:
    assert [v.value for v in MaterialPlatform] == ["wechat", "douyin"]


def test_material_status_enum_values() -> None:
    assert [v.value for v in MaterialStatus] == [
        "draft",
        "reviewed",
        "approved",
        "needs_polish",
        "published",
    ]


def test_material_model_export_contract() -> None:
    assert Material.__tablename__ == "materials"


def test_materials_table_columns() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)

    cols = {col["name"] for col in inspector.get_columns("materials")}
    assert {
        "id",
        "topic_id",
        "platform",
        "content_translated",
        "seo_titles",
        "images",
        "ai_density_score",
        "personal_comment",
        "wave_number",
        "status",
        "created_at",
        "updated_at",
    }.issubset(cols)


def test_materials_table_indexes() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)

    index_names = {idx["name"] for idx in inspector.get_indexes("materials")}
    assert "ix_materials_status" in index_names
    assert "ix_materials_platform" in index_names


def test_material_crud_with_json_fields() -> None:
    session = _memory_session()

    from src.db.models.topic import Topic

    topic = Topic(consensus_score=1.0, source_count=1, heat_signals={})
    session.add(topic)
    session.flush()

    mat = Material(
        topic_id=topic.id,
        platform=MaterialPlatform.wechat,
        content_translated="测试译文",
        seo_titles={"title1": "标题一"},
        images={"cover": "url"},
        status=MaterialStatus.draft,
        wave_number=1,
    )
    session.add(mat)
    session.flush()

    assert mat.id is not None
    assert mat.topic_id == topic.id
    assert mat.seo_titles == {"title1": "标题一"}
    assert mat.images == {"cover": "url"}
    assert mat.platform == MaterialPlatform.wechat
    assert mat.status == MaterialStatus.draft


def test_material_defaults() -> None:
    session = _memory_session()

    from src.db.models.topic import Topic

    topic = Topic(consensus_score=0.5, source_count=1, heat_signals={})
    session.add(topic)
    session.flush()

    mat = Material(topic_id=topic.id, platform=MaterialPlatform.douyin)
    session.add(mat)
    session.flush()

    assert mat.wave_number == 1
    assert mat.status == MaterialStatus.draft
    assert mat.seo_titles is None
    assert mat.images is None
    assert mat.ai_density_score is None
    assert mat.personal_comment is None
    assert mat.content_translated is None


def test_material_foreign_key_to_topic() -> None:
    session = _memory_session()

    from src.db.models.topic import Topic

    topic = Topic(consensus_score=2.0, source_count=3, heat_signals={"hn": 10})
    session.add(topic)
    session.flush()

    mat = Material(topic_id=topic.id, platform=MaterialPlatform.wechat, content_translated="text")
    session.add(mat)
    session.flush()

    assert mat.topic.id == topic.id
