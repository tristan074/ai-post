from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config.settings import Settings, get_settings


def create_engine_from_settings(settings: Settings) -> Engine:
    return create_engine(settings.database_url, future=True)


@lru_cache(maxsize=1)
def _get_engine() -> Engine:
    return create_engine_from_settings(get_settings())


def _get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=_get_engine(), autocommit=False, autoflush=False, class_=Session)


def get_db_session() -> Generator[Session, None, None]:
    factory = _get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()
