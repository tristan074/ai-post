from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models.llm_usage import LLMUsage
from src.schemas.cost import CostGroupItem, CostReport


def get_cost_report(
    db: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    group_by: str | None = None,
) -> CostReport:
    """Get cost report with summary and optional group breakdown.

    Args:
        db: SQLAlchemy session.
        date_from: Start date (inclusive). Defaults to first day of current month.
        date_to: End date (exclusive). Defaults to now.
        group_by: Group breakdown dimension: "call_type" or "provider". None for summary only.

    Returns:
        CostReport with summary and group items.
    """
    # Default to current month
    if date_from is None:
        now = datetime.now(tz=UTC)
        date_from = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if date_to is None:
        date_to = datetime.now(tz=UTC)

    # Query summary aggregation
    summary_stmt = select(
        func.count(LLMUsage.id).label("total_calls"),
        func.coalesce(func.sum(LLMUsage.prompt_tokens), 0).label("total_prompt_tokens"),
        func.coalesce(func.sum(LLMUsage.completion_tokens), 0).label("total_completion_tokens"),
        func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
    ).where(
        LLMUsage.created_at >= date_from,
        LLMUsage.created_at < date_to,
    )
    row = db.execute(summary_stmt).one()

    total_calls = row.total_calls
    total_prompt_tokens = int(row.total_prompt_tokens)
    total_completion_tokens = int(row.total_completion_tokens)
    total_cost = float(row.total_cost)

    # Query group breakdown
    groups: list[CostGroupItem] = []
    if group_by in ("call_type", "provider"):
        group_col = LLMUsage.call_type if group_by == "call_type" else LLMUsage.provider
        group_stmt = (
            select(
                group_col.label("name"),
                func.count(LLMUsage.id).label("calls"),
                func.coalesce(func.sum(LLMUsage.prompt_tokens), 0).label("prompt_tokens"),
                func.coalesce(func.sum(LLMUsage.completion_tokens), 0).label("completion_tokens"),
                func.coalesce(
                    func.sum(LLMUsage.prompt_tokens + LLMUsage.completion_tokens), 0
                ).label("total_tokens"),
                func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
            )
            .where(
                LLMUsage.created_at >= date_from,
                LLMUsage.created_at < date_to,
            )
            .group_by(group_col)
            .order_by(func.sum(LLMUsage.cost).desc())
        )
        rows = db.execute(group_stmt).all()

        # Calculate cost_percentage with remainder correction
        pct_sum = 0.0
        for i, r in enumerate(rows):
            cost = float(r.total_cost)
            if total_cost > 0 and i == len(rows) - 1:
                pct = round(100.0 - pct_sum, 1)
            elif total_cost > 0:
                pct = round(cost / total_cost * 100.0, 1)
                pct_sum += pct
            else:
                pct = 0.0
            groups.append(
                CostGroupItem(
                    name=r.name,
                    calls=r.calls,
                    prompt_tokens=int(r.prompt_tokens),
                    completion_tokens=int(r.completion_tokens),
                    total_tokens=int(r.total_tokens),
                    total_cost=cost,
                    cost_percentage=pct,
                )
            )

    return CostReport(
        date_from=date_from,
        date_to=date_to,
        total_calls=total_calls,
        total_prompt_tokens=total_prompt_tokens,
        total_completion_tokens=total_completion_tokens,
        total_cost=total_cost,
        group_by=group_by,
        groups=groups,
    )
