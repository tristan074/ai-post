# Story 1.1: 项目初始化与基础配置

Status: done

## Story

As a 开发者（Tristan），
I want 初始化项目骨架，包含依赖管理、配置系统和开发工具链，
So that 后续所有模块有统一的项目结构和配置基础可依赖。

## Acceptance Criteria

1. **Given** 一台安装了 Python 3.12 和 uv 的开发机器 **When** 执行 `make setup` **Then** 项目依赖全部安装完成，`src/` 目录结构按架构文档建立
2. `src/config/settings.py` 使用 pydantic-settings 从 `.env` 读取配置（DATABASE_URL、各 AI provider API Key 等）
3. `.env.example` 包含所有需要的配置项模板（含注释说明）
4. `Makefile` 包含 setup / lint / test / db-migrate 命令
5. `ruff check` 和 `ruff format --check` 通过
6. `.gitignore` 已配置（data/、.env、browser_contexts/、output/、__pycache__/）
7. `pyproject.toml` 声明了所有核心依赖（sqlalchemy, alembic, httpx, pydantic-settings, loguru, ruff, pytest）

## Tasks / Subtasks

- [x] Task 1: uv 项目初始化 (AC: #1, #7)
  - [x] 1.1 执行 `uv init` 生成 pyproject.toml（项目根目录已存在，需调整）
  - [x] 1.2 配置 pyproject.toml：project name="ai-post"，requires-python=">=3.12,<3.13"
  - [x] 1.3 添加核心依赖：`uv add sqlalchemy alembic httpx pydantic-settings loguru`
  - [x] 1.4 添加开发依赖：`uv add --dev ruff pytest`
  - [x] 1.5 确认 uv.lock 生成并可提交 git
- [x] Task 2: 目录结构创建 (AC: #1)
  - [x] 2.1 创建 src/ 及所有子模块目录（含 __init__.py）
  - [x] 2.2 创建 data/ 和 output/ 目录
  - [x] 2.3 创建 tests/ 目录（含 __init__.py, conftest.py, fixtures/）
- [x] Task 3: 配置系统 (AC: #2, #3)
  - [x] 3.1 实现 src/config/settings.py（BaseSettings + SettingsConfigDict）
  - [x] 3.2 创建 .env.example 模板
- [x] Task 4: 开发工具链 (AC: #4, #5, #6)
  - [x] 4.1 创建 Makefile（setup / lint / test / db-migrate / db-reset）
  - [x] 4.2 配置 .gitignore
  - [x] 4.3 在 pyproject.toml 中配置 ruff
  - [x] 4.4 确认 ruff check 和 ruff format --check 通过

## Dev Notes

### 项目结构（必须完全遵循）

```
ai-post/
├── README.md
├── pyproject.toml
├── uv.lock
├── Makefile
├── .env.example
├── .env                       # .gitignore
├── .gitignore
├── alembic.ini                # Story 1.2 创建，本 Story 不涉及
│
├── src/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py
│   ├── db/
│   │   ├── __init__.py
│   │   ├── session.py         # Story 1.2 实现
│   │   ├── models/
│   │   │   └── __init__.py
│   │   └── migrations/        # Story 1.2 创建
│   ├── schemas/
│   │   └── __init__.py
│   ├── llm/
│   │   └── __init__.py
│   ├── sources/
│   │   └── __init__.py
│   ├── pipeline/
│   │   └── __init__.py
│   └── platforms/
│       ├── __init__.py
│       ├── wechat/
│       │   └── __init__.py
│       └── douyin/
│           └── __init__.py
│
├── data/                      # .gitignore
├── output/                    # .gitignore
└── tests/
    ├── __init__.py
    ├── conftest.py
    └── fixtures/
```

**重要：** 本 Story 只创建目录骨架和 `__init__.py`。具体模块文件（如 session.py、model 文件等）由后续 Story 创建。唯一需要实现逻辑的文件是 `src/config/settings.py`。

### settings.py 实现规范

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "sqlite:///data/ai-post.db"

    # LLM Providers
    minimax_api_key: str = ""
    minimax_group_id: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # LLM Fallback Chain Order
    llm_fallback_chain: list[str] = ["minimax", "openai", "claude"]

    # WeChat Official Account
    wechat_app_id: str = ""
    wechat_app_secret: str = ""

    # Cost Alert
    monthly_cost_alert_threshold: float = 200.0  # 元

    # Hot/Warm Classification Thresholds
    hot_score_threshold: float = 0.7
    warm_score_threshold: float = 0.3


def get_settings() -> Settings:
    return Settings()
```

**关键点：**
- 必须用 `pydantic_settings`（注意下划线），不是 `pydantic.settings`
- 安装的包名是 `pydantic-settings`（连字符），import 用 `pydantic_settings`（下划线）
- `extra="ignore"` 防止 .env 中有多余变量时报错
- 所有字段都有默认值，确保项目能在没有 .env 的情况下启动（只是功能受限）
- 禁止使用 `os.getenv()`，所有配置读取通过 `get_settings()` 获取

### .env.example 模板

```bash
# Database
DATABASE_URL=sqlite:///data/ai-post.db

# LLM Providers - MiniMax (primary)
MINIMAX_API_KEY=your_minimax_api_key
MINIMAX_GROUP_ID=your_minimax_group_id

# LLM Providers - OpenAI (fallback 1)
OPENAI_API_KEY=your_openai_api_key

# LLM Providers - Anthropic/Claude (fallback 2)
ANTHROPIC_API_KEY=your_anthropic_api_key

# WeChat Official Account API
WECHAT_APP_ID=your_wechat_app_id
WECHAT_APP_SECRET=your_wechat_app_secret

# Cost Alert Threshold (CNY)
MONTHLY_COST_ALERT_THRESHOLD=200.0
```

### Makefile 规范

```makefile
.PHONY: setup lint test db-migrate db-reset

setup:
	uv sync
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from .env.example"; fi

lint:
	uv run ruff check --fix src/ tests/
	uv run ruff format src/ tests/

test:
	uv run pytest tests/ -v

db-migrate:
	uv run alembic upgrade head

db-reset:
	rm -f data/ai-post.db
	uv run alembic upgrade head
```

**注意：**
- 使用 `uv run` 前缀执行所有 Python 工具命令，确保在正确的虚拟环境中运行
- `make setup` 执行 `uv sync`（安装依赖）+ 自动从 .env.example 创建 .env（仅当 .env 不存在时）
- `db-migrate` 和 `db-reset` 依赖 Alembic 配置，本 Story 先写入 Makefile，但实际 Alembic 在 Story 1.2 配置

### pyproject.toml ruff 配置

```toml
[tool.ruff]
target-version = "py312"
line-length = 120
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]

[tool.ruff.lint.isort]
known-first-party = ["src"]
```

- `target-version = "py312"` 对齐 Python 版本
- `line-length = 120` 适合现代屏幕
- `select` 包含 E(pycodestyle errors)、F(pyflakes)、I(isort)、UP(pyupgrade)
- `known-first-party` 确保 src 包的 import 分组正确

### .gitignore 必须包含的条目

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
dist/

# Virtual Environment
.venv/

# Environment
.env

# Data
data/
output/

# Browser Automation
browser_contexts/

# IDE
.idea/
.vscode/
*.swp

# OS
.DS_Store

# BMAD Output (optional, based on preference)
# _bmad-output/
```

### Project Structure Notes

- 完全对齐架构文档的目录结构
- `src/` 下所有模块目录在此 Story 中只创建 `__init__.py` 占位
- `src/db/session.py` 和 `alembic.ini` 不在本 Story 范围，在 Story 1.2 实现
- `src/sources/feeds_config.yaml` 不在本 Story 范围，在 Story 1.4 实现

### uv 初始化注意事项

- 项目根目录已有文件（如 _bmad-output/、docs/），`uv init` 应在已有目录中执行
- 若 `uv init` 因目录非空报错，可手动创建 pyproject.toml 并运行 `uv add` 添加依赖
- `uv init` 默认创建 `hello.py` 或 `src/ai_post/__init__.py`（app layout），需删除并调整为本项目的 `src/__init__.py` 结构
- `uv lock` 会自动在 `uv add` 时执行，无需单独运行

### References

- [Source: _bmad-output/planning-artifacts/architecture.md#Core Architectural Decisions - Decision 4: Module Structure]
- [Source: _bmad-output/planning-artifacts/architecture.md#Project Structure & Boundaries - Complete Project Directory Structure]
- [Source: _bmad-output/planning-artifacts/architecture.md#Starter Template Evaluation - Selected Approach]
- [Source: _bmad-output/planning-artifacts/architecture.md#Implementation Patterns & Consistency Rules]
- [Source: _bmad-output/project-context.md#Technology Stack & Versions]
- [Source: _bmad-output/project-context.md#Critical Implementation Rules]
- [Source: _bmad-output/project-context.md#Development Workflow Rules]
- [Source: _bmad-output/planning-artifacts/prd.md#自动化管道技术需求]

## Dev Agent Record

### Agent Model Used

Claude (Cursor IDE)

### Debug Log References

无异常，所有步骤一次性通过。Code Review 后已修复 3 个中优先级问题。

### Completion Notes List

- Task 1: uv init 初始化项目，删除自动生成的 main.py，添加核心依赖（sqlalchemy, alembic, httpx, pydantic-settings, loguru）和开发依赖（ruff, pytest），uv.lock 已生成
- Task 2: 创建完整目录骨架（src/ 下 config, db, db/models, schemas, llm, sources, pipeline, platforms/wechat, platforms/douyin），data/, output/, tests/fixtures/，所有 Python 包含 __init__.py
- Task 3: 实现 src/config/settings.py（pydantic-settings BaseSettings，extra="ignore"，所有字段有默认值），创建 .env.example 模板
- Task 4: 创建 Makefile（setup/lint/test/db-migrate/db-reset），配置 .gitignore（含 data/, output/, .env, browser_contexts/, .venv/, __pycache__/），pyproject.toml 中配置 ruff（py312, line-length=120, select E/F/I/UP）
- Code Review 修复：
  - `Makefile` 的 `setup` 增加条件化迁移执行（存在 `alembic.ini` 时执行 `db-migrate`，否则提示跳过）
  - `.env.example` 增加 `LLM_FALLBACK_CHAIN`、`HOT_SCORE_THRESHOLD`、`WARM_SCORE_THRESHOLD`
  - `settings.py` 的 `llm_fallback_chain` 改为 `Field(default_factory=...)`，避免可变默认值风险
  - 新增测试：fallback chain 环境变量覆盖；更新 `.env.example` 必填键校验
- 测试：28 个测试全部通过（12 个 settings 测试 + 16 个项目结构测试）
- Lint：ruff check + ruff format --check 全部通过

### Change Log

- 2026-03-04: Story 1.1 实现完成 — 项目初始化、目录结构、配置系统、开发工具链
- 2026-03-04: Code Review 修复完成 — 3 个中优先级问题已自动修复并验证通过

### File List

- pyproject.toml (新建)
- uv.lock (新建)
- .python-version (新建)
- Makefile (新建)
- .env.example (新建)
- .gitignore (新建)
- src/__init__.py (新建)
- src/config/__init__.py (新建)
- src/config/settings.py (新建)
- src/db/__init__.py (新建)
- src/db/models/__init__.py (新建)
- src/schemas/__init__.py (新建)
- src/llm/__init__.py (新建)
- src/sources/__init__.py (新建)
- src/pipeline/__init__.py (新建)
- src/platforms/__init__.py (新建)
- src/platforms/wechat/__init__.py (新建)
- src/platforms/douyin/__init__.py (新建)
- tests/__init__.py (新建)
- tests/conftest.py (新建)
- tests/test_settings.py (新建)
- tests/test_project_structure.py (新建)

## Senior Developer Review (AI)

### Review Date

2026-03-04

### Review Outcome

Approve

### Findings Summary

- High: 0
- Medium: 3（全部已修复）
- Low: 2（记录，后续优化）

### Action Items

- [x] [Medium] `Makefile` setup 对齐开发规则，增加条件化 migration 执行
- [x] [Medium] `.env.example` 补全 `LLM_FALLBACK_CHAIN`、`HOT_SCORE_THRESHOLD`、`WARM_SCORE_THRESHOLD`
- [x] [Medium] `settings.py` 使用 `Field(default_factory=...)` 避免可变默认值
