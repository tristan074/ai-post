"""AI 成本查询与汇总测试：聚合查询、分组统计、时间过滤、预警逻辑、格式化输出、CLI 参数。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base
from src.db.models.llm_usage import LLMUsage


@pytest.fixture()
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture()
def db_session_factory(db_engine):
    return sessionmaker(bind=db_engine, autocommit=False, autoflush=False, class_=Session)


@pytest.fixture()
def db_session(db_session_factory):
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


def _make_usage(
    session: Session,
    call_type: str = "summarize",
    provider: str = "minimax",
    model: str = "MiniMax-M2.5",
    prompt_tokens: int = 1000,
    completion_tokens: int = 200,
    cost: float = 0.5,
    duration_ms: int = 800,
    created_at: datetime | None = None,
) -> LLMUsage:
    usage = LLMUsage(
        call_type=call_type,
        provider=provider,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost=cost,
        duration_ms=duration_ms,
        created_at=created_at or datetime.now(tz=UTC),
    )
    session.add(usage)
    session.flush()
    return usage


# =========================================================================
# Task 1: 成本查询核心模块
# =========================================================================


class TestQueryCostSummary:
    """总览聚合测试。"""

    def test_summary_basic(self, db_session: Session) -> None:
        """总览聚合：总 token、总成本、平均耗时。"""
        from src.llm.cost_reporter import query_cost_summary

        now = datetime.now(tz=UTC)
        _make_usage(db_session, prompt_tokens=1000, completion_tokens=200, cost=0.5, duration_ms=800, created_at=now)
        _make_usage(db_session, prompt_tokens=2000, completion_tokens=400, cost=1.0, duration_ms=1200, created_at=now)
        db_session.commit()

        start = now - timedelta(hours=1)
        end = now + timedelta(hours=1)
        result = query_cost_summary(start, end, db_session)

        assert result.total_calls == 2
        assert result.total_prompt_tokens == 3000
        assert result.total_completion_tokens == 600
        assert result.total_cost == pytest.approx(1.5)
        assert result.avg_duration_ms == pytest.approx(1000.0)

    def test_summary_empty(self, db_session: Session) -> None:
        """空数据：无记录返回零值。"""
        from src.llm.cost_reporter import query_cost_summary

        now = datetime.now(tz=UTC)
        result = query_cost_summary(now - timedelta(days=1), now + timedelta(days=1), db_session)

        assert result.total_calls == 0
        assert result.total_prompt_tokens == 0
        assert result.total_completion_tokens == 0
        assert result.total_cost == pytest.approx(0.0)
        assert result.avg_duration_ms == pytest.approx(0.0)

    def test_summary_single_record(self, db_session: Session) -> None:
        """单条记录聚合正确。"""
        from src.llm.cost_reporter import query_cost_summary

        now = datetime.now(tz=UTC)
        _make_usage(db_session, prompt_tokens=500, completion_tokens=100, cost=0.3, duration_ms=600, created_at=now)
        db_session.commit()

        result = query_cost_summary(now - timedelta(hours=1), now + timedelta(hours=1), db_session)
        assert result.total_calls == 1
        assert result.total_prompt_tokens == 500
        assert result.total_completion_tokens == 100
        assert result.total_cost == pytest.approx(0.3)
        assert result.avg_duration_ms == pytest.approx(600.0)


class TestQueryCostByCallType:
    """按 call_type 分组测试。"""

    def test_multiple_call_types(self, db_session: Session) -> None:
        """多种 call_type 正确分组。"""
        from src.llm.cost_reporter import query_cost_by_call_type

        now = datetime.now(tz=UTC)
        _make_usage(db_session, call_type="translate", cost=2.0, created_at=now)
        _make_usage(db_session, call_type="translate", cost=3.0, created_at=now)
        _make_usage(db_session, call_type="summarize", cost=1.0, created_at=now)
        db_session.commit()

        start = now - timedelta(hours=1)
        end = now + timedelta(hours=1)
        rows = query_cost_by_call_type(start, end, db_session)

        by_type = {r.call_type: r for r in rows}
        assert len(by_type) == 2
        assert by_type["translate"].calls == 2
        assert by_type["translate"].total_cost == pytest.approx(5.0)
        assert by_type["summarize"].calls == 1
        assert by_type["summarize"].total_cost == pytest.approx(1.0)

    def test_cost_percentage(self, db_session: Session) -> None:
        """占比计算：总和 = 100%。"""
        from src.llm.cost_reporter import query_cost_by_call_type

        now = datetime.now(tz=UTC)
        _make_usage(db_session, call_type="translate", cost=3.0, created_at=now)
        _make_usage(db_session, call_type="summarize", cost=1.0, created_at=now)
        _make_usage(db_session, call_type="seo_title", cost=1.0, created_at=now)
        db_session.commit()

        rows = query_cost_by_call_type(now - timedelta(hours=1), now + timedelta(hours=1), db_session)
        total_pct = sum(r.cost_percentage for r in rows)
        assert total_pct == pytest.approx(100.0)

        by_type = {r.call_type: r for r in rows}
        assert by_type["translate"].cost_percentage == pytest.approx(60.0)
        assert by_type["summarize"].cost_percentage == pytest.approx(20.0)

    def test_cost_percentage_non_divisible(self, db_session: Session) -> None:
        """非整除数据的百分比总和仍为 100%（补差法）。"""
        from src.llm.cost_reporter import query_cost_by_call_type

        now = datetime.now(tz=UTC)
        _make_usage(db_session, call_type="translate", cost=1.0, created_at=now)
        _make_usage(db_session, call_type="summarize", cost=1.0, created_at=now)
        _make_usage(db_session, call_type="seo_title", cost=1.0, created_at=now)
        db_session.commit()

        rows = query_cost_by_call_type(now - timedelta(hours=1), now + timedelta(hours=1), db_session)
        total_pct = sum(r.cost_percentage for r in rows)
        assert total_pct == pytest.approx(100.0)

    def test_empty_call_type(self, db_session: Session) -> None:
        """空数据返回空列表。"""
        from src.llm.cost_reporter import query_cost_by_call_type

        now = datetime.now(tz=UTC)
        rows = query_cost_by_call_type(now - timedelta(days=1), now + timedelta(days=1), db_session)
        assert rows == []


class TestQueryCostByProvider:
    """按 provider 分组测试。"""

    def test_multiple_providers(self, db_session: Session) -> None:
        """多个 provider 正确分组。"""
        from src.llm.cost_reporter import query_cost_by_provider

        now = datetime.now(tz=UTC)
        _make_usage(db_session, provider="minimax", cost=2.0, created_at=now)
        _make_usage(db_session, provider="minimax", cost=1.0, created_at=now)
        _make_usage(db_session, provider="openai", cost=3.0, created_at=now)
        db_session.commit()

        rows = query_cost_by_provider(now - timedelta(hours=1), now + timedelta(hours=1), db_session)
        by_provider = {r.provider: r for r in rows}
        assert len(by_provider) == 2
        assert by_provider["minimax"].calls == 2
        assert by_provider["minimax"].total_cost == pytest.approx(3.0)
        assert by_provider["openai"].calls == 1
        assert by_provider["openai"].total_cost == pytest.approx(3.0)

    def test_empty_provider(self, db_session: Session) -> None:
        """空数据返回空列表。"""
        from src.llm.cost_reporter import query_cost_by_provider

        now = datetime.now(tz=UTC)
        rows = query_cost_by_provider(now - timedelta(days=1), now + timedelta(days=1), db_session)
        assert rows == []


class TestTimeFilter:
    """时间段过滤测试。"""

    def test_only_in_range(self, db_session: Session) -> None:
        """只返回指定时间段内的记录。"""
        from src.llm.cost_reporter import query_cost_summary

        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=1.0, created_at=now - timedelta(days=5))  # out of range
        _make_usage(db_session, cost=2.0, created_at=now)  # in range
        _make_usage(db_session, cost=3.0, created_at=now + timedelta(days=5))  # out of range
        db_session.commit()

        result = query_cost_summary(now - timedelta(hours=1), now + timedelta(hours=1), db_session)
        assert result.total_calls == 1
        assert result.total_cost == pytest.approx(2.0)

    def test_boundary_inclusive_exclusive(self, db_session: Session) -> None:
        """边界：start_date 包含，end_date 不包含。"""
        from src.llm.cost_reporter import query_cost_summary

        start = datetime(2026, 3, 1, tzinfo=UTC)
        end = datetime(2026, 3, 2, tzinfo=UTC)
        _make_usage(db_session, cost=1.0, created_at=start)  # included
        _make_usage(db_session, cost=2.0, created_at=end)  # excluded (end is exclusive)
        db_session.commit()

        result = query_cost_summary(start, end, db_session)
        assert result.total_calls == 1
        assert result.total_cost == pytest.approx(1.0)


# =========================================================================
# Task 2: 月度预警逻辑
# =========================================================================


class TestMonthlyAlert:
    """月度预警测试。"""

    def test_not_exceeded(self, db_session: Session) -> None:
        """未超阈值 → is_exceeded=False。"""
        from src.llm.cost_reporter import check_monthly_cost_alert

        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=50.0, created_at=now)
        db_session.commit()

        result = check_monthly_cost_alert(db_session, threshold=200.0, reference_date=now)
        assert result.is_exceeded is False
        assert result.current_cost == pytest.approx(50.0)
        assert result.threshold == pytest.approx(200.0)

    def test_exceeded(self, db_session: Session) -> None:
        """超阈值 → is_exceeded=True + WARNING 日志。"""
        from src.llm.cost_reporter import check_monthly_cost_alert

        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=150.0, created_at=now)
        _make_usage(db_session, cost=100.0, created_at=now)
        db_session.commit()

        result = check_monthly_cost_alert(db_session, threshold=200.0, reference_date=now)
        assert result.is_exceeded is True
        assert result.current_cost == pytest.approx(250.0)

    def test_exactly_at_threshold(self, db_session: Session) -> None:
        """刚好等于阈值 → is_exceeded=True（>=判定）。"""
        from src.llm.cost_reporter import check_monthly_cost_alert

        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=200.0, created_at=now)
        db_session.commit()

        result = check_monthly_cost_alert(db_session, threshold=200.0, reference_date=now)
        assert result.is_exceeded is True

    def test_warning_log(self, db_session: Session, capfd: pytest.CaptureFixture) -> None:
        """超阈值时输出 WARNING 级别日志。"""
        import sys

        from loguru import logger

        from src.llm.cost_reporter import check_monthly_cost_alert

        # Capture loguru output
        logger.remove()
        logger.add(sys.stderr, level="WARNING")

        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=250.0, created_at=now)
        db_session.commit()

        check_monthly_cost_alert(db_session, threshold=200.0, reference_date=now)
        captured = capfd.readouterr()
        assert "月度成本预警" in captured.err or "250" in captured.err


# =========================================================================
# Task 3: 格式化输出
# =========================================================================


class TestFormatCostReport:
    """格式化输出测试。"""

    def test_contains_key_fields(self) -> None:
        """输出包含关键字段。"""
        from src.llm.cost_reporter import (
            CostAlertResult,
            CostByCallType,
            CostByProvider,
            CostSummary,
            format_cost_report,
        )

        summary = CostSummary(
            start_date=datetime(2026, 3, 1, tzinfo=UTC),
            end_date=datetime(2026, 3, 31, tzinfo=UTC),
            total_calls=156,
            total_prompt_tokens=198200,
            total_completion_tokens=47600,
            total_cost=85.32,
            avg_duration_ms=1230.0,
        )
        by_call_type = [
            CostByCallType(
                call_type="translate", calls=42, total_tokens=125000, total_cost=52.10, cost_percentage=61.1
            ),
        ]
        by_provider = [
            CostByProvider(provider="minimax", calls=120, total_tokens=185000, total_cost=42.50),
        ]
        alert = CostAlertResult(current_cost=85.32, threshold=200.0, is_exceeded=False)

        output = format_cost_report(summary, by_call_type, by_provider, alert)

        assert "156" in output
        assert "198,200" in output or "198200" in output
        assert "85.32" in output
        assert "translate" in output
        assert "minimax" in output

    def test_alert_warning_shown(self) -> None:
        """超阈值时显示警告信息。"""
        from src.llm.cost_reporter import (
            CostAlertResult,
            CostSummary,
            format_cost_report,
        )

        summary = CostSummary(
            start_date=datetime(2026, 3, 1, tzinfo=UTC),
            end_date=datetime(2026, 3, 31, tzinfo=UTC),
            total_calls=10,
            total_prompt_tokens=1000,
            total_completion_tokens=200,
            total_cost=250.0,
            avg_duration_ms=500.0,
        )
        alert = CostAlertResult(current_cost=250.0, threshold=200.0, is_exceeded=True)

        output = format_cost_report(summary, [], [], alert)
        assert "预警" in output or "⚠️" in output


# =========================================================================
# Task 4: CLI 入口
# =========================================================================


class TestCLIArgs:
    """CLI 参数解析测试。"""

    def test_days_arg(self) -> None:
        """--days N 解析。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--days", "7"])
        start, end = _resolve_date_range(args)
        assert (end - start).days == 7

    def test_month_arg(self) -> None:
        """--month YYYY-MM 解析。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--month", "2026-03"])
        start, end = _resolve_date_range(args)
        assert start.year == 2026
        assert start.month == 3
        assert start.day == 1
        assert end.month == 4 or (end.month == 1 and end.year == 2027)

    def test_start_end_date_args(self) -> None:
        """--start-date + --end-date 精确时间段。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--start-date", "2026-03-01", "--end-date", "2026-03-15"])
        start, end = _resolve_date_range(args)
        assert start.day == 1
        assert end.day == 15

    def test_default_current_month(self) -> None:
        """无参数默认查询当月。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args([])
        start, end = _resolve_date_range(args)
        now = datetime.now(tz=UTC)
        assert start.year == now.year
        assert start.month == now.month
        assert start.day == 1

    def test_start_after_end_raises(self) -> None:
        """start_date > end_date 报错。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--start-date", "2026-03-15", "--end-date", "2026-03-01"])
        with pytest.raises(ValueError, match="start_date.*end_date"):
            _resolve_date_range(args)

    def test_invalid_date_format(self) -> None:
        """无效日期格式报错。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--start-date", "not-a-date", "--end-date", "2026-03-01"])
        with pytest.raises(ValueError):
            _resolve_date_range(args)

    def test_start_without_end_raises(self) -> None:
        """只提供 --start-date 不提供 --end-date 报错。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--start-date", "2026-03-01"])
        with pytest.raises(ValueError, match="同时提供"):
            _resolve_date_range(args)

    def test_end_without_start_raises(self) -> None:
        """只提供 --end-date 不提供 --start-date 报错。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--end-date", "2026-03-01"])
        with pytest.raises(ValueError, match="同时提供"):
            _resolve_date_range(args)

    def test_month_december(self) -> None:
        """--month 12 月的边界：end 应该是下一年 1 月。"""
        from src.llm.cost_reporter import _build_parser, _resolve_date_range

        parser = _build_parser()
        args = parser.parse_args(["--month", "2026-12"])
        start, end = _resolve_date_range(args)
        assert start.month == 12
        assert end.year == 2027
        assert end.month == 1
