"""Tests for candidate topic browsing and classification override (Story 2.5)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, RawContent, RawContentStatus, Source, SourceType, Topic
from src.db.models.content_event import ContentEvent
from src.db.models.topic import TopicClassification, TopicStatus
from src.pipeline.browser import browse_candidates, main, override_classification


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
    content_text: str = "Some content about AI technology",
) -> RawContent:
    row = RawContent(
        source_id=source.id,
        title=title,
        url=url,
        content_text=content_text,
        raw_metadata={},
        status=RawContentStatus.clustered,
        fetched_at=datetime.now(UTC),
    )
    session.add(row)
    session.flush()
    return row


def _make_classified_topic(
    session: Session,
    raw_contents: list[RawContent],
    *,
    consensus_score: float = 1.0,
    classification: TopicClassification = TopicClassification.hot,
    summary_zh: str | None = "默认摘要",
    status: TopicStatus = TopicStatus.classified,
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


class TestBrowseCandidatesOrder:
    """AC #1: 列表按 consensus_score 降序排列。"""

    def test_ordered_by_score_desc(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Low", "https://a.example.com/low")
        rc2 = _make_raw_content(db_session, src, "High", "https://a.example.com/high")
        rc3 = _make_raw_content(db_session, src, "Mid", "https://a.example.com/mid")
        _make_classified_topic(db_session, [rc1], consensus_score=0.3)
        _make_classified_topic(db_session, [rc2], consensus_score=0.9)
        _make_classified_topic(db_session, [rc3], consensus_score=0.6)
        db_session.commit()

        items = browse_candidates(session=db_session)

        assert len(items) == 3
        assert items[0].consensus_score == 0.9
        assert items[1].consensus_score == 0.6
        assert items[2].consensus_score == 0.3


class TestCandidateItemFields:
    """AC #2: 每条含正确的 title、score、source_count、classification、summary_zh（截断）、recommended_source。"""

    def test_fields_populated_correctly(self, db_session: Session) -> None:
        src = _make_source(db_session, name="TechCrunch")
        rc = _make_raw_content(
            db_session,
            src,
            "AI Breakthrough",
            "https://a.example.com/f1",
            content_text="A" * 500,
        )
        topic = _make_classified_topic(
            db_session,
            [rc],
            consensus_score=0.85,
            classification=TopicClassification.hot,
            summary_zh="这是一条关于AI突破的新闻摘要",
        )
        db_session.commit()

        items = browse_candidates(session=db_session)

        assert len(items) == 1
        item = items[0]
        assert item.rank == 1
        assert item.topic_id == topic.id
        assert item.title == "AI Breakthrough"
        assert item.consensus_score == 0.85
        assert item.source_count == 1
        assert item.classification == "hot"
        assert item.summary_zh == "这是一条关于AI突破的新闻摘要"
        assert item.recommended_source == "TechCrunch"

    def test_summary_truncated_at_100(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Title", "https://a.example.com/trunc")
        long_summary = "摘" * 150
        _make_classified_topic(db_session, [rc], summary_zh=long_summary)
        db_session.commit()

        items = browse_candidates(session=db_session)

        assert len(items[0].summary_zh) == 100


class TestClassificationFilter:
    """AC #5: 支持按分类过滤。"""

    def test_filter_hot_only(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Hot", "https://a.example.com/fhot")
        rc2 = _make_raw_content(db_session, src, "Warm", "https://a.example.com/fwarm")
        _make_classified_topic(db_session, [rc1], classification=TopicClassification.hot)
        _make_classified_topic(db_session, [rc2], classification=TopicClassification.warm)
        db_session.commit()

        items = browse_candidates(session=db_session, classification="hot")

        assert len(items) == 1
        assert items[0].classification == "hot"

    def test_filter_warm_only(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Hot", "https://a.example.com/fhot2")
        rc2 = _make_raw_content(db_session, src, "Warm", "https://a.example.com/fwarm2")
        _make_classified_topic(db_session, [rc1], classification=TopicClassification.hot)
        _make_classified_topic(db_session, [rc2], classification=TopicClassification.warm)
        db_session.commit()

        items = browse_candidates(session=db_session, classification="warm")

        assert len(items) == 1
        assert items[0].classification == "warm"

    def test_invalid_filter_returns_empty(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Hot", "https://a.example.com/finvalid")
        _make_classified_topic(db_session, [rc], classification=TopicClassification.hot)
        db_session.commit()

        items = browse_candidates(session=db_session, classification="unknown")

        assert items == []


class TestTopN:
    """AC #5: 支持 top_n 限制数量。"""

    def test_top_n_limits_results(self, db_session: Session) -> None:
        src = _make_source(db_session)
        for i in range(5):
            rc = _make_raw_content(db_session, src, f"T{i}", f"https://a.example.com/tn{i}")
            _make_classified_topic(db_session, [rc], consensus_score=float(i) / 10)
        db_session.commit()

        items = browse_candidates(session=db_session, top_n=3)

        assert len(items) == 3
        assert items[0].consensus_score > items[1].consensus_score

    def test_top_n_zero_returns_empty(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Zero", "https://a.example.com/tn0")
        _make_classified_topic(db_session, [rc], consensus_score=0.8)
        db_session.commit()

        items = browse_candidates(session=db_session, top_n=0)

        assert items == []

    def test_top_n_negative_returns_empty(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Negative", "https://a.example.com/tn-1")
        _make_classified_topic(db_session, [rc], consensus_score=0.8)
        db_session.commit()

        items = browse_candidates(session=db_session, top_n=-1)

        assert items == []


class TestOverrideClassification:
    """AC #3: 分类覆盖 hot↔warm。"""

    def test_hot_to_warm(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Hot topic", "https://a.example.com/ov1")
        topic = _make_classified_topic(db_session, [rc], classification=TopicClassification.hot)
        db_session.commit()

        result = override_classification(session=db_session, topic_id=topic.id, new_classification="warm")

        assert result is True
        db_session.refresh(topic)
        assert topic.classification == TopicClassification.warm

    def test_warm_to_hot(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Warm topic", "https://a.example.com/ov2")
        topic = _make_classified_topic(db_session, [rc], classification=TopicClassification.warm)
        db_session.commit()

        result = override_classification(session=db_session, topic_id=topic.id, new_classification="hot")

        assert result is True
        db_session.refresh(topic)
        assert topic.classification == TopicClassification.hot


class TestOverrideContentEvent:
    """AC #4: 分类覆盖写入 ContentEvent（metadata 含 manual_override=true）。"""

    def test_content_event_written(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Event topic", "https://a.example.com/ov3")
        topic = _make_classified_topic(
            db_session,
            [rc],
            classification=TopicClassification.hot,
            consensus_score=0.85,
        )
        db_session.commit()

        override_classification(session=db_session, topic_id=topic.id, new_classification="warm")

        events = list(
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "topic",
                    ContentEvent.entity_id == topic.id,
                )
            )
            .scalars()
            .all()
        )
        override_events = [e for e in events if e.event_metadata.get("manual_override") is True]
        assert len(override_events) == 1
        evt = override_events[0]
        assert evt.from_status == "classified"
        assert evt.to_status == "classified"
        assert evt.event_metadata["old_classification"] == "hot"
        assert evt.event_metadata["new_classification"] == "warm"
        assert evt.event_metadata["consensus_score"] == 0.85


class TestOverrideInvalidTopicId:
    """AC: override 不存在的 topic_id 返回 False。"""

    def test_nonexistent_topic_returns_false(self, db_session: Session) -> None:
        result = override_classification(session=db_session, topic_id=99999, new_classification="hot")
        assert result is False


class TestOverrideNonClassifiedStatus:
    """AC: override 非 classified 状态的 topic 返回 False。"""

    def test_scored_topic_returns_false(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Scored", "https://a.example.com/ov4")
        topic = _make_classified_topic(
            db_session,
            [rc],
            status=TopicStatus.scored,
            classification=TopicClassification.unknown,
        )
        db_session.commit()

        result = override_classification(session=db_session, topic_id=topic.id, new_classification="hot")

        assert result is False


class TestOverrideInvalidClassification:
    """AC: override 传入非法 classification 值返回 False。"""

    def test_invalid_value_returns_false(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Valid", "https://a.example.com/ov5")
        topic = _make_classified_topic(db_session, [rc])
        db_session.commit()

        result = override_classification(session=db_session, topic_id=topic.id, new_classification="unknown")

        assert result is False


class TestEmptyClassifiedTopics:
    """AC: 无 classified 话题时返回空列表不报错。"""

    def test_no_classified_returns_empty(self, db_session: Session) -> None:
        items = browse_candidates(session=db_session)
        assert items == []

    def test_only_scored_topics_returns_empty(self, db_session: Session) -> None:
        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Scored only", "https://a.example.com/emp1")
        _make_classified_topic(db_session, [rc], status=TopicStatus.scored)
        db_session.commit()

        items = browse_candidates(session=db_session)
        assert items == []


class TestRecommendedSource:
    """AC: 推荐翻译源选择 content_text 最长的 raw_content 对应的 source name。"""

    def test_longest_content_source_recommended(self, db_session: Session) -> None:
        src_short = _make_source(db_session, name="ShortSource")
        src_long = _make_source(db_session, name="LongSource")
        rc_short = _make_raw_content(
            db_session,
            src_short,
            "Short Article",
            "https://a.example.com/rec1",
            content_text="short",
        )
        rc_long = _make_raw_content(
            db_session,
            src_long,
            "Long Article",
            "https://a.example.com/rec2",
            content_text="A" * 1000,
        )
        _make_classified_topic(db_session, [rc_short, rc_long])
        db_session.commit()

        items = browse_candidates(session=db_session)

        assert len(items) == 1
        assert items[0].recommended_source == "LongSource"
        assert items[0].title == "Long Article"


class TestCLIValidation:
    def test_main_with_invalid_top_n_value(self, monkeypatch) -> None:
        monkeypatch.setattr("sys.argv", ["browser", "--top-n", "0"])
        with pytest.raises(SystemExit):
            main()
