"""Tests for HN Algolia API fetcher (Story 1.6)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
import pytest
import yaml
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.sources.hn_fetcher import (
    _build_item_url,
    _fetch_all_queries,
    _load_hn_urls_from_yaml,
    _map_hit_to_item,
    _parse_published_at,
    _save_items,
    fetch_hn_sources,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_fixture() -> dict:
    return json.loads((FIXTURES_DIR / "hn_search_response.json").read_text())


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture
def hn_yaml(tmp_path: Path) -> Path:
    data = {
        "sources": [
            {
                "name": "Hacker News",
                "url": "https://hacker-news.firebaseio.com/v0",
                "source_type": "discovery",
                "fetch_type": "api",
                "refresh_interval": 1800,
                "priority": 8,
                "enabled": True,
            },
            {
                "name": "RSS Source",
                "url": "https://example.com/feed.xml",
                "source_type": "content",
                "fetch_type": "rss",
                "refresh_interval": 3600,
                "priority": 7,
                "enabled": True,
            },
        ]
    }
    yaml_file = tmp_path / "test_feeds.yaml"
    yaml_file.write_text(yaml.dump(data))
    return yaml_file


@pytest.fixture
def seeded_db(db_session: Session, hn_yaml: Path) -> tuple[Session, Path]:
    sources = [
        Source(
            name="Hacker News",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
            enabled=True,
        ),
        Source(
            name="RSS Source",
            url="https://example.com/feed.xml",
            source_type=SourceType.content,
            refresh_interval=3600,
            priority=7,
            enabled=True,
        ),
    ]
    db_session.add_all(sources)
    db_session.commit()
    return db_session, hn_yaml


# ── YAML Loading Tests ──


class TestLoadHnUrlsFromYaml:
    def test_loads_api_hn_sources_only(self, hn_yaml: Path) -> None:
        urls = _load_hn_urls_from_yaml(hn_yaml)
        assert urls == {"https://hacker-news.firebaseio.com/v0"}

    def test_ignores_rss_sources(self, hn_yaml: Path) -> None:
        urls = _load_hn_urls_from_yaml(hn_yaml)
        assert "https://example.com/feed.xml" not in urls

    def test_empty_when_no_hn_sources(self, tmp_path: Path) -> None:
        data = {
            "sources": [
                {
                    "name": "RSS Only",
                    "url": "https://example.com/feed.xml",
                    "source_type": "content",
                    "fetch_type": "rss",
                    "refresh_interval": 3600,
                    "priority": 7,
                    "enabled": True,
                }
            ]
        }
        yaml_file = tmp_path / "no_hn.yaml"
        yaml_file.write_text(yaml.dump(data))
        urls = _load_hn_urls_from_yaml(yaml_file)
        assert urls == set()

    def test_rejects_non_hn_host_even_with_hn_keyword(self, tmp_path: Path) -> None:
        data = {
            "sources": [
                {
                    "name": "Malicious",
                    "url": "https://evil.com/?target=hacker-news.firebaseio.com",
                    "source_type": "content",
                    "fetch_type": "api",
                    "refresh_interval": 3600,
                    "priority": 7,
                    "enabled": True,
                }
            ]
        }
        yaml_file = tmp_path / "non_hn_host.yaml"
        yaml_file.write_text(yaml.dump(data))
        urls = _load_hn_urls_from_yaml(yaml_file)
        assert urls == set()


# ── Published At Parsing Tests ──


class TestParsePublishedAt:
    def test_iso8601_with_z_suffix(self) -> None:
        dt = _parse_published_at("2026-03-04T10:00:00.000Z")
        assert dt is not None
        assert dt.tzinfo is not None
        assert dt.year == 2026
        assert dt.month == 3
        assert dt.day == 4
        assert dt.hour == 10

    def test_iso8601_without_milliseconds(self) -> None:
        dt = _parse_published_at("2026-03-04T10:00:00Z")
        assert dt is not None
        assert dt.tzinfo is not None

    def test_none_input_returns_none(self) -> None:
        assert _parse_published_at(None) is None

    def test_empty_string_returns_none(self) -> None:
        assert _parse_published_at("") is None

    def test_invalid_string_returns_none(self) -> None:
        assert _parse_published_at("not-a-date") is None

    def test_result_is_utc(self) -> None:
        dt = _parse_published_at("2026-03-04T10:00:00.000Z")
        assert dt is not None
        assert dt.tzinfo == UTC


# ── URL Building Tests ──


class TestBuildItemUrl:
    def test_uses_external_url_when_present(self) -> None:
        hit = {"url": "https://example.com/article", "objectID": "12345"}
        assert _build_item_url(hit) == "https://example.com/article"

    def test_constructs_hn_url_when_url_is_none(self) -> None:
        hit = {"url": None, "objectID": "12345"}
        assert _build_item_url(hit) == "https://news.ycombinator.com/item?id=12345"

    def test_constructs_hn_url_when_url_is_empty(self) -> None:
        hit = {"url": "", "objectID": "12345"}
        assert _build_item_url(hit) == "https://news.ycombinator.com/item?id=12345"

    def test_constructs_hn_url_when_url_missing(self) -> None:
        hit = {"objectID": "12345"}
        assert _build_item_url(hit) == "https://news.ycombinator.com/item?id=12345"


# ── Field Mapping Tests ──


class TestMapHitToItem:
    def test_maps_standard_hit(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="HN",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
        )
        hit = {
            "title": "Test Article",
            "url": "https://example.com/test",
            "author": "testuser",
            "points": 150,
            "story_text": None,
            "num_comments": 42,
            "objectID": "99999",
            "created_at": "2026-03-04T10:00:00.000Z",
        }
        item = _map_hit_to_item(hit, source, "AI")

        assert item["source_id"] == 1
        assert item["title"] == "Test Article"
        assert item["url"] == "https://example.com/test"
        assert item["content_text"] == ""
        assert item["author"] == "testuser"
        assert item["published_at"] is not None
        assert item["published_at"].tzinfo is not None
        assert item["status"] == RawContentStatus.fetched

    def test_maps_ask_hn_with_null_url(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="HN",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
        )
        hit = {
            "title": "Ask HN: Best AI tools?",
            "url": None,
            "author": "asker",
            "points": 100,
            "story_text": "What are the best AI tools?",
            "num_comments": 50,
            "objectID": "88888",
            "created_at": "2026-03-04T10:00:00.000Z",
        }
        item = _map_hit_to_item(hit, source, "AI")

        assert item["url"] == "https://news.ycombinator.com/item?id=88888"
        assert item["content_text"] == "What are the best AI tools?"

    def test_raw_metadata_contains_required_fields(self, db_session: Session) -> None:
        source = Source(
            id=1,
            name="HN",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
        )
        hit = {
            "title": "Test",
            "url": "https://example.com/test",
            "author": "user",
            "points": 200,
            "num_comments": 30,
            "objectID": "77777",
            "created_at": "2026-03-04T10:00:00.000Z",
        }
        item = _map_hit_to_item(hit, source, "LLM")
        meta = item["raw_metadata"]

        assert meta["points"] == 200
        assert meta["num_comments"] == 30
        assert meta["objectID"] == "77777"
        assert meta["hn_url"] == "https://news.ycombinator.com/item?id=77777"
        assert meta["source_url"] == "https://hacker-news.firebaseio.com/v0"
        assert "fetched_at" in meta
        assert meta["search_query"] == "LLM"


# ── Multi-Query Dedup Tests ──


class TestFetchAllQueries:
    @patch("src.sources.hn_fetcher.time.sleep")
    def test_deduplicates_across_queries(self, mock_sleep) -> None:
        fixture = _load_fixture()
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response

        results = _fetch_all_queries(mock_client, ["AI", "LLM"], 50, 50)

        unique_ids = {hit.get("objectID") for hit, _ in results}
        assert len(unique_ids) == len(results)
        assert len(results) == 5

    @patch("src.sources.hn_fetcher.time.sleep")
    def test_respects_delay_between_queries(self, mock_sleep) -> None:
        fixture = _load_fixture()
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response

        _fetch_all_queries(mock_client, ["AI", "LLM", "GPT"], 50, 50)

        assert mock_sleep.call_count == 2

    @patch("src.sources.hn_fetcher.time.sleep")
    def test_returns_results_sorted_by_points_desc(self, mock_sleep) -> None:
        fixture = _load_fixture()
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response

        results = _fetch_all_queries(mock_client, ["AI"], 50, 50)
        points = [hit.get("points") or 0 for hit, _ in results]
        assert points == sorted(points, reverse=True)


# ── Save Items (Dedup + Events) Tests ──


class TestSaveItems:
    def test_saves_new_items(self, db_session: Session) -> None:
        source = Source(
            name="HN",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
        )
        db_session.add(source)
        db_session.flush()

        items = [
            {
                "source_id": source.id,
                "title": "Test 1",
                "url": "https://example.com/1",
                "content_text": "text",
                "author": "user",
                "published_at": datetime(2026, 3, 4, tzinfo=UTC),
                "raw_metadata": {"points": 100},
                "status": RawContentStatus.fetched,
            }
        ]
        new, skipped = _save_items(db_session, items)
        assert new == 1
        assert skipped == 0

    def test_skips_existing_urls(self, db_session: Session) -> None:
        source = Source(
            name="HN",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
        )
        db_session.add(source)
        db_session.flush()

        existing = RawContent(
            source_id=source.id,
            title="Existing",
            url="https://example.com/existing",
            content_text="text",
            raw_metadata={},
            status=RawContentStatus.fetched,
        )
        db_session.add(existing)
        db_session.flush()

        items = [
            {
                "source_id": source.id,
                "title": "Existing Dup",
                "url": "https://example.com/existing",
                "content_text": "text",
                "author": None,
                "published_at": None,
                "raw_metadata": {},
                "status": RawContentStatus.fetched,
            },
            {
                "source_id": source.id,
                "title": "New Item",
                "url": "https://example.com/new",
                "content_text": "text",
                "author": None,
                "published_at": None,
                "raw_metadata": {},
                "status": RawContentStatus.fetched,
            },
        ]
        new, skipped = _save_items(db_session, items)
        assert new == 1
        assert skipped == 1

    def test_creates_content_events(self, db_session: Session) -> None:
        source = Source(
            name="HN",
            url="https://hacker-news.firebaseio.com/v0",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=8,
        )
        db_session.add(source)
        db_session.flush()

        items = [
            {
                "source_id": source.id,
                "title": "Test",
                "url": "https://example.com/event-test",
                "content_text": "text",
                "author": None,
                "published_at": None,
                "raw_metadata": {},
                "status": RawContentStatus.fetched,
            }
        ]
        _save_items(db_session, items)

        events = db_session.execute(select(ContentEvent)).scalars().all()
        assert len(events) == 1
        assert events[0].entity_type == "raw_content"
        assert events[0].from_status is None
        assert events[0].to_status == "fetched"

    def test_empty_items_returns_zero(self, db_session: Session) -> None:
        new, skipped = _save_items(db_session, [])
        assert new == 0
        assert skipped == 0


# ── Integration: fetch_hn_sources ──


class TestFetchHnSources:
    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_successful_fetch_writes_raw_contents(
        self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]
    ) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        assert result.total_sources == 1
        assert result.success_sources == 1
        assert result.failed_sources == 0
        assert result.new_items == 5

        raw_contents = session.execute(select(RawContent)).scalars().all()
        assert len(raw_contents) == 5

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_content_events_created(self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        events = session.execute(select(ContentEvent)).scalars().all()
        assert len(events) == 5
        for event in events:
            assert event.entity_type == "raw_content"
            assert event.from_status is None
            assert event.to_status == "fetched"

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_url_dedup_skips_existing(self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result1 = fetch_hn_sources(session=session, yaml_path=str(yaml_path))
        assert result1.new_items == 5

        result2 = fetch_hn_sources(session=session, yaml_path=str(yaml_path))
        assert result2.new_items == 0
        assert result2.skipped_items == 5

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_only_hn_sources_fetched(self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        rss_source = session.execute(select(Source).where(Source.url == "https://example.com/feed.xml")).scalar_one()
        assert rss_source.success_count == 0
        assert rss_source.fail_count == 0

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_success_count_incremented(self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        hn_source = session.execute(
            select(Source).where(Source.url == "https://hacker-news.firebaseio.com/v0")
        ).scalar_one()
        assert hn_source.success_count == 1
        assert hn_source.last_success_at is not None

    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_failure_increments_fail_count(self, mock_client_cls, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db

        mock_client = MagicMock()
        mock_client.get.side_effect = Exception("Network error")
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        assert result.failed_sources == 1
        hn_source = session.execute(
            select(Source).where(Source.url == "https://hacker-news.firebaseio.com/v0")
        ).scalar_one()
        assert hn_source.fail_count == 1

    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_http_429_rate_limit_handling(self, mock_client_cls, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db

        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_client = MagicMock()
        mock_client.get.side_effect = httpx.HTTPStatusError("Rate limited", request=MagicMock(), response=mock_response)
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        assert result.failed_sources == 1
        assert any("429" in err or "速率限制" in err for err in result.errors)

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_field_mapping_in_db(self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        rc = session.execute(select(RawContent).where(RawContent.url == "https://example.com/openai-gpt5")).scalar_one()
        assert rc.title == "OpenAI Releases GPT-5 with Reasoning Capabilities"
        assert rc.author == "techfan"
        assert rc.published_at is not None
        assert rc.status == RawContentStatus.fetched
        assert rc.raw_metadata["points"] == 350
        assert rc.raw_metadata["num_comments"] == 280
        assert rc.raw_metadata["objectID"] == "40001"
        assert "hn_url" in rc.raw_metadata

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_null_url_constructs_hn_item_url(
        self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]
    ) -> None:
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        ask_hn = session.execute(
            select(RawContent).where(RawContent.url == "https://news.ycombinator.com/item?id=40002")
        ).scalar_one()
        assert ask_hn.title == "Ask HN: What AI tools are you using daily?"
        expected_text = "I'm curious what AI tools everyone is using in their daily workflow. Share your favorites!"
        assert ask_hn.content_text == expected_text

        show_hn = session.execute(
            select(RawContent).where(RawContent.url == "https://news.ycombinator.com/item?id=40004")
        ).scalar_one()
        assert show_hn.title == "Show HN: Open-source AI code reviewer"

    @patch("src.sources.hn_fetcher.time.sleep")
    @patch("src.sources.hn_fetcher.httpx.Client")
    def test_multi_keyword_dedup(self, mock_client_cls, mock_sleep, seeded_db: tuple[Session, Path]) -> None:
        """多关键词搜索返回相同 objectID 时只入库一次。"""
        session, yaml_path = seeded_db
        fixture = _load_fixture()

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.json.return_value = fixture
        mock_response.raise_for_status.return_value = None
        mock_client.get.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = fetch_hn_sources(session=session, yaml_path=str(yaml_path))

        assert result.new_items == 5
        raw_contents = session.execute(select(RawContent)).scalars().all()
        assert len(raw_contents) == 5


# ── CLI Test ──


class TestCLI:
    @patch("src.sources.hn_fetcher.fetch_hn_sources")
    @patch("src.sources.hn_fetcher.logger")
    def test_main_logs_readable_summary(self, mock_logger, mock_fetch, monkeypatch) -> None:
        from src.sources.hn_fetcher import FetchResult, main

        mock_fetch.return_value = FetchResult(
            total_sources=1,
            success_sources=1,
            failed_sources=0,
            new_items=5,
            skipped_items=0,
            errors=[],
        )
        monkeypatch.setattr("sys.argv", ["hn_fetcher"])

        main()

        mock_fetch.assert_called_once_with(yaml_path=None, source_ids=None)
        assert mock_logger.info.call_count >= 1
        assert "抓取汇总" in str(mock_logger.info.call_args_list[-1])

    @patch("src.sources.hn_fetcher.fetch_hn_sources")
    @patch("src.sources.hn_fetcher.logger")
    def test_main_with_args(self, mock_logger, mock_fetch, monkeypatch) -> None:
        from src.sources.hn_fetcher import FetchResult, main

        mock_fetch.return_value = FetchResult()
        monkeypatch.setattr("sys.argv", ["hn_fetcher", "--yaml-path", "/tmp/test.yaml", "--source-ids", "1"])

        main()

        mock_fetch.assert_called_once_with(yaml_path="/tmp/test.yaml", source_ids=[1])
