import tempfile
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from src.config.settings import Settings
from src.db.session import create_engine_from_settings


def test_sqlite_wal_mode_enabled_for_file_database() -> None:
    """WAL mode requires a file-based SQLite database (not :memory:)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_wal.db"
        settings = Settings(_env_file=None, database_url=f"sqlite:///{db_path}")
        engine = create_engine_from_settings(settings)

        factory = sessionmaker(bind=engine)
        session = factory()
        try:
            result = session.execute(text("PRAGMA journal_mode"))
            mode = result.scalar()
            assert mode == "wal"
        finally:
            session.close()
            engine.dispose()
