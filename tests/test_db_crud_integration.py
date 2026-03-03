"""ORM integration tests: round-trip CRUD, FK, enums, server_default, __repr__."""

from datetime import datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from src.db.models import Base, ContentEvent, RawContent, RawContentStatus, Source, SourceType


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _connection_record):  # noqa: ANN001
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        yield session


class TestSourceCrud:
    def test_insert_and_read_back(self, db_session: Session) -> None:
        source = Source(
            name="HackerNews",
            url="https://news.ycombinator.com",
            source_type=SourceType.discovery,
        )
        db_session.add(source)
        db_session.commit()
        db_session.refresh(source)

        assert source.id is not None
        assert source.source_type == SourceType.discovery
        assert source.enabled is True
        assert source.success_count == 0
        assert source.refresh_interval == 3600
        assert isinstance(source.created_at, (datetime, type(None)))

    def test_repr(self, db_session: Session) -> None:
        source = Source(
            name="TechCrunch",
            url="https://techcrunch.com/feed",
            source_type=SourceType.content,
        )
        db_session.add(source)
        db_session.commit()
        db_session.refresh(source)

        r = repr(source)
        assert "TechCrunch" in r
        assert "content" in r


class TestRawContentCrud:
    def test_insert_with_fk_and_enum(self, db_session: Session) -> None:
        source = Source(name="s1", url="https://example.com", source_type=SourceType.discovery)
        db_session.add(source)
        db_session.commit()
        db_session.refresh(source)

        rc = RawContent(
            source_id=source.id,
            title="Article",
            url="https://example.com/article-1",
            content_text="body text",
            status=RawContentStatus.fetched,
        )
        db_session.add(rc)
        db_session.commit()
        db_session.refresh(rc)

        assert rc.id is not None
        assert rc.source_id == source.id
        assert rc.status == RawContentStatus.fetched
        assert rc.raw_metadata == {}

    def test_fk_constraint_rejects_invalid_source(self, db_session: Session) -> None:
        rc = RawContent(
            source_id=9999,
            title="Bad FK",
            url="https://example.com/bad",
            content_text="body",
        )
        db_session.add(rc)
        with pytest.raises(Exception):
            db_session.commit()

    def test_repr(self, db_session: Session) -> None:
        source = Source(name="s", url="https://x.com", source_type=SourceType.deep)
        db_session.add(source)
        db_session.commit()
        db_session.refresh(source)

        rc = RawContent(
            source_id=source.id,
            title="Some Title",
            url="https://x.com/1",
            content_text="body",
        )
        db_session.add(rc)
        db_session.commit()
        db_session.refresh(rc)

        r = repr(rc)
        assert "Some Title" in r


class TestContentEventCrud:
    def test_insert_and_metadata_default(self, db_session: Session) -> None:
        evt = ContentEvent(
            entity_type="raw_content",
            entity_id=1,
            from_status="fetched",
            to_status="deduplicated",
        )
        db_session.add(evt)
        db_session.commit()
        db_session.refresh(evt)

        assert evt.id is not None
        assert evt.event_metadata == {}
        assert evt.to_status == "deduplicated"

    def test_repr(self, db_session: Session) -> None:
        evt = ContentEvent(
            entity_type="source",
            entity_id=42,
            to_status="active",
        )
        db_session.add(evt)
        db_session.commit()
        db_session.refresh(evt)

        r = repr(evt)
        assert "source" in r
        assert "42" in r
