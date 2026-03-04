from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from src.config.settings import Settings


def test_source_type_enum_values() -> None:
    from src.db.models import SourceType

    assert [item.value for item in SourceType] == [
        "discovery",
        "content",
        "trigger",
        "community",
        "deep",
    ]


def test_raw_content_status_enum_values() -> None:
    from src.db.models import RawContentStatus

    assert [item.value for item in RawContentStatus] == [
        "fetched",
        "deduplicated",
        "clustered",
    ]


def test_topic_status_enum_values() -> None:
    from src.db.models import TopicStatus

    assert [item.value for item in TopicStatus] == [
        "scored",
        "classified",
        "selected",
        "processing",
        "completed",
    ]


def test_model_export_contract() -> None:
    from src.db.models import ContentEvent, RawContent, Source, Topic

    assert Source.__tablename__ == "sources"
    assert RawContent.__tablename__ == "raw_contents"
    assert ContentEvent.__tablename__ == "content_events"
    assert Topic.__tablename__ == "topics"


def test_tables_and_columns_match_story_contract() -> None:
    from src.db.models import Base

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)

    sources_columns = {col["name"] for col in inspector.get_columns("sources")}
    raw_contents_columns = {col["name"] for col in inspector.get_columns("raw_contents")}
    content_events_columns = {col["name"] for col in inspector.get_columns("content_events")}
    topics_columns = {col["name"] for col in inspector.get_columns("topics")}
    topic_raw_content_columns = {col["name"] for col in inspector.get_columns("topic_raw_content")}

    assert {
        "id",
        "name",
        "url",
        "source_type",
        "refresh_interval",
        "priority",
        "enabled",
        "success_count",
        "fail_count",
        "last_success_at",
        "created_at",
        "updated_at",
    }.issubset(sources_columns)

    assert {
        "id",
        "source_id",
        "title",
        "url",
        "content_text",
        "author",
        "published_at",
        "raw_metadata",
        "status",
        "fetched_at",
        "created_at",
    }.issubset(raw_contents_columns)

    assert {
        "id",
        "entity_type",
        "entity_id",
        "from_status",
        "to_status",
        "timestamp",
        "metadata",
    }.issubset(content_events_columns)

    assert {
        "id",
        "consensus_score",
        "source_count",
        "heat_signals",
        "classification",
        "summary_zh",
        "status",
        "created_at",
        "updated_at",
    }.issubset(topics_columns)

    assert {"topic_id", "raw_content_id"}.issubset(topic_raw_content_columns)


def test_session_uses_settings_database_url() -> None:
    from src.db import session as session_module

    test_url = "sqlite:///data/contract-check.db"
    settings = Settings(_env_file=None, database_url=test_url)

    engine = session_module.create_engine_from_settings(settings)
    assert str(engine.url) == test_url


def test_get_db_session_yields_and_closes() -> None:
    from src.db.session import get_db_session

    gen = get_db_session()
    session = next(gen)
    assert isinstance(session, Session)
    try:
        gen.send(None)
    except StopIteration:
        pass
