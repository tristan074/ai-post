"""Tests for hot/warm classification pipeline (Story 2.4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, RawContent, RawContentStatus, Source, SourceType, Topic
from src.db.models.content_event import ContentEvent
from src.db.models.topic import TopicClassification, TopicStatus
from src.pipeline.classifier import ClassifyResult, classify_topics, list_classified_topics


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    session = factory()
    yield session
    session.close()


def _make_source(session: Session, name: str = "Test Source") -> Source:
    source = Source(
        name=name,
        url=f"https://{name.lower().replace(' ', '-')}.example.com/feed",
        source_type=SourceType.content,
        refresh_interval=3600,
        priority=1,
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
    published_at: datetime | None = None,
) -> RawContent:
    row = RawContent(
        source_id=source.id,
        title=title,
        url=url,
        content_text="Some content about AI technology",
        raw_metadata={},
        status=RawContentStatus.clustered,
        fetched_at=datetime.now(UTC),
        published_at=published_at,
    )
    session.add(row)
    session.flush()
    return row


def _make_topic(
    session: Session,
    raw_contents: list[RawContent],
    *,
    status: TopicStatus = TopicStatus.scored,
    consensus_score: float = 1.0,
    classification: TopicClassification = TopicClassification.unknown,
    summary_zh: str | None = "默认摘要",
) -> Topic:
    topic = Topic(
        consensus_score=consensus_score,
        source_count=len({rc.source_id for rc in raw_contents}),
        heat_signals={},
        status=status,
        classification=classification,
        summary_zh=summary_zh,
    )
    session.add(topic)
    session.flush()
    for rc in raw_contents:
        topic.raw_contents.append(rc)
    session.flush()
    return topic


def _mock_settings(**overrides):
    from src.config.settings import Settings

    defaults = {
        "database_url": "sqlite:///:memory:",
        "hot_score_threshold": 0.7,
        "warm_score_threshold": 0.3,
    }
    defaults.update(overrides)
    return Settings(**defaults)


class TestHighScoreHot:
    """AC #1: consensus_score >= hot_score_threshold 的 Topic 分类为 hot。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_high_score_classified_hot(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Hot topic", "https://a.example.com/hot1")
        topic = _make_topic(db_session, [rc], consensus_score=0.8)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert result.classified_count == 1
        assert result.hot_count == 1
        assert topic.classification == TopicClassification.hot

    @patch("src.pipeline.classifier.get_settings")
    def test_exact_hot_threshold(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Exact hot", "https://a.example.com/hot2")
        topic = _make_topic(db_session, [rc], consensus_score=0.7)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert result.hot_count == 1
        assert topic.classification == TopicClassification.hot


class TestMidScoreWarm:
    """AC #2: warm_score_threshold <= score < hot_score_threshold 的 Topic 分类为 warm。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_mid_score_classified_warm(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Warm topic", "https://a.example.com/warm1")
        topic = _make_topic(db_session, [rc], consensus_score=0.5)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert result.warm_count == 1
        assert topic.classification == TopicClassification.warm


class TestLowScoreWarm:
    """AC #2 补充: score < warm_score_threshold 的 Topic 也归为 warm（不丢弃）。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_low_score_classified_warm(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Low topic", "https://a.example.com/low1")
        topic = _make_topic(db_session, [rc], consensus_score=0.1)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert result.warm_count == 1
        assert topic.classification == TopicClassification.warm


class TestStatusAndContentEvent:
    """AC #4: 分类后 status 变为 classified，ContentEvent 正确写入。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_status_updated_to_classified(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Status topic", "https://a.example.com/st1")
        topic = _make_topic(db_session, [rc], consensus_score=0.8)
        db_session.commit()

        classify_topics(session=db_session)

        db_session.refresh(topic)
        assert topic.status == TopicStatus.classified

    @patch("src.pipeline.classifier.get_settings")
    def test_content_event_written(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Event topic", "https://a.example.com/ev1")
        topic = _make_topic(db_session, [rc], consensus_score=0.8)
        db_session.commit()

        classify_topics(session=db_session)

        events = list(
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.entity_id == topic.id,
                    ContentEvent.to_status == "classified",
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        assert events[0].from_status == "scored"
        assert events[0].event_metadata["classification"] == "hot"
        assert events[0].event_metadata["consensus_score"] == topic.consensus_score

    @patch("src.pipeline.classifier.get_settings")
    def test_no_duplicate_content_event(self, mock_gs, db_session: Session) -> None:
        """幂等：已有 classified 事件时不重复写入。"""
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Dup event topic", "https://a.example.com/dup1")
        topic = _make_topic(db_session, [rc], consensus_score=0.8)
        db_session.add(
            ContentEvent(
                entity_type="topic",
                entity_id=topic.id,
                from_status="scored",
                to_status="classified",
                event_metadata={"classification": "hot"},
            )
        )
        db_session.commit()

        classify_topics(session=db_session)

        events = list(
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.entity_id == topic.id,
                    ContentEvent.to_status == "classified",
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1


class TestSkipClassified:
    """AC #6: 默认跳过已 classified 的 Topic（skipped_count 正确）。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_already_classified_skipped(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Classified topic", "https://a.example.com/skip1")
        _make_topic(
            db_session,
            [rc],
            status=TopicStatus.classified,
            consensus_score=0.8,
            classification=TopicClassification.hot,
        )
        db_session.commit()

        result = classify_topics(session=db_session)

        assert result.classified_count == 0
        assert result.skipped_count == 1

    @patch("src.pipeline.classifier.get_settings")
    def test_scored_without_summary_skipped(self, mock_gs, db_session: Session) -> None:
        """AC #1: 仅处理已评分且已生成摘要的话题。"""
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "No summary", "https://a.example.com/skip2")
        topic = _make_topic(
            db_session,
            [rc],
            status=TopicStatus.scored,
            consensus_score=0.8,
            summary_zh=None,
        )
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert result.classified_count == 0
        assert result.skipped_count == 1
        assert topic.status == TopicStatus.scored


class TestForceReclassify:
    """AC #6: force=True 时重新分类已 classified 的 Topic。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_force_reclassifies(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Force topic", "https://a.example.com/force1")
        topic = _make_topic(
            db_session,
            [rc],
            status=TopicStatus.classified,
            consensus_score=0.8,
            classification=TopicClassification.warm,
        )
        db_session.commit()

        result = classify_topics(session=db_session, force=True)

        db_session.refresh(topic)
        assert result.classified_count == 1
        assert topic.classification == TopicClassification.hot


class TestListClassifiedTopics:
    """AC #5: 热/温内容池可分别独立查询。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_list_filter_hot(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Hot item", "https://a.example.com/list1")
        rc2 = _make_raw_content(db_session, src, "Warm item", "https://a.example.com/list2")
        _make_topic(
            db_session,
            [rc1],
            status=TopicStatus.classified,
            consensus_score=0.9,
            classification=TopicClassification.hot,
        )
        _make_topic(
            db_session,
            [rc2],
            status=TopicStatus.classified,
            consensus_score=0.4,
            classification=TopicClassification.warm,
        )
        db_session.commit()

        hot_items = list_classified_topics(db_session, classification="hot")
        warm_items = list_classified_topics(db_session, classification="warm")
        all_items = list_classified_topics(db_session)

        assert len(hot_items) == 1
        assert hot_items[0]["classification"] == "hot"
        assert len(warm_items) == 1
        assert warm_items[0]["classification"] == "warm"
        assert len(all_items) == 2

    def test_list_ordered_by_score_desc(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Low score", "https://a.example.com/ord1")
        rc2 = _make_raw_content(db_session, src, "High score", "https://a.example.com/ord2")
        _make_topic(
            db_session,
            [rc1],
            status=TopicStatus.classified,
            consensus_score=0.2,
            classification=TopicClassification.warm,
        )
        _make_topic(
            db_session,
            [rc2],
            status=TopicStatus.classified,
            consensus_score=0.9,
            classification=TopicClassification.hot,
        )
        db_session.commit()

        items = list_classified_topics(db_session)

        assert items[0]["consensus_score"] > items[1]["consensus_score"]

    def test_summary_truncated_at_80(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Summary topic", "https://a.example.com/trunc1")
        long_summary = "摘" * 100
        _make_topic(
            db_session,
            [rc],
            status=TopicStatus.classified,
            consensus_score=0.5,
            classification=TopicClassification.warm,
            summary_zh=long_summary,
        )
        db_session.commit()

        items = list_classified_topics(db_session)

        assert len(items[0]["summary_zh"]) == 80


class TestErrorHandling:
    """AC: 单个 Topic 分类失败不影响其他 Topic。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_single_failure_does_not_block_others(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Error topic", "https://a.example.com/errt1")
        rc2 = _make_raw_content(db_session, src, "OK topic", "https://a.example.com/errt2")
        topic_err = _make_topic(db_session, [rc1], consensus_score=0.5, summary_zh="有摘要")
        topic_ok = _make_topic(db_session, [rc2], consensus_score=0.9, summary_zh="有摘要")
        db_session.commit()

        with patch("src.pipeline.classifier._is_timely", side_effect=RuntimeError("db error")):
            result = classify_topics(session=db_session)

        # All topics fail in this branch due to global patched exception.
        assert result.error_count == 2
        assert len(result.errors) == 2
        assert any(f"topic_id={topic_err.id}" in err for err in result.errors)
        assert any(f"topic_id={topic_ok.id}" in err for err in result.errors)

    @patch("src.pipeline.classifier.get_settings")
    def test_single_topic_failure_does_not_block_other_success(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Error topic", "https://a.example.com/errt3")
        rc2 = _make_raw_content(db_session, src, "OK topic", "https://a.example.com/errt4")
        topic_err = _make_topic(db_session, [rc1], consensus_score=0.5, summary_zh="有摘要")
        topic_ok = _make_topic(db_session, [rc2], consensus_score=0.9, summary_zh="有摘要")
        db_session.commit()

        with patch("src.pipeline.classifier._is_timely") as mock_timely:
            mock_timely.side_effect = [RuntimeError("db error"), False]
            result = classify_topics(session=db_session)

        db_session.refresh(topic_err)
        db_session.refresh(topic_ok)
        assert result.error_count == 1
        assert result.classified_count == 1
        assert any(f"topic_id={topic_err.id}" in err for err in result.errors)
        assert topic_err.status == TopicStatus.scored
        assert topic_ok.status == TopicStatus.classified


class TestEmptyInput:
    """无 scored 话题时返回空结果不报错。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_no_scored_topics_returns_empty(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        result = classify_topics(session=db_session)

        assert result.classified_count == 0
        assert result.hot_count == 0
        assert result.warm_count == 0
        assert result.skipped_count == 0
        assert result.error_count == 0
        assert result.errors == []


class TestTimeliness:
    """时效性增强：24h 内发布 + warm 阈值以上 → 提升为 hot。"""

    @patch("src.pipeline.classifier.get_settings")
    def test_timely_warm_score_promoted_to_hot(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        recent_time = datetime.now(UTC) - timedelta(hours=6)
        rc = _make_raw_content(db_session, src, "Timely topic", "https://a.example.com/time1", published_at=recent_time)
        topic = _make_topic(db_session, [rc], consensus_score=0.5)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert topic.classification == TopicClassification.hot
        assert result.hot_count == 1

    @patch("src.pipeline.classifier.get_settings")
    def test_non_timely_warm_score_stays_warm(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        old_time = datetime.now(UTC) - timedelta(hours=48)
        rc = _make_raw_content(db_session, src, "Old topic", "https://a.example.com/time2", published_at=old_time)
        topic = _make_topic(db_session, [rc], consensus_score=0.5)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert topic.classification == TopicClassification.warm
        assert result.warm_count == 1

    @patch("src.pipeline.classifier.get_settings")
    def test_below_warm_threshold_stays_warm_even_timely(self, mock_gs, db_session: Session) -> None:
        """低于 warm_score_threshold 的不受时效性增强影响。"""
        mock_gs.return_value = _mock_settings()

        src = _make_source(db_session)
        recent_time = datetime.now(UTC) - timedelta(hours=1)
        rc = _make_raw_content(db_session, src, "Low timely", "https://a.example.com/time3", published_at=recent_time)
        topic = _make_topic(db_session, [rc], consensus_score=0.2)
        db_session.commit()

        result = classify_topics(session=db_session)

        db_session.refresh(topic)
        assert topic.classification == TopicClassification.warm
        assert result.warm_count == 1


class TestClassifyResult:
    def test_default_values(self) -> None:
        result = ClassifyResult()
        assert result.classified_count == 0
        assert result.hot_count == 0
        assert result.warm_count == 0
        assert result.skipped_count == 0
        assert result.error_count == 0
        assert result.errors == []


class TestCLI:
    @patch("src.pipeline.classifier.classify_topics")
    @patch("src.pipeline.classifier.logger")
    def test_main_calls_classify(self, mock_logger, mock_classify, monkeypatch) -> None:
        from src.pipeline.classifier import main

        mock_classify.return_value = ClassifyResult(classified_count=3, hot_count=2, warm_count=1)
        monkeypatch.setattr("sys.argv", ["classifier"])

        main()

        mock_classify.assert_called_once_with(force=False)

    @patch("src.pipeline.classifier.classify_topics")
    @patch("src.pipeline.classifier.logger")
    def test_main_with_force(self, mock_logger, mock_classify, monkeypatch) -> None:
        from src.pipeline.classifier import main

        mock_classify.return_value = ClassifyResult()
        monkeypatch.setattr("sys.argv", ["classifier", "--force"])

        main()

        mock_classify.assert_called_once_with(force=True)

    def test_main_with_invalid_list_value(self, monkeypatch) -> None:
        from src.pipeline.classifier import main

        monkeypatch.setattr("sys.argv", ["classifier", "--list", "foo"])
        with pytest.raises(SystemExit):
            main()
