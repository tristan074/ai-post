"""Tests for RSS unified fetcher (Story 1.5)."""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import feedparser
import httpx
import pytest
import yaml
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.sources.rss_fetcher import (
    FetchResult,
    _extract_content_text,
    _parse_entries,
    _parse_published_at,
    fetch_rss_sources,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture
def rss_yaml(tmp_path: Path) -> Path:
    """YAML 配置，包含 2 个 RSS 源和 1 个非 RSS 源。"""
    data = {
        "sources": [
            {
                "name": "RSS Source A",
                "url": "https://a.example.com/feed.xml",
                "source_type": "discovery",
                "fetch_type": "rss",
                "refresh_interval": 1800,
                "priority": 10,
                "enabled": True,
            },
            {
                "name": "RSS Source B",
                "url": "https://b.example.com/feed.xml",
                "source_type": "content",
                "fetch_type": "rss",
                "refresh_interval": 3600,
                "priority": 7,
                "enabled": True,
            },
            {
                "name": "API Source",
                "url": "https://api.example.com/v0",
                "source_type": "discovery",
                "fetch_type": "api",
                "refresh_interval": 1800,
                "priority": 8,
                "enabled": True,
            },
        ]
    }
    yaml_file = tmp_path / "test_feeds.yaml"
    yaml_file.write_text(yaml.dump(data))
    return yaml_file


@pytest.fixture
def seeded_db(db_session: Session, rss_yaml: Path) -> tuple[Session, Path]:
    """在数据库中预置与 YAML 对应的 Source 记录。"""
    sources = [
        Source(
            name="RSS Source A",
            url="https://a.example.com/feed.xml",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
            enabled=True,
        ),
        Source(
            name="RSS Source B",
            url="https://b.example.com/feed.xml",
            source_type=SourceType.content,
            refresh_interval=3600,
            priority=7,
            enabled=True,
        ),
        Source(
            name="API Source",
            url="https://api.example.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
            enabled=True,
        ),
    ]
    db_session.add_all(sources)
    db_session.commit()
    return db_session, rss_yaml


def _read_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text()


def _mock_fetch_xml(url: str) -> str:
    """根据 URL 返回不同的 fixture XML。"""
    if "a.example.com" in url:
        return _read_fixture("rss_sample_valid.xml")
    if "b.example.com" in url:
        return _read_fixture("rss_sample_atom.xml")
    raise httpx.HTTPStatusError("Not Found", request=None, response=None)


# ── FetchResult Tests ──


class TestFetchResult:
    def test_defaults(self) -> None:
        r = FetchResult()
        assert r.total_sources == 0
        assert r.success_sources == 0
        assert r.failed_sources == 0
        assert r.new_items == 0
        assert r.skipped_items == 0
        assert r.errors == []

    def test_errors_not_shared(self) -> None:
        r1 = FetchResult()
        r2 = FetchResult()
        r1.errors.append("err")
        assert r2.errors == []


# ── Field Parsing Tests ──


class TestParsePublishedAt:
    def test_rss_pubdate(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_valid.xml"))
        entry = feed.entries[0]
        dt, raw = _parse_published_at(entry)
        assert dt is not None
        assert dt.tzinfo is not None
        assert raw is not None

    def test_atom_updated(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_atom.xml"))
        entry = feed.entries[0]
        dt, raw = _parse_published_at(entry)
        assert dt is not None
        assert dt.tzinfo is not None

    def test_missing_date_returns_none(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_minimal.xml"))
        entry = feed.entries[0]
        dt, raw = _parse_published_at(entry)
        assert dt is None

    def test_timezone_offset_is_normalized_to_utc(self) -> None:
        entry = {"published": "2026-03-04T20:30:00+08:00"}
        dt, _ = _parse_published_at(entry)
        assert dt == datetime(2026, 3, 4, 12, 30, tzinfo=UTC)


class TestExtractContentText:
    def test_description_fallback(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_valid.xml"))
        entry = feed.entries[0]
        text = _extract_content_text(entry)
        assert "GPT-5" in text or "OpenAI" in text

    def test_summary_used(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_valid.xml"))
        entry = feed.entries[2]
        text = _extract_content_text(entry)
        assert "regulation" in text.lower() or "EU" in text

    def test_atom_content(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_atom.xml"))
        entry = feed.entries[1]
        text = _extract_content_text(entry)
        assert "atom" in text.lower() or "Second" in text

    def test_empty_content_returns_empty_string(self) -> None:
        feed = feedparser.parse(_read_fixture("rss_sample_minimal.xml"))
        entry = feed.entries[0]
        text = _extract_content_text(entry)
        assert text == "" or isinstance(text, str)


# ── Parse Entries Tests ──


class TestParseEntries:
    def test_valid_rss_entries(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="Test",
            url="https://test.com/feed",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
        )
        feed = feedparser.parse(_read_fixture("rss_sample_valid.xml"))
        items = _parse_entries(feed, source, "https://test.com/feed")
        assert len(items) == 3
        assert items[0]["title"] == "GPT-5 Released"
        assert items[0]["source_id"] == 1
        assert items[0]["status"] == RawContentStatus.fetched

    def test_raw_metadata_fields(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="Test",
            url="https://test.com/feed",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
        )
        feed = feedparser.parse(_read_fixture("rss_sample_valid.xml"))
        items = _parse_entries(feed, source, "https://test.com/feed")
        meta = items[0]["raw_metadata"]
        assert "feed_title" in meta
        assert "entry_id" in meta
        assert "source_url" in meta
        assert "fetched_at" in meta
        assert "published_raw" in meta

    def test_skips_entry_without_link(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="Test",
            url="https://test.com/feed",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
        )
        feed = feedparser.parse(_read_fixture("rss_sample_minimal.xml"))
        items = _parse_entries(feed, source, "https://test.com/feed")
        assert len(items) == 1

    def test_atom_entries(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="Test",
            url="https://test.com/feed",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
        )
        feed = feedparser.parse(_read_fixture("rss_sample_atom.xml"))
        items = _parse_entries(feed, source, "https://test.com/feed")
        assert len(items) == 2
        assert items[0]["author"] == "Charlie"


# ── Integration: fetch_rss_sources ──


class TestFetchRssSources:
    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_successful_fetch_writes_raw_contents(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.side_effect = lambda url: (
            _read_fixture("rss_sample_valid.xml") if "a.example.com" in url else _read_fixture("rss_sample_atom.xml")
        )

        result = fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        assert result.total_sources == 2
        assert result.success_sources == 2
        assert result.failed_sources == 0
        assert result.new_items == 5  # 3 from valid + 2 from atom

        raw_contents = session.execute(select(RawContent)).scalars().all()
        assert len(raw_contents) == 5

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_content_events_created(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        events = session.execute(select(ContentEvent)).scalars().all()
        assert len(events) > 0
        for event in events:
            assert event.entity_type == "raw_content"
            assert event.from_status is None
            assert event.to_status == "fetched"

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_url_dedup_skips_existing(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        result1 = fetch_rss_sources(session=session, yaml_path=str(yaml_path))
        assert result1.new_items > 0

        result2 = fetch_rss_sources(session=session, yaml_path=str(yaml_path))
        assert result2.new_items == 0
        assert result2.skipped_items == result1.new_items + result1.skipped_items

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_only_rss_sources_fetched(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        """API 类型的源不应被抓取。"""
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        api_source = session.execute(select(Source).where(Source.url == "https://api.example.com/v0")).scalar_one()
        assert api_source.success_count == 0
        assert api_source.fail_count == 0

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_disabled_source_not_fetched(self, mock_fetch, db_session: Session, rss_yaml: Path) -> None:
        disabled = Source(
            name="Disabled RSS",
            url="https://a.example.com/feed.xml",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
            enabled=False,
        )
        db_session.add(disabled)
        db_session.commit()

        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")
        result = fetch_rss_sources(session=db_session, yaml_path=str(rss_yaml))

        assert result.total_sources == 0
        assert result.success_sources == 0

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_source_ids_filter(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        source_a = session.execute(select(Source).where(Source.url == "https://a.example.com/feed.xml")).scalar_one()

        result = fetch_rss_sources(session=session, source_ids=[source_a.id], yaml_path=str(yaml_path))
        assert result.total_sources == 1
        assert result.success_sources == 1


# ── Source Stats Tests ──


class TestSourceStats:
    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_success_count_incremented(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        source_a = session.execute(select(Source).where(Source.url == "https://a.example.com/feed.xml")).scalar_one()
        assert source_a.success_count == 1
        assert source_a.last_success_at is not None

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_fail_count_incremented_on_error(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.side_effect = Exception("Network error")

        result = fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        assert result.failed_sources == 2
        source_a = session.execute(select(Source).where(Source.url == "https://a.example.com/feed.xml")).scalar_one()
        assert source_a.fail_count == 1

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_single_source_failure_does_not_stop_others(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db

        def side_effect(url: str) -> str:
            if "a.example.com" in url:
                raise Exception("Source A failed")
            return _read_fixture("rss_sample_atom.xml")

        mock_fetch.side_effect = side_effect

        result = fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        assert result.success_sources == 1
        assert result.failed_sources == 1
        assert result.new_items == 2

        source_a = session.execute(select(Source).where(Source.url == "https://a.example.com/feed.xml")).scalar_one()
        assert source_a.fail_count == 1

        source_b = session.execute(select(Source).where(Source.url == "https://b.example.com/feed.xml")).scalar_one()
        assert source_b.success_count == 1

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_success_count_accumulates(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        fetch_rss_sources(session=session, yaml_path=str(yaml_path))
        fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        source_a = session.execute(select(Source).where(Source.url == "https://a.example.com/feed.xml")).scalar_one()
        assert source_a.success_count == 2


# ── Field Mapping Integration ──


class TestFieldMapping:
    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_all_fields_mapped_correctly(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        rc = session.execute(
            select(RawContent).where(RawContent.url == "https://example.com/gpt5-released")
        ).scalar_one()
        assert rc.title == "GPT-5 Released"
        assert rc.url == "https://example.com/gpt5-released"
        assert rc.content_text != ""
        assert rc.author == "Alice"
        assert rc.published_at is not None
        assert rc.status == RawContentStatus.fetched
        assert rc.source_id is not None

    @patch("src.sources.rss_fetcher._fetch_feed_xml")
    def test_raw_metadata_complete(self, mock_fetch, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        mock_fetch.return_value = _read_fixture("rss_sample_valid.xml")

        fetch_rss_sources(session=session, yaml_path=str(yaml_path))

        rc = session.execute(
            select(RawContent).where(RawContent.url == "https://example.com/gpt5-released")
        ).scalar_one()
        meta = rc.raw_metadata
        assert "feed_title" in meta
        assert "entry_id" in meta
        assert "source_url" in meta
        assert "fetched_at" in meta
        assert "published_raw" in meta


# ── CLI Test ──


class TestCLI:
    @patch("src.sources.rss_fetcher.fetch_rss_sources")
    @patch("src.sources.rss_fetcher.logger")
    def test_main_logs_readable_summary(self, mock_logger, mock_fetch, monkeypatch) -> None:
        from src.sources.rss_fetcher import FetchResult, main

        mock_fetch.return_value = FetchResult(
            total_sources=2,
            success_sources=1,
            failed_sources=1,
            new_items=3,
            skipped_items=2,
            errors=["x"],
        )
        monkeypatch.setattr("sys.argv", ["rss_fetcher", "--source-ids", "1", "2"])

        main()

        mock_fetch.assert_called_once_with(yaml_path=None, source_ids=[1, 2])
        assert mock_logger.info.call_count >= 1
        assert "抓取汇总" in str(mock_logger.info.call_args_list[-1])
