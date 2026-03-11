from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.source import Source
from src.schemas.source import SourceListItem, SourceListResponse


def list_sources(db: Session) -> SourceListResponse:
    """List all sources with computed success rate.

    Args:
        db: SQLAlchemy session.

    Returns:
        SourceListResponse with all sources.
    """
    stmt = select(Source).order_by(Source.name.asc())
    sources = db.scalars(stmt).all()

    items = [_source_to_list_item(s) for s in sources]
    return SourceListResponse(data=items)


def _source_to_list_item(source: Source) -> SourceListItem:
    """Convert a Source ORM object to SourceListItem schema."""
    total = source.success_count + source.fail_count
    success_rate = source.success_count / total if total > 0 else None

    return SourceListItem(
        id=source.id,
        name=source.name,
        source_type=source.source_type.value,
        url=source.url,
        enabled=source.enabled,
        success_count=source.success_count,
        fail_count=source.fail_count,
        last_success_at=source.last_success_at,
        success_rate=success_rate,
    )
