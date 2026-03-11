from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.source import Source, SourceType
from src.services.source_service import list_sources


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
def db_with_sources(db_session: Session) -> Session:
    """Create test data with sources."""
    now = datetime(2026, 3, 12, 10, 0, 0, tzinfo=UTC).replace(tzinfo=None)

    s1 = Source(
        name="HackerNews",
        url="https://hn.com",
        source_type=SourceType.community,
        enabled=True,
        success_count=8,
        fail_count=2,
        last_success_at=now,
    )
    s2 = Source(
        name="ArXiv",
        url="https://arxiv.org/feed",
        source_type=SourceType.discovery,
        enabled=True,
        success_count=0,
        fail_count=0,
        last_success_at=None,
    )
    s3 = Source(
        name="TechCrunch",
        url="https://tc.com/feed",
        source_type=SourceType.content,
        enabled=False,
        success_count=3,
        fail_count=7,
        last_success_at=now,
    )
    db_session.add_all([s1, s2, s3])
    db_session.commit()
    return db_session


def test_list_sources_returns_response_structure(db_with_sources: Session) -> None:
    result = list_sources(db_with_sources)
    assert hasattr(result, "data")
    assert len(result.data) == 3


def test_list_sources_ordered_by_name(db_with_sources: Session) -> None:
    result = list_sources(db_with_sources)
    names = [item.name for item in result.data]
    assert names == ["ArXiv", "HackerNews", "TechCrunch"]


def test_list_sources_success_rate_computed(db_with_sources: Session) -> None:
    result = list_sources(db_with_sources)
    # HackerNews: 8/(8+2) = 0.8
    hn = next(item for item in result.data if item.name == "HackerNews")
    assert hn.success_rate == pytest.approx(0.8)


def test_list_sources_success_rate_none_when_no_attempts(db_with_sources: Session) -> None:
    result = list_sources(db_with_sources)
    # ArXiv: 0+0 = 0, should be None
    arxiv = next(item for item in result.data if item.name == "ArXiv")
    assert arxiv.success_rate is None


def test_list_sources_last_success_at_none(db_with_sources: Session) -> None:
    result = list_sources(db_with_sources)
    arxiv = next(item for item in result.data if item.name == "ArXiv")
    assert arxiv.last_success_at is None


def test_list_sources_source_type_is_string(db_with_sources: Session) -> None:
    result = list_sources(db_with_sources)
    hn = next(item for item in result.data if item.name == "HackerNews")
    assert hn.source_type == "community"
    assert isinstance(hn.source_type, str)


def test_list_sources_empty_db(db_session: Session) -> None:
    result = list_sources(db_session)
    assert result.data == []
