"""Tests for multi-source consensus scoring pipeline (Story 2.2)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, ContentEvent, RawContent, RawContentStatus, Source, SourceType, Topic
from src.db.models.topic import TopicStatus
from src.pipeline.scoring import ScoreResult, score_topics


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    session = factory()
    yield session
    session.close()


def _make_source(
    session: Session,
    name: str,
    source_type: SourceType = SourceType.content,
    priority: int = 1,
) -> Source:
    source = Source(
        name=name,
        url=f"https://{name.lower().replace(' ', '-')}.example.com/feed",
        source_type=source_type,
        refresh_interval=3600,
        priority=priority,
        enabled=True,
    )
    session.add(source)
    session.flush()
    return source


def _make_raw_content(
    session: Session,
    source: Source,
    title: str,
    url: str,
    raw_metadata: dict | None = None,
    status: RawContentStatus = RawContentStatus.clustered,
) -> RawContent:
    row = RawContent(
        source_id=source.id,
        title=title,
        url=url,
        content_text=f"{title} full content",
        raw_metadata=raw_metadata or {},
        status=status,
        fetched_at=datetime.now(UTC),
    )
    session.add(row)
    session.flush()
    return row


def _make_topic(session: Session, raw_contents: list[RawContent], source_count: int | None = None) -> Topic:
    sc = source_count if source_count is not None else len({rc.source_id for rc in raw_contents})
    topic = Topic(
        consensus_score=0.0,
        source_count=sc,
        heat_signals={},
        status=TopicStatus.scored,
    )
    session.add(topic)
    session.flush()
    for rc in raw_contents:
        topic.raw_contents.append(rc)
    session.flush()
    return topic


def _mock_settings():
    """Return a mock settings object with scoring defaults."""
    from src.config.settings import Settings

    return Settings(
        database_url="sqlite:///:memory:",
        scoring_source_weight_single=1.0,
        scoring_source_weight_double=2.5,
        scoring_source_weight_multi=5.0,
        scoring_hn_weight=2.0,
        scoring_hn_max_points=500,
        scoring_newsletter_weight=1.5,
        scoring_techmeme_weight=3.0,
        scoring_trigger_weight=4.0,
        scoring_diversity_weight=1.0,
    )


class TestScoringMultiSourceConsensus:
    """AC #3: 3+ 源话题评分显著高于 1 源话题。"""

    @patch("src.pipeline.scoring.get_settings")
    def test_three_sources_score_much_higher_than_single_source(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        s1 = _make_source(db_session, "Source A")
        s2 = _make_source(db_session, "Source B")
        s3 = _make_source(db_session, "Source C")
        s4 = _make_source(db_session, "Source D")

        rc_single = _make_raw_content(db_session, s4, "Single source topic", "https://d.example.com/1")
        topic_single = _make_topic(db_session, [rc_single], source_count=1)

        rc1 = _make_raw_content(db_session, s1, "Multi source topic A", "https://a.example.com/1")
        rc2 = _make_raw_content(db_session, s2, "Multi source topic B", "https://b.example.com/1")
        rc3 = _make_raw_content(db_session, s3, "Multi source topic C", "https://c.example.com/1")
        topic_multi = _make_topic(db_session, [rc1, rc2, rc3], source_count=3)
        db_session.commit()

        result = score_topics(session=db_session)

        db_session.refresh(topic_single)
        db_session.refresh(topic_multi)

        assert result.scored_count == 2
        assert topic_multi.consensus_score > topic_single.consensus_score
        assert topic_multi.consensus_score >= topic_single.consensus_score * 2


class TestHeatSignals:
    """AC #2: heat_signals JSON 包含所有信号字段。"""

    @patch("src.pipeline.scoring.get_settings")
    def test_heat_signals_contains_all_fields(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        s1 = _make_source(db_session, "Source A")
        rc1 = _make_raw_content(db_session, s1, "Topic A", "https://a.example.com/1")
        topic = _make_topic(db_session, [rc1])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic)

        expected_keys = {
            "source_count",
            "techmeme_position",
            "hn_points",
            "newsletter_count",
            "trigger_source",
            "source_type_diversity",
        }
        assert set(topic.heat_signals.keys()) == expected_keys

    @patch("src.pipeline.scoring.get_settings")
    def test_hn_points_extracted_from_raw_metadata(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        hn_source = _make_source(db_session, "Hacker News", source_type=SourceType.community)
        rc = _make_raw_content(
            db_session,
            hn_source,
            "HN Post",
            "https://hn.example.com/1",
            raw_metadata={"points": 350, "num_comments": 120},
        )
        topic = _make_topic(db_session, [rc])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic)

        assert topic.heat_signals["hn_points"] == 350
        assert topic.consensus_score > 0

    @patch("src.pipeline.scoring.get_settings")
    def test_hn_points_missing_safely_defaults_to_zero(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        hn_source = _make_source(db_session, "Hacker News", source_type=SourceType.community)
        rc = _make_raw_content(db_session, hn_source, "HN Post No Points", "https://hn.example.com/2", raw_metadata={})
        topic = _make_topic(db_session, [rc])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic)

        assert topic.heat_signals["hn_points"] == 0

    @patch("src.pipeline.scoring.get_settings")
    def test_techmeme_source_adds_bonus(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        tm_source = _make_source(db_session, "Techmeme", source_type=SourceType.discovery)
        other_source = _make_source(db_session, "Other Blog")

        rc_tm = _make_raw_content(db_session, tm_source, "Techmeme story", "https://tm.example.com/1")
        rc_other = _make_raw_content(db_session, other_source, "Other story", "https://other.example.com/1")

        topic_with_tm = _make_topic(db_session, [rc_tm])
        topic_without_tm = _make_topic(db_session, [rc_other])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic_with_tm)
        db_session.refresh(topic_without_tm)

        assert topic_with_tm.heat_signals["techmeme_position"] is True
        assert topic_without_tm.heat_signals["techmeme_position"] is False
        assert topic_with_tm.consensus_score > topic_without_tm.consensus_score

    @patch("src.pipeline.scoring.get_settings")
    def test_trigger_source_adds_bonus(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        trigger_src = _make_source(db_session, "OpenAI Blog", source_type=SourceType.trigger)
        normal_src = _make_source(db_session, "Normal Blog")

        rc_trigger = _make_raw_content(db_session, trigger_src, "Official release", "https://trigger.example.com/1")
        rc_normal = _make_raw_content(db_session, normal_src, "Normal post", "https://normal.example.com/1")

        topic_trigger = _make_topic(db_session, [rc_trigger])
        topic_normal = _make_topic(db_session, [rc_normal])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic_trigger)
        db_session.refresh(topic_normal)

        assert topic_trigger.heat_signals["trigger_source"] is True
        assert topic_normal.heat_signals["trigger_source"] is False
        assert topic_trigger.consensus_score > topic_normal.consensus_score

    @patch("src.pipeline.scoring.get_settings")
    def test_newsletter_count_scoring(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        nl1 = _make_source(db_session, "TLDR AI", source_type=SourceType.discovery)
        nl2 = _make_source(db_session, "The Rundown AI", source_type=SourceType.discovery)
        normal = _make_source(db_session, "Random Blog")

        rc1 = _make_raw_content(db_session, nl1, "NL topic A", "https://nl1.example.com/1")
        rc2 = _make_raw_content(db_session, nl2, "NL topic B", "https://nl2.example.com/1")
        rc3 = _make_raw_content(db_session, normal, "Normal topic", "https://normal.example.com/1")

        topic_nl = _make_topic(db_session, [rc1, rc2], source_count=2)
        topic_normal = _make_topic(db_session, [rc3], source_count=1)
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic_nl)
        db_session.refresh(topic_normal)

        assert topic_nl.heat_signals["newsletter_count"] == 2
        assert topic_normal.heat_signals["newsletter_count"] == 0

    @patch("src.pipeline.scoring.get_settings")
    def test_newsletter_keyword_matching_not_only_exact_names(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        nl_like = _make_source(db_session, "AI Newsletter Daily", source_type=SourceType.discovery)
        rc = _make_raw_content(db_session, nl_like, "Newsletter topic", "https://nl-like.example.com/1")
        topic = _make_topic(db_session, [rc])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic)

        assert topic.heat_signals["newsletter_count"] == 1


class TestStatusAndEvents:
    """AC #4: Topic.status 更新为 scored，写入 ContentEvent。"""

    @patch("src.pipeline.scoring.get_settings")
    def test_status_updated_and_event_created(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        s1 = _make_source(db_session, "Source A")
        rc1 = _make_raw_content(db_session, s1, "Topic A", "https://a.example.com/1")
        topic = _make_topic(db_session, [rc1])
        db_session.commit()

        score_topics(session=db_session)
        db_session.refresh(topic)

        assert topic.status == TopicStatus.scored

        events = list(
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.entity_id == topic.id,
                    ContentEvent.to_status == "scored",
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        assert events[0].event_metadata["reason"] == "consensus_scored"
        assert events[0].event_metadata["consensus_score"] == topic.consensus_score


class TestTopNOutput:
    """AC #5: 按 consensus_score 降序排列 Top N。"""

    @patch("src.pipeline.scoring.get_settings")
    def test_top5_ordered_by_score_descending(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        sources = [_make_source(db_session, f"Source {i}") for i in range(6)]
        topics = []
        for i in range(6):
            rc = _make_raw_content(db_session, sources[i], f"Topic {i}", f"https://s{i}.example.com/{i}")
            t = _make_topic(db_session, [rc], source_count=i + 1)
            topics.append(t)
        db_session.commit()

        result = score_topics(session=db_session, top_n=5)

        assert len(result.top5) == 5
        scores = [item["consensus_score"] for item in result.top5]
        assert scores == sorted(scores, reverse=True)

    @patch("src.pipeline.scoring.get_settings")
    def test_top5_contains_required_fields(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        s1 = _make_source(db_session, "Source A")
        rc1 = _make_raw_content(db_session, s1, "Topic A", "https://a.example.com/1")
        _make_topic(db_session, [rc1])
        db_session.commit()

        result = score_topics(session=db_session)

        assert len(result.top5) == 1
        item = result.top5[0]
        assert "rank" in item
        assert "titles" in item
        assert "consensus_score" in item
        assert "source_count" in item
        assert "source_names" in item


class TestIdempotency:
    """幂等执行：重复运行不产生重复事件。"""

    @patch("src.pipeline.scoring.get_settings")
    def test_second_run_does_not_create_duplicate_events(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        s1 = _make_source(db_session, "Source A")
        rc1 = _make_raw_content(db_session, s1, "Topic A", "https://a.example.com/1")
        _make_topic(db_session, [rc1])
        db_session.commit()

        first = score_topics(session=db_session)
        second = score_topics(session=db_session)

        assert first.scored_count == 1
        assert second.scored_count == 1

        events = list(
            db_session.execute(select(ContentEvent).where(ContentEvent.entity_type == "topic")).scalars().all()
        )
        assert len(events) == 1


class TestEmptyInput:
    """无候选话题时返回空结果不报错。"""

    @patch("src.pipeline.scoring.get_settings")
    def test_no_topics_returns_empty_result(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        result = score_topics(session=db_session)

        assert result.scored_count == 0
        assert result.skipped_count == 0
        assert result.error_count == 0
        assert result.top5 == []


class TestScoreResult:
    def test_default_values(self) -> None:
        result = ScoreResult()
        assert result.scored_count == 0
        assert result.skipped_count == 0
        assert result.top5 == []
        assert result.error_count == 0
        assert result.errors == []


class TestCLI:
    @patch("src.pipeline.scoring.score_topics")
    @patch("src.pipeline.scoring.logger")
    def test_main_calls_score_and_logs(self, mock_logger, mock_score, monkeypatch) -> None:
        from src.pipeline.scoring import main

        mock_score.return_value = ScoreResult(scored_count=5, skipped_count=0, error_count=0)
        monkeypatch.setattr("sys.argv", ["scoring"])

        main()

        mock_score.assert_called_once_with(top_n=5)
        assert mock_logger.info.call_count >= 1

    @patch("src.pipeline.scoring.score_topics")
    @patch("src.pipeline.scoring.logger")
    def test_main_with_top_n_arg(self, mock_logger, mock_score, monkeypatch) -> None:
        from src.pipeline.scoring import main

        mock_score.return_value = ScoreResult()
        monkeypatch.setattr("sys.argv", ["scoring", "--top-n", "10"])

        main()

        mock_score.assert_called_once_with(top_n=10)
