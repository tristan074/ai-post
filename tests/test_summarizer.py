"""Tests for Chinese summary generation pipeline (Story 2.3)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, RawContent, RawContentStatus, Source, SourceType, Topic
from src.db.models.topic import TopicStatus
from src.llm.mock_provider import MockProvider
from src.pipeline.summarizer import SummarizeResult, summarize_topics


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


def _make_topic(
    session: Session,
    raw_contents: list[RawContent],
    *,
    status: TopicStatus = TopicStatus.scored,
    consensus_score: float = 1.0,
    summary_zh: str | None = None,
) -> Topic:
    topic = Topic(
        consensus_score=consensus_score,
        source_count=len({rc.source_id for rc in raw_contents}),
        heat_signals={},
        status=status,
        summary_zh=summary_zh,
    )
    session.add(topic)
    session.flush()
    for rc in raw_contents:
        topic.raw_contents.append(rc)
    session.flush()
    return topic


def _mock_settings():
    from src.config.settings import Settings

    return Settings(
        database_url="sqlite:///:memory:",
        summarize_max_content_chars=2000,
        summarize_target_length=200,
    )


def _valid_summary() -> str:
    return (
        "本周该话题围绕新一代AI能力发布展开，核心变化包括模型性能提升、工具链升级与开放接口扩展。"
        "相关公司和产品主要涉及OpenAI、Anthropic及其生态应用，部分平台同步更新定价与企业能力。"
        "对行业影响在于企业接入门槛下降、应用迭代速度加快，同时也带来成本管理和能力同质化竞争压力。"
        "对于内容生产者和产品团队，这意味着需要更快完成验证迭代，同时在场景落地、服务稳定性和数据治理方面建立长期优势。"
    )


class _PlannedLLMService:
    def __init__(self, plans: list[list[MockProvider]]) -> None:
        self._plans = plans
        self._call_idx = 0
        self.calls: list[tuple[list, dict]] = []

    def complete(self, messages, **kwargs):  # noqa: ANN001, ANN003
        self.calls.append((messages, kwargs))
        idx = min(self._call_idx, len(self._plans) - 1)
        self._call_idx += 1
        errors: list[Exception] = []
        for provider in self._plans[idx]:
            try:
                return provider.complete(messages, **kwargs)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
                continue
        raise RuntimeError(f"All providers failed: {errors}")


def _service_with_success(summary: str | None = None) -> _PlannedLLMService:
    return _PlannedLLMService(
        [
            [
                MockProvider(
                    model="MiniMax-M2.5",
                    response_content=summary or _valid_summary(),
                    prompt_tokens=500,
                    completion_tokens=300,
                )
            ]
        ]
    )


class TestSummarizeScoredTopics:
    """AC #1: scored 状态的 Topic 通过 LLM 生成中文摘要。"""

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_scored_topic_gets_summary(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        mock_get_llm.return_value = _service_with_success()

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "AI breakthrough", "https://a.example.com/1")
        topic = _make_topic(db_session, [rc])
        db_session.commit()

        result = summarize_topics(session=db_session)

        db_session.refresh(topic)
        assert result.summarized_count == 1
        assert topic.summary_zh is not None
        assert len(topic.summary_zh) > 0

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_non_scored_topic_excluded(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        service = _service_with_success()
        mock_get_llm.return_value = service

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Classified topic", "https://a.example.com/2")
        _make_topic(db_session, [rc], status=TopicStatus.classified)
        db_session.commit()

        result = summarize_topics(session=db_session)

        assert result.summarized_count == 0
        assert len(service.calls) == 0


class TestSkipExisting:
    """AC #5: 已有 summary_zh 的 Topic 默认跳过。"""

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_existing_summary_skipped(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        service = _service_with_success()
        mock_get_llm.return_value = service

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Old topic", "https://a.example.com/3")
        _make_topic(db_session, [rc], summary_zh="已有摘要")
        db_session.commit()

        result = summarize_topics(session=db_session)

        assert result.summarized_count == 0
        assert result.skipped_count == 1
        assert len(service.calls) == 0


class TestForceRegenerate:
    """AC #5: force=True 时重新生成已有摘要。"""

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_force_regenerates_existing_summary(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        new_summary = _valid_summary()
        mock_get_llm.return_value = _service_with_success(new_summary)

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Old topic", "https://a.example.com/4")
        topic = _make_topic(db_session, [rc], summary_zh="旧摘要")
        db_session.commit()

        result = summarize_topics(session=db_session, force=True)

        db_session.refresh(topic)
        assert result.summarized_count == 1
        assert topic.summary_zh == new_summary


class TestTopN:
    """AC: top_n 参数限制仅处理评分最高的 N 个话题。"""

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_top_n_limits_processing(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        service = _service_with_success()
        mock_get_llm.return_value = service

        src = _make_source(db_session)
        for i in range(5):
            rc = _make_raw_content(db_session, src, f"Topic {i}", f"https://a.example.com/topn-{i}")
            _make_topic(db_session, [rc], consensus_score=float(i + 1))
        db_session.commit()

        result = summarize_topics(session=db_session, top_n=2)

        assert result.summarized_count == 2
        assert len(service.calls) == 2

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_top_n_picks_highest_scores(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        mock_get_llm.return_value = _service_with_success()

        src = _make_source(db_session)
        topics = []
        for i in range(3):
            rc = _make_raw_content(db_session, src, f"Topic {i}", f"https://a.example.com/topn2-{i}")
            t = _make_topic(db_session, [rc], consensus_score=float((i + 1) * 10))
            topics.append(t)
        db_session.commit()

        summarize_topics(session=db_session, top_n=1)

        for t in topics:
            db_session.refresh(t)
        assert topics[2].summary_zh is not None  # highest score = 30.0
        assert topics[0].summary_zh is None  # lowest score = 10.0


class TestErrorHandling:
    """AC: LLM 调用失败时 error_count 正确，不影响其他 Topic。"""

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_llm_failure_continues_others(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        mock_get_llm.return_value = _PlannedLLMService(
            [
                [
                    MockProvider(
                        model="MiniMax-M2.5",
                        raise_exception=RuntimeError("LLM timeout"),
                    )
                ],
                [
                    MockProvider(
                        model="MiniMax-M2.5",
                        response_content=_valid_summary(),
                        prompt_tokens=500,
                        completion_tokens=300,
                    )
                ],
            ]
        )

        src = _make_source(db_session)
        rc1 = _make_raw_content(db_session, src, "Fail topic", "https://a.example.com/err-1")
        rc2 = _make_raw_content(db_session, src, "OK topic", "https://a.example.com/err-2")
        t1 = _make_topic(db_session, [rc1], consensus_score=10.0)
        t2 = _make_topic(db_session, [rc2], consensus_score=5.0)
        db_session.commit()

        result = summarize_topics(session=db_session)

        db_session.refresh(t1)
        db_session.refresh(t2)
        assert result.error_count == 1
        assert result.summarized_count == 1
        assert len(result.errors) == 1
        assert t1.summary_zh is None
        assert t2.summary_zh is not None

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_too_short_summary_counted_as_error(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        mock_get_llm.return_value = _service_with_success("过短摘要")

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Short summary topic", "https://a.example.com/err-3")
        topic = _make_topic(db_session, [rc], consensus_score=10.0)
        db_session.commit()

        result = summarize_topics(session=db_session)

        db_session.refresh(topic)
        assert result.error_count == 1
        assert result.summarized_count == 0
        assert topic.summary_zh is None


class TestEmptyInput:
    """无 scored 话题时返回空结果不报错。"""

    @patch("src.pipeline.summarizer.get_settings")
    def test_no_scored_topics_returns_empty(self, mock_gs, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()

        result = summarize_topics(session=db_session)

        assert result.summarized_count == 0
        assert result.skipped_count == 0
        assert result.error_count == 0
        assert result.errors == []


class TestLLMCallParams:
    """验证 LLM 调用使用 call_type="summarize" 和正确 content_ref 格式。"""

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_call_type_and_content_ref(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        service = _service_with_success()
        mock_get_llm.return_value = service

        src = _make_source(db_session)
        rc = _make_raw_content(db_session, src, "Topic for ref", "https://a.example.com/ref-1")
        topic = _make_topic(db_session, [rc])
        db_session.commit()

        summarize_topics(session=db_session)

        assert len(service.calls) == 1
        _, kwargs = service.calls[0]
        assert kwargs["call_type"] == "summarize"
        assert kwargs["content_ref"] == f"summarize:topic:{topic.id}"

    @patch("src.pipeline.summarizer.get_llm")
    @patch("src.pipeline.summarizer.get_settings")
    def test_content_text_truncated(self, mock_gs, mock_get_llm, db_session: Session) -> None:
        mock_gs.return_value = _mock_settings()
        service = _service_with_success()
        mock_get_llm.return_value = service

        src = _make_source(db_session)
        long_content = "A" * 5000
        rc = _make_raw_content(
            db_session,
            src,
            "Long content topic",
            "https://a.example.com/trunc-1",
            content_text=long_content,
        )
        _make_topic(db_session, [rc])
        db_session.commit()

        summarize_topics(session=db_session)

        messages, _ = service.calls[0]
        user_msg = messages[1].content
        assert "A" * 2001 not in user_msg


class TestSummarizeResult:
    def test_default_values(self) -> None:
        result = SummarizeResult()
        assert result.summarized_count == 0
        assert result.skipped_count == 0
        assert result.error_count == 0
        assert result.errors == []


class TestCLI:
    @patch("src.pipeline.summarizer.summarize_topics")
    @patch("src.pipeline.summarizer.logger")
    def test_main_calls_summarize(self, mock_logger, mock_summarize, monkeypatch) -> None:
        from src.pipeline.summarizer import main

        mock_summarize.return_value = SummarizeResult(summarized_count=3, skipped_count=1)
        monkeypatch.setattr("sys.argv", ["summarizer"])

        main()

        mock_summarize.assert_called_once_with(force=False, top_n=None)

    @patch("src.pipeline.summarizer.summarize_topics")
    @patch("src.pipeline.summarizer.logger")
    def test_main_with_force_and_top_n(self, mock_logger, mock_summarize, monkeypatch) -> None:
        from src.pipeline.summarizer import main

        mock_summarize.return_value = SummarizeResult()
        monkeypatch.setattr("sys.argv", ["summarizer", "--force", "--top-n", "10"])

        main()

        mock_summarize.assert_called_once_with(force=True, top_n=10)
