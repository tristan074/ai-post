"""AI 成本查询与汇总：查询任意时间段的 LLM 调用成本、按环节/提供商分组统计、月度预警。"""

from __future__ import annotations

import argparse
from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.llm_usage import LLMUsage

# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class CostSummary:
    start_date: datetime
    end_date: datetime
    total_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost: float
    avg_duration_ms: float


@dataclass
class CostByCallType:
    call_type: str
    calls: int
    total_tokens: int
    total_cost: float
    cost_percentage: float


@dataclass
class CostByProvider:
    provider: str
    calls: int
    total_tokens: int
    total_cost: float


@dataclass
class CostAlertResult:
    current_cost: float
    threshold: float
    is_exceeded: bool


# ---------------------------------------------------------------------------
# 查询函数
# ---------------------------------------------------------------------------


def query_cost_summary(
    start_date: datetime,
    end_date: datetime,
    session: Session | None = None,
) -> CostSummary:
    """查询指定时间段的 LLM 成本总览。"""
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = select(
            func.count(LLMUsage.id).label("total_calls"),
            func.coalesce(func.sum(LLMUsage.prompt_tokens), 0).label("total_prompt_tokens"),
            func.coalesce(func.sum(LLMUsage.completion_tokens), 0).label("total_completion_tokens"),
            func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
            func.coalesce(func.avg(LLMUsage.duration_ms), 0.0).label("avg_duration_ms"),
        ).where(
            LLMUsage.created_at >= start_date,
            LLMUsage.created_at < end_date,
        )
        row = session.execute(stmt).one()

        return CostSummary(
            start_date=start_date,
            end_date=end_date,
            total_calls=row.total_calls,
            total_prompt_tokens=int(row.total_prompt_tokens),
            total_completion_tokens=int(row.total_completion_tokens),
            total_cost=float(row.total_cost),
            avg_duration_ms=float(row.avg_duration_ms),
        )
    finally:
        if own_session:
            session.close()


def query_cost_by_call_type(
    start_date: datetime,
    end_date: datetime,
    session: Session | None = None,
) -> list[CostByCallType]:
    """按 call_type 分组聚合成本。"""
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = (
            select(
                LLMUsage.call_type,
                func.count(LLMUsage.id).label("calls"),
                func.coalesce(func.sum(LLMUsage.prompt_tokens + LLMUsage.completion_tokens), 0).label("total_tokens"),
                func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
            )
            .where(
                LLMUsage.created_at >= start_date,
                LLMUsage.created_at < end_date,
            )
            .group_by(LLMUsage.call_type)
        )
        rows = session.execute(stmt).all()

        if not rows:
            return []

        grand_total = sum(float(r.total_cost) for r in rows)
        results = []
        pct_sum = 0.0
        for i, r in enumerate(rows):
            cost = float(r.total_cost)
            if grand_total > 0 and i == len(rows) - 1:
                pct = round(100.0 - pct_sum, 1)
            elif grand_total > 0:
                pct = round(cost / grand_total * 100.0, 1)
                pct_sum += pct
            else:
                pct = 0.0
            results.append(
                CostByCallType(
                    call_type=r.call_type,
                    calls=r.calls,
                    total_tokens=int(r.total_tokens),
                    total_cost=cost,
                    cost_percentage=pct,
                )
            )
        return results
    finally:
        if own_session:
            session.close()


def query_cost_by_provider(
    start_date: datetime,
    end_date: datetime,
    session: Session | None = None,
) -> list[CostByProvider]:
    """按 provider 分组聚合成本。"""
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = (
            select(
                LLMUsage.provider,
                func.count(LLMUsage.id).label("calls"),
                func.coalesce(func.sum(LLMUsage.prompt_tokens + LLMUsage.completion_tokens), 0).label("total_tokens"),
                func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
            )
            .where(
                LLMUsage.created_at >= start_date,
                LLMUsage.created_at < end_date,
            )
            .group_by(LLMUsage.provider)
        )
        rows = session.execute(stmt).all()

        if not rows:
            return []

        return [
            CostByProvider(
                provider=r.provider,
                calls=r.calls,
                total_tokens=int(r.total_tokens),
                total_cost=float(r.total_cost),
            )
            for r in rows
        ]
    finally:
        if own_session:
            session.close()


# ---------------------------------------------------------------------------
# 月度预警
# ---------------------------------------------------------------------------


def check_monthly_cost_alert(
    session: Session | None = None,
    threshold: float | None = None,
    reference_date: datetime | None = None,
) -> CostAlertResult:
    """检查当月成本是否超过预警阈值。"""
    if threshold is None:
        from src.config.settings import get_settings

        threshold = get_settings().monthly_cost_alert_threshold

    if reference_date is None:
        reference_date = datetime.now(tz=UTC)

    month_start = reference_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    _, days_in_month = monthrange(reference_date.year, reference_date.month)
    month_end = month_start + timedelta(days=days_in_month)

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        stmt = select(func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost")).where(
            LLMUsage.created_at >= month_start,
            LLMUsage.created_at < month_end,
        )
        row = session.execute(stmt).one()
        current_cost = float(row.total_cost)
    finally:
        if own_session:
            session.close()

    is_exceeded = current_cost >= threshold
    if is_exceeded:
        logger.warning(
            "月度成本预警：当月 {:.2f} / 阈值 {:.2f}",
            current_cost,
            threshold,
        )

    return CostAlertResult(current_cost=current_cost, threshold=threshold, is_exceeded=is_exceeded)


# ---------------------------------------------------------------------------
# 格式化输出
# ---------------------------------------------------------------------------


def format_cost_report(
    summary: CostSummary,
    by_call_type: list[CostByCallType],
    by_provider: list[CostByProvider],
    alert: CostAlertResult | None = None,
) -> str:
    """格式化成本报告为可读的表格/文本输出。"""
    start_str = summary.start_date.strftime("%Y-%m-%d")
    end_str = summary.end_date.strftime("%Y-%m-%d")
    total_tokens = summary.total_prompt_tokens + summary.total_completion_tokens

    lines: list[str] = []
    lines.append("═" * 45)
    lines.append(f"  AI 成本报告 | {start_str} ~ {end_str}")
    lines.append("═" * 45)
    lines.append(f"  总调用次数: {summary.total_calls:,}")
    prompt = summary.total_prompt_tokens
    completion = summary.total_completion_tokens
    lines.append(f"  总 Token:   {total_tokens:,} (prompt: {prompt:,} / completion: {completion:,})")
    lines.append(f"  总成本:     ${summary.total_cost:,.2f}")
    lines.append(f"  平均耗时:   {summary.avg_duration_ms:,.0f} ms")

    if alert and alert.is_exceeded:
        lines.append("")
        lines.append(f"  ⚠️ 月度成本预警：当月 ${alert.current_cost:,.2f} / 阈值 ${alert.threshold:,.2f}")

    if by_call_type:
        lines.append("")
        lines.append("─" * 45)
        lines.append("  按环节 (call_type)")
        lines.append("─" * 45)
        lines.append(f"  {'环节':<16} | {'调用次数':>8} | {'总 Token':>10} | {'总成本':>10} | {'占比':>6}")
        for ct in by_call_type:
            cost_str = f"${ct.total_cost:>9,.2f}"
            pct_str = f"{ct.cost_percentage:>5.1f}%"
            lines.append(f"  {ct.call_type:<16} | {ct.calls:>8,} | {ct.total_tokens:>10,} | {cost_str} | {pct_str}")

    if by_provider:
        lines.append("")
        lines.append("─" * 45)
        lines.append("  按提供商 (provider)")
        lines.append("─" * 45)
        lines.append(f"  {'提供商':<12} | {'调用次数':>8} | {'总 Token':>10} | {'总成本':>10}")
        for p in by_provider:
            lines.append(f"  {p.provider:<12} | {p.calls:>8,} | {p.total_tokens:>10,} | ${p.total_cost:>9,.2f}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(description="AI 成本查询与汇总")
    parser.add_argument("--start-date", type=str, default=None, help="开始日期 (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, default=None, help="结束日期 (YYYY-MM-DD)")
    parser.add_argument("--days", type=int, default=None, help="查询最近 N 天")
    parser.add_argument("--month", type=str, default=None, help="查询指定月份 (YYYY-MM)")
    return parser


def _resolve_date_range(args: argparse.Namespace) -> tuple[datetime, datetime]:
    """根据 CLI 参数解析日期范围。优先级：--start-date/--end-date > --month > --days > 默认当月。"""
    if args.start_date is not None or args.end_date is not None:
        if args.start_date is None or args.end_date is None:
            raise ValueError("--start-date 和 --end-date 必须同时提供")
        try:
            start = datetime.strptime(args.start_date, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError as exc:
            raise ValueError(f"无效的 start_date 格式: {args.start_date}") from exc
        try:
            end = datetime.strptime(args.end_date, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError as exc:
            raise ValueError(f"无效的 end_date 格式: {args.end_date}") from exc
        if start > end:
            raise ValueError(f"start_date ({args.start_date}) 不能晚于 end_date ({args.end_date})")
        return start, end

    if args.month is not None:
        try:
            dt = datetime.strptime(args.month + "-01", "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError as exc:
            raise ValueError(f"无效的 month 格式: {args.month}") from exc
        _, days_in_month = monthrange(dt.year, dt.month)
        return dt, dt + timedelta(days=days_in_month)

    if args.days is not None:
        now = datetime.now(tz=UTC)
        return now - timedelta(days=args.days), now

    # 默认当月
    now = datetime.now(tz=UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    _, days_in_month = monthrange(now.year, now.month)
    return month_start, month_start + timedelta(days=days_in_month)


def main() -> None:
    """CLI 入口：python -m src.llm.cost_reporter"""
    parser = _build_parser()
    args = parser.parse_args()
    start_date, end_date = _resolve_date_range(args)

    from src.db.session import get_db_session

    gen = get_db_session()
    session = next(gen)

    try:
        summary = query_cost_summary(start_date, end_date, session)
        by_call_type = query_cost_by_call_type(start_date, end_date, session)
        by_provider = query_cost_by_provider(start_date, end_date, session)
        alert = check_monthly_cost_alert(session, reference_date=start_date)
        report = format_cost_report(summary, by_call_type, by_provider, alert)
        print(report)  # noqa: T201
    finally:
        session.close()


if __name__ == "__main__":
    main()
