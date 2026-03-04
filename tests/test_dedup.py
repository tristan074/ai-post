"""Tests for cross-source dedup (Story 1.7)."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.content_event import ContentEvent
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.pipeline.dedup import (
    DedupResult,
    deduplicate_raw_contents,
    normalize_title,
    normalize_url,
)


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


def _make_source(session: Session, name: str = "TestSource") -> Source:
    s = Source(
        name=name,
        url=f"https://{name.lower().replace(' ', '-')}.com/feed",
        source_type=SourceType.content,
        refresh_interval=3600,
        priority=5,
        enabled=True,
    )
    session.add(s)
    session.flush()
    return s


def _make_raw_content(
    session: Session,
    source: Source,
    title: str,
    url: str,
    fetched_at: datetime | None = None,
    status: RawContentStatus = RawContentStatus.fetched,
) -> RawContent:
    rc = RawContent(
        source_id=source.id,
        title=title,
        url=url,
        content_text="sample text",
        raw_metadata={},
        status=status,
        fetched_at=fetched_at or datetime.now(UTC),
    )
    session.add(rc)
    session.flush()
    return rc


# ── URL Normalization Tests ──


class TestNormalizeUrl:
    def test_strips_trailing_slash(self) -> None:
        assert normalize_url("https://example.com/path/") == "https://example.com/path"

    def test_lowercases_scheme_and_host(self) -> None:
        result = normalize_url("HTTPS://EXAMPLE.COM/Path")
        assert result.startswith("https://example.com/")

    def test_removes_utm_params(self) -> None:
        result = normalize_url("https://example.com/page?utm_source=twitter&utm_medium=social&id=5")
        assert "utm_source" not in result
        assert "utm_medium" not in result
        assert "id=5" in result

    def test_removes_fbclid(self) -> None:
        result = normalize_url("https://example.com/page?fbclid=abc123")
        assert "fbclid" not in result

    def test_preserves_meaningful_params(self) -> None:
        result = normalize_url("https://example.com/page?id=42&tab=details")
        assert "id=42" in result
        assert "tab=details" in result

    def test_query_param_order_normalized(self) -> None:
        url1 = "https://example.com/page?a=1&b=2"
        url2 = "https://example.com/page?b=2&a=1"
        assert normalize_url(url1) == normalize_url(url2)

    def test_root_path_normalized(self) -> None:
        result = normalize_url("https://example.com")
        assert result == "https://example.com/"


# ── Title Normalization Tests ──


class TestNormalizeTitle:
    def test_lowercases(self) -> None:
        assert normalize_title("Hello WORLD") == "hello world"

    def test_removes_breaking_prefix(self) -> None:
        result = normalize_title("Breaking: Big news today")
        assert result == "big news today"

    def test_removes_punctuation(self) -> None:
        result = normalize_title("Hello, World! (2026)")
        assert result == "hello world 2026"

    def test_collapses_whitespace(self) -> None:
        result = normalize_title("  hello   world  ")
        assert result == "hello world"

    def test_empty_string(self) -> None:
        assert normalize_title("") == ""


# ── URL Dedup Tests ──


class TestUrlDedup:
    @patch("src.pipeline.dedup.get_settings")
    def test_url_with_tracking_params_treated_as_same(self, mock_settings, db_session: Session) -> None:
        """归一化后 URL 相同（去 utm 参数）→ 保留最早抓取记录。"""
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

        rc1 = _make_raw_content(db_session, source, "Article", "https://example.com/article?id=1", t1)
        rc2 = _make_raw_content(
            db_session, source, "Article UTM", "https://example.com/article?id=1&utm_source=twitter", t2
        )
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.url_duplicates == 1
        db_session.refresh(rc1)
        db_session.refresh(rc2)
        assert rc1.status == RawContentStatus.fetched
        assert rc2.status == RawContentStatus.deduplicated

    @patch("src.pipeline.dedup.get_settings")
    def test_trailing_slash_treated_as_same(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

        _make_raw_content(db_session, source, "A", "https://example.com/page", t1)
        _make_raw_content(db_session, source, "A2", "https://example.com/page/", t2)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.url_duplicates == 1

    @patch("src.pipeline.dedup.get_settings")
    def test_case_insensitive_host_treated_as_same(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

        _make_raw_content(db_session, source, "X", "https://example.com/article", t1)
        _make_raw_content(db_session, source, "Y", "https://EXAMPLE.COM/article", t2)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.url_duplicates == 1

    @patch("src.pipeline.dedup.get_settings")
    def test_three_sources_same_event_keeps_one(self, mock_settings, db_session: Session) -> None:
        """AC #4: 同一事件被 3 个源报道（URL 不同但标题近似），去重后仅保留 1 条。"""
        mock_settings.return_value.dedup_title_similarity_threshold = 80.0
        mock_settings.return_value.dedup_time_window_hours = 72

        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        s3 = _make_source(db_session, "Source C")

        t1 = datetime(2026, 3, 1, 8, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 9, 0, tzinfo=UTC)
        t3 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)

        rc1 = _make_raw_content(db_session, s1, "OpenAI releases GPT-5 with reasoning", "https://a.com/gpt5", t1)
        _make_raw_content(db_session, s2, "OpenAI Releases GPT-5 With Reasoning!", "https://b.com/gpt5-news", t2)
        _make_raw_content(
            db_session, s3, "Breaking: OpenAI releases GPT-5 with reasoning", "https://c.com/gpt5-ann", t3
        )
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.deduplicated_count == 2
        fetched = (
            db_session.execute(select(RawContent).where(RawContent.status == RawContentStatus.fetched)).scalars().all()
        )
        assert len(fetched) == 1
        assert fetched[0].id == rc1.id


# ── Title Similarity Dedup Tests ──


class TestTitleDedup:
    @patch("src.pipeline.dedup.get_settings")
    def test_similar_titles_deduped(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 11, 0, tzinfo=UTC)

        rc1 = _make_raw_content(
            db_session, source, "Google DeepMind announces Gemini 3 model", "https://a.com/gemini3", t1
        )
        rc2 = _make_raw_content(
            db_session, source, "Breaking: Google DeepMind Announces Gemini 3 Model!", "https://b.com/gemini3", t2
        )
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.title_duplicates == 1
        db_session.refresh(rc1)
        db_session.refresh(rc2)
        assert rc1.status == RawContentStatus.fetched
        assert rc2.status == RawContentStatus.deduplicated

    @patch("src.pipeline.dedup.get_settings")
    def test_different_titles_not_deduped(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 11, 0, tzinfo=UTC)

        _make_raw_content(db_session, source, "Apple launches new M5 chip", "https://a.com/m5", t1)
        _make_raw_content(db_session, source, "Microsoft acquires gaming studio", "https://b.com/gaming", t2)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.title_duplicates == 0
        assert result.deduplicated_count == 0

    @patch("src.pipeline.dedup.get_settings")
    def test_title_dedup_respects_threshold(self, mock_settings, db_session: Session) -> None:
        """高阈值时，中等相似的标题不应被去重。"""
        mock_settings.return_value.dedup_title_similarity_threshold = 95.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 11, 0, tzinfo=UTC)

        _make_raw_content(
            db_session, source, "Tesla stock surges after new factory announcement", "https://a.com/tesla", t1
        )
        _make_raw_content(
            db_session, source, "Tesla shares rise amid factory expansion plans in Europe", "https://b.com/tesla", t2
        )
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.title_duplicates == 0

    @patch("src.pipeline.dedup.get_settings")
    def test_title_dedup_outside_time_window_skipped(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 24

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = t1 + timedelta(hours=48)

        _make_raw_content(db_session, source, "Same title here", "https://a.com/1", t1)
        _make_raw_content(db_session, source, "Same title here", "https://b.com/1", t2)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.title_duplicates == 0


# ── Status & Event Tests ──


class TestStatusAndEvents:
    @patch("src.pipeline.dedup.get_settings")
    def test_content_event_created_for_url_dedup(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

        rc1 = _make_raw_content(db_session, source, "A", "https://example.com/same?v=1", t1)
        rc2 = _make_raw_content(db_session, source, "B", "https://example.com/same/?v=1&utm_source=x", t2)
        db_session.commit()

        deduplicate_raw_contents(session=db_session)

        events = (
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "raw_content",
                    ContentEvent.to_status == "deduplicated",
                )
            )
            .scalars()
            .all()
        )

        assert len(events) == 1
        assert events[0].entity_id == rc2.id
        assert events[0].from_status == "fetched"
        assert events[0].event_metadata["reason"] == "url_exact"
        assert events[0].event_metadata["canonical_id"] == rc1.id

    @patch("src.pipeline.dedup.get_settings")
    def test_content_event_created_for_title_dedup(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 80.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 11, 0, tzinfo=UTC)

        rc1 = _make_raw_content(db_session, source, "Major AI breakthrough announced", "https://a.com/1", t1)
        rc2 = _make_raw_content(db_session, source, "Major AI Breakthrough Announced Today", "https://b.com/1", t2)
        db_session.commit()

        deduplicate_raw_contents(session=db_session)

        events = (
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "raw_content",
                    ContentEvent.to_status == "deduplicated",
                )
            )
            .scalars()
            .all()
        )

        title_events = [e for e in events if e.event_metadata.get("reason") == "title_similarity"]
        assert len(title_events) == 1
        assert title_events[0].entity_id == rc2.id
        assert title_events[0].event_metadata["canonical_id"] == rc1.id
        assert "similarity_score" in title_events[0].event_metadata


# ── Idempotency Tests ──


class TestIdempotency:
    @patch("src.pipeline.dedup.get_settings")
    def test_second_run_produces_no_changes(self, mock_settings, db_session: Session) -> None:
        """AC: 幂等执行 — 第二次不应再产生新增去重。"""
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

        _make_raw_content(db_session, source, "Article", "https://example.com/same-a", t1)
        _make_raw_content(db_session, source, "Article dup", "https://example.com/same-a/", t2)
        db_session.commit()

        result1 = deduplicate_raw_contents(session=db_session)
        assert result1.deduplicated_count == 1

        result2 = deduplicate_raw_contents(session=db_session)
        assert result2.deduplicated_count == 0

    @patch("src.pipeline.dedup.get_settings")
    def test_already_deduplicated_not_reprocessed(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        _make_raw_content(db_session, source, "Old", "https://example.com/old", status=RawContentStatus.deduplicated)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)
        assert result.total_candidates == 0


# ── Validation Tests ──


class TestValidation:
    @patch("src.pipeline.dedup.get_settings")
    def test_threshold_below_zero_raises(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        with pytest.raises(ValueError, match="threshold must be within"):
            deduplicate_raw_contents(session=db_session, threshold=-1)

    @patch("src.pipeline.dedup.get_settings")
    def test_threshold_above_hundred_raises(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        with pytest.raises(ValueError, match="threshold must be within"):
            deduplicate_raw_contents(session=db_session, threshold=101)


# ── Source Filter Tests ──


class TestSourceFilter:
    @patch("src.pipeline.dedup.get_settings")
    def test_source_ids_filter(self, mock_settings, db_session: Session) -> None:
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

        _make_raw_content(db_session, s1, "A", "https://a.com/x", t1)
        _make_raw_content(db_session, s1, "A dup", "https://a.com/x/", t2)
        _make_raw_content(db_session, s2, "B", "https://b.com/y", t1)
        _make_raw_content(db_session, s2, "B dup", "https://b.com/y/", t2)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session, source_ids=[s1.id])

        assert result.total_candidates == 2
        assert result.url_duplicates == 1


# ── DedupResult Dataclass Tests ──


class TestDedupResult:
    def test_default_values(self) -> None:
        r = DedupResult()
        assert r.total_candidates == 0
        assert r.url_duplicates == 0
        assert r.title_duplicates == 0
        assert r.deduplicated_count == 0
        assert r.kept_count == 0
        assert r.errors == []


# ── CLI Test ──


class TestCLI:
    @patch("src.pipeline.dedup.deduplicate_raw_contents")
    @patch("src.pipeline.dedup.logger")
    def test_main_calls_dedup_and_logs(self, mock_logger, mock_dedup, monkeypatch) -> None:
        from src.pipeline.dedup import main

        mock_dedup.return_value = DedupResult(
            total_candidates=10,
            url_duplicates=3,
            title_duplicates=2,
            deduplicated_count=5,
            kept_count=5,
        )
        monkeypatch.setattr("sys.argv", ["dedup"])

        main()

        mock_dedup.assert_called_once_with(threshold=None, source_ids=None)
        assert mock_logger.info.call_count >= 1

    @patch("src.pipeline.dedup.deduplicate_raw_contents")
    @patch("src.pipeline.dedup.logger")
    def test_main_with_args(self, mock_logger, mock_dedup, monkeypatch) -> None:
        from src.pipeline.dedup import main

        mock_dedup.return_value = DedupResult()
        monkeypatch.setattr("sys.argv", ["dedup", "--threshold", "90.0", "--source-ids", "1", "2"])

        main()

        mock_dedup.assert_called_once_with(threshold=90.0, source_ids=[1, 2])


# ── Log Summary Tests ──


class TestLogSummary:
    @patch("src.pipeline.dedup.get_settings")
    def test_summary_log_values(self, mock_settings, db_session: Session) -> None:
        """AC #6: loguru 记录摘要日志（去重前数量、去重后数量、移除数量）。"""
        mock_settings.return_value.dedup_title_similarity_threshold = 85.0
        mock_settings.return_value.dedup_time_window_hours = 72

        source = _make_source(db_session)
        t1 = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
        t3 = datetime(2026, 3, 1, 14, 0, tzinfo=UTC)

        _make_raw_content(db_session, source, "Unique", "https://a.com/unique", t1)
        _make_raw_content(db_session, source, "Dup1", "https://b.com/same-article", t2)
        _make_raw_content(db_session, source, "Dup2", "https://b.com/same-article/", t3)
        db_session.commit()

        result = deduplicate_raw_contents(session=db_session)

        assert result.total_candidates == 3
        assert result.deduplicated_count == 1
        assert result.kept_count == 2
