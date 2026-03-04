from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_alembic_upgrade_head_creates_core_tables_and_indexes(tmp_path: Path) -> None:
    db_path = tmp_path / "migration-smoke.db"
    db_url = f"sqlite:///{db_path}"
    project_root = Path(__file__).resolve().parent.parent

    alembic_cfg = Config(str(project_root / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(project_root / "src/db/migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    inspector = inspect(engine)

    assert {"sources", "raw_contents", "content_events", "topics", "topic_raw_content"}.issubset(
        set(inspector.get_table_names())
    )

    raw_content_indexes = {idx["name"] for idx in inspector.get_indexes("raw_contents")}
    event_indexes = {idx["name"] for idx in inspector.get_indexes("content_events")}
    topic_indexes = {idx["name"] for idx in inspector.get_indexes("topics")}

    assert "ix_raw_contents_url" in raw_content_indexes
    assert "ix_raw_contents_status" in raw_content_indexes
    assert "ix_content_events_entity_type_entity_id" in event_indexes
    assert "ix_topics_status" in topic_indexes
    assert "ix_topics_consensus_score" in topic_indexes
