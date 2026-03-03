# Story 1.4: 消息源 YAML 配置管理

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 通过 YAML 配置文件管理消息源，可以新增、修改和禁用源，
So that 无需写代码即可管理 Tier 1 消息源。

## Acceptance Criteria

1. **Given** `src/sources/feeds_config.yaml` 存在 **When** 在 YAML 中添加一个新源（含 name, url, source_type, refresh_interval, priority, enabled） **Then** 执行源同步命令后，新源出现在 `sources` 数据库表中
2. YAML 中设置 `enabled: false` 的源在数据库中标记为禁用
3. YAML 中修改已有源的属性后，同步命令更新数据库中对应记录
4. 初始 YAML 预配置 12 个 Tier 1 源：Techmeme(discovery), TLDR AI(discovery), The Rundown AI(discovery), Ben's Bites(discovery), HN(discovery), The Decoder(content), TechCrunch AI(content), Ars Technica AI(content), The Verge(content), OpenAI Blog(trigger), Anthropic News(trigger), DeepMind Blog(trigger)
5. 每个源配置包含正确的 feed URL 和 refresh_interval（discovery: 30min, content: 60min, trigger: 30min）

## Tasks / Subtasks

- [x] Task 1: 定义 Pydantic Schema 用于 YAML 校验 (AC: #1)
  - [x] 1.1 在 `src/schemas/source.py` 定义 `SourceConfig` 和 `FeedsConfigFile` Pydantic 模型，用于校验 YAML 文件结构
  - [x] 1.2 `SourceConfig` 字段：name(str), url(str), source_type(SourceType 枚举), fetch_type(str, 枚举: rss/api/web), refresh_interval(int, 秒), priority(int), enabled(bool, 默认 true)
  - [x] 1.3 `FeedsConfigFile` 包含 `sources: list[SourceConfig]`
  - [x] 1.4 在 `src/schemas/__init__.py` 统一导出
- [x] Task 2: 创建 feeds_config.yaml 初始配置文件 (AC: #4, #5)
  - [x] 2.1 在 `src/sources/feeds_config.yaml` 创建包含 12 个 Tier 1 源的完整配置
  - [x] 2.2 每个源包含：name, url, source_type, fetch_type, refresh_interval, priority, enabled
  - [x] 2.3 各类型源的 refresh_interval：discovery=1800, content=3600, trigger=1800
  - [x] 2.4 URL 使用已验证的 RSS feed 地址或 API 端点
- [x] Task 3: 实现源同步命令 (AC: #1, #2, #3)
  - [x] 3.1 在 `src/sources/sync.py` 实现 `sync_sources_from_yaml(yaml_path: str | None = None) -> SyncResult`
  - [x] 3.2 加载并校验 YAML 文件（使用 Pydantic schema）
  - [x] 3.3 对比 YAML 和数据库中的源（以 url 为主键匹配）
  - [x] 3.4 YAML 中新增的源 → INSERT 到数据库
  - [x] 3.5 YAML 中已有的源且属性变化 → UPDATE 数据库记录
  - [x] 3.6 YAML 中 `enabled: false` 的源 → 数据库中标记为禁用
  - [x] 3.7 返回 `SyncResult`（added, updated, unchanged 计数）
  - [x] 3.8 添加 argparse CLI 入口，支持 `python -m src.sources` 命令行执行
- [x] Task 4: 测试 (AC: #1, #2, #3, #4, #5)
  - [x] 4.1 编写 `tests/test_source_sync.py`
  - [x] 4.2 测试场景：YAML 加载与校验、新源同步到数据库、已有源属性更新、enabled=false 禁用、多次同步幂等性
  - [x] 4.3 测试使用内存 SQLite 数据库
- [x] Task 5: 集成与 Makefile 命令 (AC: #1)
  - [x] 5.1 在 Makefile 添加 `sync-sources` 命令
  - [x] 5.2 更新 `src/sources/__init__.py` 导出

## Dev Notes

### Developer Context (最重要)

- 本 Story 是 Epic 1 的第四个故事，承接 Story 1.1（项目骨架+配置）、Story 1.2（数据模型 Source/RawContent/ContentEvent + Alembic 迁移）、Story 1.3（LLM 抽象层）。
- 本 Story 不涉及 LLM 调用——纯粹是 YAML 配置加载和数据库 CRUD 操作。
- 本 Story 是 Story 1.5（RSS 抓取器）和 Story 1.6（HN API 抓取器）的前置条件：抓取器依赖数据库中有配置好的 Source 记录。
- **核心价值**：让 Tristan 可以通过编辑一个 YAML 文件来管理所有消息源，无需写代码。YAML → 数据库同步是单向的（YAML 为 Source of Truth）。
- **Source 模型已存在**：`src/db/models/source.py` 包含 Source 和 SourceType 枚举（discovery/content/trigger/community/deep），在 Story 1.2 已创建并迁移。**不需要新建数据库模型或 Alembic 迁移**。
- **schemas 目录**需要新建 `src/schemas/source.py`，用 Pydantic 模型校验 YAML 文件结构（遵循架构文档：Pydantic schemas 在 `src/schemas/`，与 `db/models` 分开）。

### Technical Requirements

- **YAML 解析**：使用 Python 标准库 `yaml`（PyYAML）。需要确认 PyYAML 是否已在依赖中，如果没有需要 `uv add pyyaml`。
- **Pydantic 校验**：使用 Pydantic V2 模型对 YAML 文件结构进行类型安全校验。`SourceConfig` 模型的 `source_type` 字段复用 `SourceType` 枚举（from `src.db.models.source`）。
- **ORM**：SQLAlchemy 2.0 `select()` 风格。Session 使用 `get_db_session()` context manager 模式。
- **配置**：YAML 文件路径默认 `src/sources/feeds_config.yaml`，可通过参数覆盖。
- **日志**：使用 `loguru` 的 `logger`，禁止 `print`。
- **HTTP 客户端**：本 Story 不涉及 HTTP 请求。
- **CLI 入口**：函数入口 + `if __name__ == "__main__"` argparse CLI 入口，支持独立运行。

### Architecture Compliance

- **模块边界**：源配置管理在 `src/sources/` 模块内。Schema 在 `src/schemas/source.py`。
- **数据层**：直接操作已有的 `Source` 模型（`src/db/models/source.py`），通过 `src/db/session.py` 的 session 管理。
- **Pydantic vs SQLAlchemy 分离**：Pydantic schema 用于 YAML 文件校验，SQLAlchemy model 用于数据库操作。两者不混用。
- **YAML 为 Source of Truth**：数据库中的 Source 记录通过 YAML 同步，不支持从数据库反向写 YAML。

### Library / Framework Requirements

- **PyYAML**：可能需要新增依赖（`uv add pyyaml`），用于解析 YAML 文件。检查 `pyproject.toml` 是否已包含。
- **SQLAlchemy 2.0**：已安装（`sqlalchemy>=2.0.48`）。
- **Pydantic V2**：已安装（通过 pydantic-settings 依赖链）。
- **loguru**：已安装。

### File Structure Requirements

**必建文件：**

```
src/schemas/
├── __init__.py          # 新建，导出 SourceConfig, FeedsConfigFile
└── source.py            # 新建，YAML 校验的 Pydantic 模型

src/sources/
├── __init__.py          # 已存在（空），更新导出
├── feeds_config.yaml    # 新建，12 个 Tier 1 源配置
└── sync.py              # 新建，YAML→数据库同步逻辑 + CLI 入口

tests/
└── test_source_sync.py  # 新建，源同步测试
```

**修改文件：**
- `Makefile` — 添加 `sync-sources` 命令

### Testing Requirements

- 测试数据库使用 SQLite 内存模式（`sqlite:///:memory:`）。
- 测试场景（最低要求）：
  1. YAML 文件加载并通过 Pydantic 校验
  2. 新源从 YAML 同步到空数据库 → INSERT 成功，数据库记录数匹配
  3. 已有源的属性在 YAML 中修改后 → UPDATE 成功，属性已更新
  4. `enabled: false` 的源同步后 → 数据库中该源 `enabled=False`
  5. 多次同步同一个 YAML → 幂等，不产生重复记录
  6. YAML 校验失败（如缺少必填字段）→ 抛出明确异常
  7. 12 个 Tier 1 源全部成功同步，source_type 映射正确

### Previous Story Intelligence (from 1.1 + 1.2 + 1.3)

**来自 Story 1.1 的经验：**
- `get_settings()` 返回 `Settings` 实例，配置路径通过 `.env` 管理
- ruff 配置 line-length=120，target-version=py312
- Makefile 作为开发命令入口（make setup / lint / test / db-migrate）

**来自 Story 1.2 的经验：**
- Source 模型已有完整字段定义：id, name, url, source_type(SourceType 枚举), refresh_interval, priority, enabled, success_count, fail_count, last_success_at, created_at, updated_at
- SourceType 枚举值：discovery, content, trigger, community, deep
- 枚举使用 `StrEnum`（非 `str, Enum`）
- Session 使用 `get_db_session()` generator（`yield session`），调用方用 `next()` 或 for 循环
- 模型 `__repr__` 是推荐模式
- 索引：`ix_raw_contents_url` 唯一索引（URL 去重用）

**来自 Story 1.3 的经验：**
- 文件模块导出模式：在 `__init__.py` 中定义 `__all__` 列表
- 测试 fixture 模式：使用 `@pytest.fixture` 提供内存数据库 session
- Code Review 中发现的问题：函数放置位置要与任务描述一致；静默吞错误是高风险问题
- 项目当前有 68 个测试全部通过

### Git Intelligence Summary

- 最近提交：`0bc2458 1-3-llm-abstraction-layer`
- 项目处于 Epic 1 的基础设施搭建阶段，已完成 3/7 故事
- 源码结构稳定：`src/config/`、`src/db/`、`src/llm/` 已建立
- `src/sources/` 目录已存在但仅有空的 `__init__.py`
- `src/schemas/` 目录尚不存在，需要新建

### Latest Tech Information

**12 个 Tier 1 源 Feed URL：**

| # | 名称 | source_type | fetch_type | URL |
|---|------|------------|------------|-----|
| 1 | Techmeme | discovery | web | https://www.techmeme.com/feed.xml |
| 2 | TLDR AI | discovery | web | https://tldr.tech/ai/rss |
| 3 | The Rundown AI | discovery | rss | https://www.therundown.ai/rss |
| 4 | Ben's Bites | discovery | rss | https://bensbites.beehiiv.com/feed |
| 5 | Hacker News | discovery | api | https://hacker-news.firebaseio.com/v0 |
| 6 | The Decoder | content | rss | https://the-decoder.com/feed/ |
| 7 | TechCrunch AI | content | rss | https://techcrunch.com/category/artificial-intelligence/feed/ |
| 8 | Ars Technica AI | content | rss | https://feeds.arstechnica.com/arstechnica/technology-lab |
| 9 | The Verge AI | content | rss | https://www.theverge.com/rss/ai-artificial-intelligence/index.xml |
| 10 | OpenAI Blog | trigger | rss | https://openai.com/blog/rss.xml |
| 11 | Anthropic News | trigger | rss | https://www.anthropic.com/rss.xml |
| 12 | DeepMind Blog | trigger | rss | https://deepmind.google/blog/rss.xml |

**YAML 文件格式设计：**

```yaml
sources:
  - name: "Techmeme"
    url: "https://www.techmeme.com/feed.xml"
    source_type: "discovery"
    fetch_type: "web"
    refresh_interval: 1800
    priority: 10
    enabled: true

  - name: "Hacker News"
    url: "https://hacker-news.firebaseio.com/v0"
    source_type: "discovery"
    fetch_type: "api"
    refresh_interval: 1800
    priority: 8
    enabled: true
```

**同步逻辑设计要点：**
- 以 `url` 作为 YAML 和数据库记录的匹配键（唯一标识一个源）
- 同步策略：YAML 中存在 → 数据库中不存在 = INSERT；YAML 中存在 → 数据库中已存在且属性不同 = UPDATE；数据库中存在但 YAML 中不存在 = 不操作（保留历史数据）
- 同步不删除数据库中的源——只做"加和改"，不做"删"。避免误操作导致历史数据丢失
- `success_count`、`fail_count`、`last_success_at` 是运行时统计字段，同步时不覆盖

### Project Context Reference

- `_bmad-output/planning-artifacts/epics.md` — Story 1.4 详细 AC
- `_bmad-output/planning-artifacts/architecture.md` — 消息源配置采用 YAML 格式（`src/sources/feeds_config.yaml`），按 source_type 分类管理
- `_bmad-output/planning-artifacts/prd.md` — FR1（配置文件管理消息源）、FR3（统一格式存库）
- `_bmad-output/project-context.md` — Python rules、SQLAlchemy 2.0 select() 风格、Pydantic schemas 在 src/schemas/
- `_bmad-output/implementation-artifacts/1-2-data-models-and-db-migration.md` — Source 模型定义模式
- `_bmad-output/implementation-artifacts/1-3-llm-abstraction-layer.md` — 测试 fixture 模式、模块导出模式

### Story Completion Status

- Story 文档状态：`ready-for-dev`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus (Cursor)

### Debug Log References

- PyYAML 未在 pyproject.toml 中，通过 `uv add pyyaml` 添加（v6.0.3）
- `python -m src.sources.sync` 因 `__init__.py` 导入产生 RuntimeWarning，改用 `__main__.py` 入口解决

### Completion Notes List

- Task 1: 创建 `src/schemas/source.py`（SourceConfig + FeedsConfigFile Pydantic 模型）和 `src/schemas/__init__.py`（统一导出）。FetchType 使用 StrEnum 枚举（rss/api/web）
- Task 2: 创建 `src/sources/feeds_config.yaml`，包含 12 个 Tier 1 源，discovery(5)=1800s, content(4)=3600s, trigger(3)=1800s
- Task 3: 实现 `src/sources/sync.py`，核心函数 `sync_sources_from_yaml()`，以 url 为主键匹配，只做 INSERT/UPDATE 不做 DELETE，不覆盖运行时统计字段
- Task 4: 编写 23 个测试覆盖全部 AC：schema 校验、新源同步、属性更新、禁用、幂等性、运行时字段保留、12 源完整同步
- Task 5: Makefile 添加 `sync-sources` 命令，`src/sources/__init__.py` 导出 SyncResult 和 sync_sources_from_yaml
- 全量测试 91 passed（68 原有 + 23 新增），lint 全部通过

### File List

**新建文件：**
- `src/schemas/__init__.py`
- `src/schemas/source.py`
- `src/sources/feeds_config.yaml`
- `src/sources/sync.py`
- `src/sources/__main__.py`
- `tests/test_source_sync.py`

**修改文件：**
- `Makefile` — 添加 sync-sources 命令
- `src/sources/__init__.py` — 添加导出
- `pyproject.toml` — 添加 pyyaml 依赖（由 uv add 自动更新）
- `uv.lock` — 依赖锁文件更新
- `_bmad-output/implementation-artifacts/1-4-source-yaml-config-management.md` — 代码评审与修复记录
- `_bmad-output/implementation-artifacts/sprint-status.yaml` — Story 状态同步

## Senior Developer Review (AI)

- Reviewer: Amelia
- Date: 2026-03-04
- Outcome: Approve

### Findings

- [x] [High] `src/schemas/source.py` 的 `source_type` 应为 `SourceType` 枚举而不是 `str`
- [x] [High] `src/sources/sync.py` CLI 输出使用了 `print`，违反项目日志规则
- [x] [Medium] `sync_sources_from_yaml()` 在外部传入 session 时不应强制 commit/rollback
- [x] [Medium] Story File List 未记录全部实际变更文件
- [x] [Low] 保留：`SyncResult.errors` 当前未被写入（不阻塞 Story 完成）

### Verification

- `uv run pytest tests/test_source_sync.py -v` → 25 passed
- `uv run pytest tests/ -q` → 93 passed

## Change Log

- 2026-03-04: Dev implementation completed and moved to review
- 2026-03-04: Code review fixes applied (schema enum typing, logger-only CLI output, external session transaction ownership, story file list sync), status moved to done
