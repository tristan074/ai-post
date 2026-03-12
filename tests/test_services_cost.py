"""Cost service unit tests with SQLite in-memory database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base
from src.db.models.llm_usage import LLMUsage
from src.services.cost_service import get_cost_report


@pytest.fixture()
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture()
def db_session(db_engine):
    factory = sessionmaker(bind=db_engine, autocommit=False, autoflush=False, class_=Session)
    session = factory()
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


class TestSummaryOnly:
    """get_cost_report without group_by returns summary only."""

    def test_summary_basic(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, prompt_tokens=1000, completion_tokens=200, cost=0.5, created_at=now)
        _make_usage(db_session, prompt_tokens=2000, completion_tokens=400, cost=1.0, created_at=now)
        db_session.commit()

        start = now - timedelta(hours=1)
        end = now + timedelta(hours=1)
        report = get_cost_report(db_session, date_from=start, date_to=end)

        assert report.total_calls == 2
        assert report.total_prompt_tokens == 3000
        assert report.total_completion_tokens == 600
        assert report.total_cost == pytest.approx(1.5)
        assert report.groups == []
        assert report.group_by is None

    def test_empty_database(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        report = get_cost_report(
            db_session,
            date_from=now - timedelta(days=1),
            date_to=now + timedelta(days=1),
        )
        assert report.total_calls == 0
        assert report.total_prompt_tokens == 0
        assert report.total_completion_tokens == 0
        assert report.total_cost == pytest.approx(0.0)
        assert report.groups == []


class TestGroupByCallType:
    """get_cost_report with group_by="call_type"."""

    def test_groups_correct(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(
            db_session, call_type="translate", cost=2.0,
            prompt_tokens=500, completion_tokens=100, created_at=now,
        )
        _make_usage(
            db_session, call_type="translate", cost=3.0,
            prompt_tokens=600, completion_tokens=120, created_at=now,
        )
        _make_usage(
            db_session, call_type="summarize", cost=1.0,
            prompt_tokens=400, completion_tokens=80, created_at=now,
        )
        db_session.commit()

        start = now - timedelta(hours=1)
        end = now + timedelta(hours=1)
        report = get_cost_report(db_session, date_from=start, date_to=end, group_by="call_type")

        assert report.group_by == "call_type"
        assert len(report.groups) == 2
        by_name = {g.name: g for g in report.groups}
        assert by_name["translate"].calls == 2
        assert by_name["translate"].total_cost == pytest.approx(5.0)
        assert by_name["translate"].prompt_tokens == 1100
        assert by_name["translate"].completion_tokens == 220
        assert by_name["summarize"].calls == 1
        assert by_name["summarize"].total_cost == pytest.approx(1.0)

    def test_ordered_by_cost_desc(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, call_type="summarize", cost=1.0, created_at=now)
        _make_usage(db_session, call_type="translate", cost=5.0, created_at=now)
        _make_usage(db_session, call_type="seo_title", cost=3.0, created_at=now)
        db_session.commit()

        report = get_cost_report(
            db_session,
            date_from=now - timedelta(hours=1),
            date_to=now + timedelta(hours=1),
            group_by="call_type",
        )
        costs = [g.total_cost for g in report.groups]
        assert costs == sorted(costs, reverse=True)


class TestGroupByProvider:
    """get_cost_report with group_by="provider"."""

    def test_groups_correct(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, provider="minimax", cost=2.0, created_at=now)
        _make_usage(db_session, provider="minimax", cost=1.0, created_at=now)
        _make_usage(db_session, provider="openai", cost=3.0, created_at=now)
        db_session.commit()

        report = get_cost_report(
            db_session,
            date_from=now - timedelta(hours=1),
            date_to=now + timedelta(hours=1),
            group_by="provider",
        )
        assert report.group_by == "provider"
        assert len(report.groups) == 2
        by_name = {g.name: g for g in report.groups}
        assert by_name["minimax"].calls == 2
        assert by_name["minimax"].total_cost == pytest.approx(3.0)
        assert by_name["openai"].calls == 1
        assert by_name["openai"].total_cost == pytest.approx(3.0)


class TestCostPercentage:
    """cost_percentage calculation with remainder correction."""

    def test_percentage_sums_to_100(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, call_type="translate", cost=1.0, created_at=now)
        _make_usage(db_session, call_type="summarize", cost=1.0, created_at=now)
        _make_usage(db_session, call_type="seo_title", cost=1.0, created_at=now)
        db_session.commit()

        report = get_cost_report(
            db_session,
            date_from=now - timedelta(hours=1),
            date_to=now + timedelta(hours=1),
            group_by="call_type",
        )
        total_pct = sum(g.cost_percentage for g in report.groups)
        assert total_pct == pytest.approx(100.0)

    def test_all_zero_cost_percentage_zero(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, call_type="translate", cost=0.0, created_at=now)
        _make_usage(db_session, call_type="summarize", cost=0.0, created_at=now)
        db_session.commit()

        report = get_cost_report(
            db_session,
            date_from=now - timedelta(hours=1),
            date_to=now + timedelta(hours=1),
            group_by="call_type",
        )
        for g in report.groups:
            assert g.cost_percentage == 0.0


class TestTimeFilter:
    """Time range filtering."""

    def test_only_in_range(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=1.0, created_at=now - timedelta(days=5))
        _make_usage(db_session, cost=2.0, created_at=now)
        _make_usage(db_session, cost=3.0, created_at=now + timedelta(days=5))
        db_session.commit()

        report = get_cost_report(
            db_session,
            date_from=now - timedelta(hours=1),
            date_to=now + timedelta(hours=1),
        )
        assert report.total_calls == 1
        assert report.total_cost == pytest.approx(2.0)

    def test_boundary_inclusive_exclusive(self, db_session: Session) -> None:
        start = datetime(2026, 3, 1, tzinfo=UTC)
        end = datetime(2026, 3, 2, tzinfo=UTC)
        _make_usage(db_session, cost=1.0, created_at=start)
        _make_usage(db_session, cost=2.0, created_at=end)
        db_session.commit()

        report = get_cost_report(db_session, date_from=start, date_to=end)
        assert report.total_calls == 1
        assert report.total_cost == pytest.approx(1.0)


class TestDefaultDateRange:
    """Default date range is current month."""

    def test_defaults_to_current_month(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(db_session, cost=1.0, created_at=now)
        db_session.commit()

        report = get_cost_report(db_session)
        assert report.date_from.year == now.year
        assert report.date_from.month == now.month
        assert report.date_from.day == 1
        assert report.total_calls == 1


class TestTokensSeparate:
    """prompt_tokens and completion_tokens are returned separately."""

    def test_tokens_separate(self, db_session: Session) -> None:
        now = datetime.now(tz=UTC)
        _make_usage(
            db_session,
            call_type="translate",
            prompt_tokens=500,
            completion_tokens=100,
            cost=1.0,
            created_at=now,
        )
        db_session.commit()

        report = get_cost_report(
            db_session,
            date_from=now - timedelta(hours=1),
            date_to=now + timedelta(hours=1),
            group_by="call_type",
        )
        assert report.total_prompt_tokens == 500
        assert report.total_completion_tokens == 100
        group = report.groups[0]
        assert group.prompt_tokens == 500
        assert group.completion_tokens == 100
        assert group.total_tokens == 600
