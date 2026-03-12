import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.setting import Setting
from src.db.seed_settings import DEFAULT_SETTINGS, seed_default_settings


@pytest.fixture()
def db_session() -> Session:
    """Create an in-memory SQLite session with all tables."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


def test_seed_inserts_all_defaults(db_session: Session) -> None:
    count = seed_default_settings(db_session)
    assert count == len(DEFAULT_SETTINGS)
    # Verify all settings exist
    for item in DEFAULT_SETTINGS:
        setting = db_session.get(Setting, item["key"])
        assert setting is not None
        assert setting.category == item["category"]


def test_seed_idempotent(db_session: Session) -> None:
    first_count = seed_default_settings(db_session)
    assert first_count == len(DEFAULT_SETTINGS)

    second_count = seed_default_settings(db_session)
    assert second_count == 0


def test_seed_does_not_overwrite_existing(db_session: Session) -> None:
    # Pre-insert a setting with custom value
    custom_value = json.dumps("custom-model")
    db_session.add(Setting(
        key="llm.default_model",
        value=custom_value,
        category="llm",
        description="Custom model",
    ))
    db_session.commit()

    seed_default_settings(db_session)

    setting = db_session.get(Setting, "llm.default_model")
    assert setting.value == custom_value


def test_seed_categories_correct(db_session: Session) -> None:
    seed_default_settings(db_session)
    for item in DEFAULT_SETTINGS:
        setting = db_session.get(Setting, item["key"])
        assert setting.category == item["category"]
        assert setting.description == item["description"]
