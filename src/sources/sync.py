"""YAML → 数据库源同步：加载 feeds_config.yaml 并同步到 sources 表。"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.source import Source, SourceType
from src.schemas.source import FeedsConfigFile, SourceConfig

DEFAULT_YAML_PATH = Path(__file__).parent / "feeds_config.yaml"

_SYNC_FIELDS = ("name", "source_type", "refresh_interval", "priority", "enabled")


@dataclass
class SyncResult:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    errors: list[str] = field(default_factory=list)


def _load_and_validate_yaml(yaml_path: Path) -> FeedsConfigFile:
    """Load YAML file and validate with Pydantic schema."""
    with open(yaml_path) as f:
        raw = yaml.safe_load(f)
    return FeedsConfigFile.model_validate(raw)


def _build_source_from_config(cfg: SourceConfig) -> Source:
    return Source(
        name=cfg.name,
        url=cfg.url,
        source_type=SourceType(cfg.source_type),
        refresh_interval=cfg.refresh_interval,
        priority=cfg.priority,
        enabled=cfg.enabled,
    )


def _detect_changes(existing: Source, cfg: SourceConfig) -> dict:
    """Return dict of fields that differ between DB record and YAML config."""
    changes: dict = {}
    for attr in _SYNC_FIELDS:
        yaml_val = getattr(cfg, attr)
        if attr == "source_type":
            yaml_val = SourceType(yaml_val)
        db_val = getattr(existing, attr)
        if db_val != yaml_val:
            changes[attr] = yaml_val
    return changes


def sync_sources_from_yaml(yaml_path: str | None = None, session: Session | None = None) -> SyncResult:
    """Sync sources from YAML config file to database.

    Args:
        yaml_path: Path to YAML config file. Defaults to feeds_config.yaml next to this module.
        session: SQLAlchemy session. If None, uses get_db_session().
    """
    path = Path(yaml_path) if yaml_path else DEFAULT_YAML_PATH
    logger.info("Loading source config from {}", path)

    config = _load_and_validate_yaml(path)
    logger.info("Validated {} sources from YAML", len(config.sources))

    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    try:
        result = _sync_to_db(session, config)
        if own_session:
            session.commit()
        logger.info("Sync complete: added={}, updated={}, unchanged={}", result.added, result.updated, result.unchanged)
        return result
    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()


def _sync_to_db(session: Session, config: FeedsConfigFile) -> SyncResult:
    result = SyncResult()

    existing_sources = session.execute(select(Source)).scalars().all()
    url_to_source = {s.url: s for s in existing_sources}

    for cfg in config.sources:
        existing = url_to_source.get(cfg.url)

        if existing is None:
            new_source = _build_source_from_config(cfg)
            session.add(new_source)
            result.added += 1
            logger.debug("ADD: {}", cfg.name)
        else:
            changes = _detect_changes(existing, cfg)
            if changes:
                for attr, val in changes.items():
                    setattr(existing, attr, val)
                result.updated += 1
                logger.debug("UPDATE: {} fields={}", cfg.name, list(changes.keys()))
            else:
                result.unchanged += 1

    return result


def main() -> None:
    """CLI entry point for source sync."""
    import argparse

    parser = argparse.ArgumentParser(description="Sync sources from YAML config to database")
    parser.add_argument("--yaml-path", type=str, default=None, help="Path to feeds_config.yaml")
    args = parser.parse_args()

    result = sync_sources_from_yaml(yaml_path=args.yaml_path)
    logger.info("Sync result: added={}, updated={}, unchanged={}", result.added, result.updated, result.unchanged)
    for err in result.errors:
        logger.error("Sync error: {}", err)


if __name__ == "__main__":
    main()
