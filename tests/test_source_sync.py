"""Tests for source YAML config management (Story 1.4)."""

import textwrap
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models.base import Base
from src.db.models.source import Source, SourceType
from src.schemas.source import FeedsConfigFile, FetchType, SourceConfig
from src.sources.sync import SyncResult, sync_sources_from_yaml


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture
def sample_yaml(tmp_path: Path) -> Path:
    data = {
        "sources": [
            {
                "name": "Test Source",
                "url": "https://example.com/feed.xml",
                "source_type": "discovery",
                "fetch_type": "rss",
                "refresh_interval": 1800,
                "priority": 10,
                "enabled": True,
            },
            {
                "name": "Disabled Source",
                "url": "https://example.com/disabled.xml",
                "source_type": "content",
                "fetch_type": "rss",
                "refresh_interval": 3600,
                "priority": 5,
                "enabled": False,
            },
        ]
    }
    yaml_file = tmp_path / "test_feeds.yaml"
    yaml_file.write_text(yaml.dump(data))
    return yaml_file


# ── Schema Validation Tests ──


class TestSourceConfigSchema:
    def test_valid_source_config(self) -> None:
        cfg = SourceConfig(
            name="Test",
            url="https://example.com",
            source_type="discovery",
            fetch_type="rss",
            refresh_interval=1800,
            priority=10,
        )
        assert cfg.name == "Test"
        assert cfg.enabled is True

    def test_enabled_defaults_true(self) -> None:
        cfg = SourceConfig(
            name="Test",
            url="https://example.com",
            source_type="content",
            fetch_type="rss",
            refresh_interval=3600,
            priority=5,
        )
        assert cfg.enabled is True
        assert cfg.source_type == SourceType.content

    def test_missing_required_field_raises(self) -> None:
        with pytest.raises(ValidationError):
            SourceConfig(
                name="Bad",
                url="https://example.com",
                source_type="discovery",
                fetch_type="rss",
                refresh_interval=1800,
            )

    def test_invalid_fetch_type_raises(self) -> None:
        with pytest.raises(ValidationError):
            SourceConfig(
                name="Bad",
                url="https://example.com",
                source_type="discovery",
                fetch_type="invalid",
                refresh_interval=1800,
                priority=5,
            )

    def test_invalid_source_type_raises(self) -> None:
        with pytest.raises(ValidationError):
            SourceConfig(
                name="Bad",
                url="https://example.com",
                source_type="invalid",
                fetch_type="rss",
                refresh_interval=1800,
                priority=5,
            )

    def test_fetch_type_enum_values(self) -> None:
        assert set(FetchType) == {"rss", "api", "web"}


class TestFeedsConfigFileSchema:
    def test_valid_feeds_config(self) -> None:
        cfg = FeedsConfigFile(
            sources=[
                SourceConfig(
                    name="A",
                    url="https://a.com",
                    source_type="discovery",
                    fetch_type="rss",
                    refresh_interval=1800,
                    priority=10,
                ),
            ]
        )
        assert len(cfg.sources) == 1

    def test_empty_sources_valid(self) -> None:
        cfg = FeedsConfigFile(sources=[])
        assert len(cfg.sources) == 0

    def test_missing_sources_key_raises(self) -> None:
        with pytest.raises(ValidationError):
            FeedsConfigFile.model_validate({})


# ── YAML Loading Tests ──


class TestYamlLoading:
    def test_load_real_feeds_config(self) -> None:
        yaml_path = Path(__file__).parent.parent / "src" / "sources" / "feeds_config.yaml"
        with open(yaml_path) as f:
            raw = yaml.safe_load(f)
        config = FeedsConfigFile.model_validate(raw)
        assert len(config.sources) == 12

    def test_load_real_feeds_source_types(self) -> None:
        yaml_path = Path(__file__).parent.parent / "src" / "sources" / "feeds_config.yaml"
        with open(yaml_path) as f:
            raw = yaml.safe_load(f)
        config = FeedsConfigFile.model_validate(raw)
        type_counts = {}
        for s in config.sources:
            type_counts[s.source_type] = type_counts.get(s.source_type, 0) + 1
        assert type_counts[SourceType.discovery] == 5
        assert type_counts[SourceType.content] == 4
        assert type_counts[SourceType.trigger] == 3

    def test_load_real_feeds_refresh_intervals(self) -> None:
        yaml_path = Path(__file__).parent.parent / "src" / "sources" / "feeds_config.yaml"
        with open(yaml_path) as f:
            raw = yaml.safe_load(f)
        config = FeedsConfigFile.model_validate(raw)
        for s in config.sources:
            if s.source_type == "discovery":
                assert s.refresh_interval == 1800
            elif s.source_type == "content":
                assert s.refresh_interval == 3600
            elif s.source_type == "trigger":
                assert s.refresh_interval == 1800

    def test_invalid_yaml_raises_validation_error(self, tmp_path: Path) -> None:
        bad_yaml = tmp_path / "bad.yaml"
        bad_yaml.write_text(
            textwrap.dedent("""\
            sources:
              - name: "Missing Fields"
                url: "https://example.com"
        """)
        )
        with open(bad_yaml) as f:
            raw = yaml.safe_load(f)
        with pytest.raises(ValidationError):
            FeedsConfigFile.model_validate(raw)


# ── Sync to Database Tests ──


class TestSyncNewSources:
    def test_sync_new_sources_to_empty_db(self, db_session: Session, sample_yaml: Path) -> None:
        result = sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)
        assert result.added == 2
        assert result.updated == 0
        assert result.unchanged == 0

        sources = db_session.execute(select(Source)).scalars().all()
        assert len(sources) == 2

    def test_synced_source_has_correct_fields(self, db_session: Session, sample_yaml: Path) -> None:
        sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)
        source = db_session.execute(select(Source).where(Source.url == "https://example.com/feed.xml")).scalar_one()

        assert source.name == "Test Source"
        assert source.source_type == SourceType.discovery
        assert source.refresh_interval == 1800
        assert source.priority == 10
        assert source.enabled is True

    def test_disabled_source_synced_correctly(self, db_session: Session, sample_yaml: Path) -> None:
        sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)
        source = db_session.execute(select(Source).where(Source.url == "https://example.com/disabled.xml")).scalar_one()

        assert source.enabled is False
        assert source.source_type == SourceType.content


class TestSyncUpdateSources:
    def test_update_existing_source_attributes(self, db_session: Session, tmp_path: Path) -> None:
        existing = Source(
            name="Old Name",
            url="https://example.com/feed.xml",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=5,
            enabled=True,
        )
        db_session.add(existing)
        db_session.commit()

        data = {
            "sources": [
                {
                    "name": "New Name",
                    "url": "https://example.com/feed.xml",
                    "source_type": "discovery",
                    "fetch_type": "rss",
                    "refresh_interval": 3600,
                    "priority": 10,
                    "enabled": True,
                },
            ]
        }
        yaml_file = tmp_path / "update.yaml"
        yaml_file.write_text(yaml.dump(data))

        result = sync_sources_from_yaml(yaml_path=str(yaml_file), session=db_session)
        assert result.added == 0
        assert result.updated == 1
        assert result.unchanged == 0

        updated = db_session.execute(select(Source).where(Source.url == "https://example.com/feed.xml")).scalar_one()
        assert updated.name == "New Name"
        assert updated.refresh_interval == 3600
        assert updated.priority == 10

    def test_disable_existing_source(self, db_session: Session, tmp_path: Path) -> None:
        existing = Source(
            name="Active Source",
            url="https://example.com/active.xml",
            source_type=SourceType.content,
            refresh_interval=3600,
            priority=5,
            enabled=True,
        )
        db_session.add(existing)
        db_session.commit()

        data = {
            "sources": [
                {
                    "name": "Active Source",
                    "url": "https://example.com/active.xml",
                    "source_type": "content",
                    "fetch_type": "rss",
                    "refresh_interval": 3600,
                    "priority": 5,
                    "enabled": False,
                },
            ]
        }
        yaml_file = tmp_path / "disable.yaml"
        yaml_file.write_text(yaml.dump(data))

        result = sync_sources_from_yaml(yaml_path=str(yaml_file), session=db_session)
        assert result.updated == 1

        source = db_session.execute(select(Source).where(Source.url == "https://example.com/active.xml")).scalar_one()
        assert source.enabled is False


class TestSyncIdempotency:
    def test_double_sync_is_idempotent(self, db_session: Session, sample_yaml: Path) -> None:
        result1 = sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)
        assert result1.added == 2

        result2 = sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)
        assert result2.added == 0
        assert result2.updated == 0
        assert result2.unchanged == 2

        sources = db_session.execute(select(Source)).scalars().all()
        assert len(sources) == 2

    def test_triple_sync_no_duplicates(self, db_session: Session, sample_yaml: Path) -> None:
        for _ in range(3):
            sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)

        sources = db_session.execute(select(Source)).scalars().all()
        assert len(sources) == 2


class TestSyncRuntimeFieldsPreserved:
    def test_sync_does_not_overwrite_runtime_stats(self, db_session: Session, tmp_path: Path) -> None:
        """Runtime fields (success_count, fail_count, last_success_at) must not be overwritten by sync."""
        existing = Source(
            name="Tracked Source",
            url="https://example.com/tracked.xml",
            source_type=SourceType.discovery,
            refresh_interval=1800,
            priority=10,
            enabled=True,
            success_count=42,
            fail_count=3,
        )
        db_session.add(existing)
        db_session.commit()

        data = {
            "sources": [
                {
                    "name": "Tracked Source",
                    "url": "https://example.com/tracked.xml",
                    "source_type": "discovery",
                    "fetch_type": "rss",
                    "refresh_interval": 1800,
                    "priority": 10,
                    "enabled": True,
                },
            ]
        }
        yaml_file = tmp_path / "tracked.yaml"
        yaml_file.write_text(yaml.dump(data))

        sync_sources_from_yaml(yaml_path=str(yaml_file), session=db_session)

        source = db_session.execute(select(Source).where(Source.url == "https://example.com/tracked.xml")).scalar_one()
        assert source.success_count == 42
        assert source.fail_count == 3


class TestSessionOwnership:
    def test_external_session_transaction_is_not_auto_committed(self, db_session: Session, sample_yaml: Path) -> None:
        sync_sources_from_yaml(yaml_path=str(sample_yaml), session=db_session)
        db_session.rollback()
        sources = db_session.execute(select(Source)).scalars().all()
        assert len(sources) == 0


class TestSyncFullTier1:
    def test_sync_all_12_tier1_sources(self, db_session: Session) -> None:
        yaml_path = Path(__file__).parent.parent / "src" / "sources" / "feeds_config.yaml"
        result = sync_sources_from_yaml(yaml_path=str(yaml_path), session=db_session)
        assert result.added == 12
        assert result.updated == 0
        assert result.unchanged == 0

        sources = db_session.execute(select(Source)).scalars().all()
        assert len(sources) == 12

        type_map = {}
        for s in sources:
            type_map.setdefault(s.source_type, []).append(s)

        assert len(type_map[SourceType.discovery]) == 5
        assert len(type_map[SourceType.content]) == 4
        assert len(type_map[SourceType.trigger]) == 3


class TestSyncResult:
    def test_sync_result_defaults(self) -> None:
        r = SyncResult()
        assert r.added == 0
        assert r.updated == 0
        assert r.unchanged == 0
        assert r.errors == []

    def test_sync_result_not_shared_errors_list(self) -> None:
        r1 = SyncResult()
        r2 = SyncResult()
        r1.errors.append("err")
        assert r2.errors == []
