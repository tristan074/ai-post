from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent


class TestDirectoryStructure:
    """Verify the project directory skeleton matches architecture spec."""

    REQUIRED_DIRS = [
        "src",
        "src/config",
        "src/db",
        "src/db/models",
        "src/schemas",
        "src/llm",
        "src/sources",
        "src/pipeline",
        "src/platforms",
        "src/platforms/wechat",
        "src/platforms/douyin",
        "data",
        "output",
        "tests",
        "tests/fixtures",
    ]

    REQUIRED_INIT_FILES = [
        "src/__init__.py",
        "src/config/__init__.py",
        "src/db/__init__.py",
        "src/db/models/__init__.py",
        "src/schemas/__init__.py",
        "src/llm/__init__.py",
        "src/sources/__init__.py",
        "src/pipeline/__init__.py",
        "src/platforms/__init__.py",
        "src/platforms/wechat/__init__.py",
        "src/platforms/douyin/__init__.py",
        "tests/__init__.py",
    ]

    def test_required_directories_exist(self) -> None:
        for dir_path in self.REQUIRED_DIRS:
            assert (PROJECT_ROOT / dir_path).is_dir(), f"Missing directory: {dir_path}"

    def test_required_init_files_exist(self) -> None:
        for file_path in self.REQUIRED_INIT_FILES:
            assert (PROJECT_ROOT / file_path).is_file(), f"Missing __init__.py: {file_path}"

    def test_conftest_exists(self) -> None:
        assert (PROJECT_ROOT / "tests/conftest.py").is_file()


class TestProjectFiles:
    """Verify critical project configuration files exist."""

    def test_pyproject_toml_exists(self) -> None:
        assert (PROJECT_ROOT / "pyproject.toml").is_file()

    def test_uv_lock_exists(self) -> None:
        assert (PROJECT_ROOT / "uv.lock").is_file()

    def test_makefile_exists(self) -> None:
        assert (PROJECT_ROOT / "Makefile").is_file()

    def test_env_example_exists(self) -> None:
        assert (PROJECT_ROOT / ".env.example").is_file()

    def test_gitignore_exists(self) -> None:
        assert (PROJECT_ROOT / ".gitignore").is_file()

    def test_settings_module_exists(self) -> None:
        assert (PROJECT_ROOT / "src/config/settings.py").is_file()


class TestGitignoreContents:
    """Verify .gitignore contains required entries."""

    REQUIRED_ENTRIES = [
        "__pycache__/",
        ".env",
        "data/",
        "output/",
        "browser_contexts/",
        ".venv/",
    ]

    def test_gitignore_has_required_entries(self) -> None:
        content = (PROJECT_ROOT / ".gitignore").read_text()
        for entry in self.REQUIRED_ENTRIES:
            assert entry in content, f"Missing .gitignore entry: {entry}"


class TestPyprojectConfig:
    """Verify pyproject.toml has correct configuration."""

    def test_project_name(self) -> None:
        content = (PROJECT_ROOT / "pyproject.toml").read_text()
        assert 'name = "ai-post"' in content

    def test_python_version_constraint(self) -> None:
        content = (PROJECT_ROOT / "pyproject.toml").read_text()
        assert ">=3.12" in content
        assert "<3.13" in content

    def test_core_dependencies_declared(self) -> None:
        content = (PROJECT_ROOT / "pyproject.toml").read_text()
        for dep in ["sqlalchemy", "alembic", "httpx", "pydantic-settings", "loguru"]:
            assert dep in content, f"Missing core dependency: {dep}"

    def test_dev_dependencies_declared(self) -> None:
        content = (PROJECT_ROOT / "pyproject.toml").read_text()
        for dep in ["ruff", "pytest"]:
            assert dep in content, f"Missing dev dependency: {dep}"

    def test_ruff_config_present(self) -> None:
        content = (PROJECT_ROOT / "pyproject.toml").read_text()
        assert "[tool.ruff]" in content
        assert 'target-version = "py312"' in content
        assert "line-length = 120" in content


class TestEnvExample:
    """Verify .env.example contains all required config keys."""

    REQUIRED_KEYS = [
        "DATABASE_URL",
        "MINIMAX_API_KEY",
        "MINIMAX_GROUP_ID",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "LLM_FALLBACK_CHAIN",
        "WECHAT_APP_ID",
        "WECHAT_APP_SECRET",
        "MONTHLY_COST_ALERT_THRESHOLD",
        "HOT_SCORE_THRESHOLD",
        "WARM_SCORE_THRESHOLD",
        "CLUSTER_BATCH_SIZE",
        "CLUSTER_MIN_CONFIDENCE",
        "CLUSTER_CONTENT_MAX_CHARS",
    ]

    def test_env_example_has_all_keys(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text()
        for key in self.REQUIRED_KEYS:
            assert key in content, f"Missing .env.example key: {key}"
