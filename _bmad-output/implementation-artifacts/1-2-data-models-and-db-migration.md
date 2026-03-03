# Story 1.2: 数据模型与数据库迁移

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a 开发者（Tristan），
I want 建立 Source、RawContent 和 ContentEvent 数据模型并完成初始数据库迁移，
so that 消息源配置和抓取的内容有地方持久化存储，且状态变更可追溯。

## Acceptance Criteria

1. **Given** 项目已初始化（Story 1.1 完成） **When** 执行 `make db-migrate` **Then** SQLite 数据库在 `data/ai-post.db` 创建成功
2. `sources` 表含字段：`id`, `name`, `url`, `source_type`（枚举: `discovery/content/trigger/community/deep`）, `refresh_interval`, `priority`, `enabled`, `success_count`, `fail_count`, `last_success_at`, `created_at`, `updated_at`
3. `raw_contents` 表含字段：`id`, `source_id`（FK -> `sources`）, `title`, `url`, `content_text`, `author`, `published_at`, `raw_metadata`（JSON）, `status`（枚举: `fetched/deduplicated/clustered`）, `fetched_at`, `created_at`
4. `content_events` 表含字段：`id`, `entity_type`, `entity_id`, `from_status`, `to_status`, `timestamp`, `metadata`（JSON）
5. Alembic 配置 `render_as_batch=True`（SQLite 兼容）
6. `db/session.py` 提供 engine 和 Session factory，数据库路径从 settings 读取
7. `db/models/__init__.py` 统一导出所有 model
8. 所有表名使用复数 snake_case（`sources`, `raw_contents`, `content_events`）
9. 索引：`raw_contents.url`（唯一性检查用）、`raw_contents.status`、`content_events.entity_type + entity_id`

## Tasks / Subtasks

- [x] Task 1: 定义三个核心模型与枚举（AC: #2, #3, #4, #8）
  - [x] 在 `src/db/models/source.py` 定义 `Source` 模型和 `SourceType` 枚举
  - [x] 在 `src/db/models/raw_content.py` 定义 `RawContent` 模型和 `RawContentStatus` 枚举
  - [x] 在 `src/db/models/content_event.py` 定义 `ContentEvent` 模型（含 `metadata` JSON 字段）
  - [x] 三个模型统一包含时间字段，命名遵循 snake_case
- [x] Task 2: 建立会话与模型导出（AC: #6, #7）
  - [x] 在 `src/db/session.py` 建立 `engine` 与 `SessionLocal`（或等价 factory）
  - [x] `database_url` 从 `src/config/settings.py` 的 settings 获取，禁止 `os.getenv()`
  - [x] 在 `src/db/models/__init__.py` 统一导出 `Source`、`RawContent`、`ContentEvent` 与相关枚举
- [x] Task 3: 初始化 Alembic 并生成首个迁移（AC: #1, #5, #8, #9）
  - [x] 初始化 `alembic.ini` 与 `src/db/migrations/` 结构
  - [x] 在迁移环境中开启 `render_as_batch=True`
  - [x] 生成初始迁移文件，创建 `sources`、`raw_contents`、`content_events`
  - [x] 在迁移中创建索引：`raw_contents.url`、`raw_contents.status`、`content_events(entity_type, entity_id)`
- [x] Task 4: 验证迁移与基础回归（AC: #1, #2, #3, #4, #9）
  - [x] 执行 `make db-migrate` 并确认 `data/ai-post.db` 生成
  - [x] 使用 SQLAlchemy inspector 或等价方式验证表结构和索引
  - [x] 为模型映射和迁移结果补最小测试（至少 1 个迁移可用性测试）

## Dev Notes

### Developer Context (最重要)

- 本 Story 是 Epic 1 的第二个故事，必须承接 Story 1.1 已交付的项目骨架与配置系统，不能重构目录或工具链。
- 本阶段目标是“数据底座可用”，不是抓取逻辑实现；禁止把 `sources/` 抓取器逻辑混入本 Story。
- 本项目后续所有流程（去重、聚类、发布、追溯）都依赖状态模型，`status` 字段与 `ContentEvent` 双轨并存是硬约束。
- 表结构要优先保证后续可演进（Topic/Material/Publication/LLMUsage 未来会追加），因此命名和键设计必须稳定。

### Technical Requirements

- ORM 强制 `SQLAlchemy 2.0` 风格，查询使用 `select()`，禁止 legacy `query()` 风格。
- HTTP 库规范为 `httpx`，但本 Story 基本不涉及外部请求。
- 配置强制通过 `pydantic-settings`：`src/config/settings.py` -> `get_settings()` 读取数据库连接串。
- 枚举建议使用 `str, Enum` 组合，确保数据库值可读、可迁移。
- JSON 字段用于半结构化数据：`raw_metadata`（内容元信息）、`metadata`（事件扩展信息）。

### Architecture Compliance

- 遵循架构既定优先顺序：`db/models` -> `llm` -> `config` -> `sources`...
- 本 Story 交付边界仅限数据层：`src/db/models/*`、`src/db/session.py`、`alembic.ini`、`src/db/migrations/*`。
- 必须落实架构红线：所有 schema 变更都通过 Alembic migration，禁止手写 SQL DDL 直接改库。
- 保持“步骤可重跑”理念：迁移应可在新库环境稳定执行，失败可追溯。

### Library / Framework Requirements

- `SQLAlchemy`：使用当前 2.0 系列稳定版语义（查询/映射 API 不混用旧接口）。
- `Alembic`：使用 batch migration 策略兼容 SQLite（`render_as_batch=True`）。
- `pydantic-settings`：保持 v2 体系兼容，配置读取与类型校验一体化。
- `pytest`：最小验证迁移和模型导出可用（MVP 阶段轻量即可）。

### File Structure Requirements

- 必建文件：
  - `src/db/session.py`
  - `src/db/models/source.py`
  - `src/db/models/raw_content.py`
  - `src/db/models/content_event.py`
  - `src/db/models/__init__.py`（更新导出）
  - `alembic.ini`
  - `src/db/migrations/env.py`
  - `src/db/migrations/versions/<timestamp>_init_core_tables.py`
- 表命名必须为复数 snake_case：`sources`, `raw_contents`, `content_events`。
- 索引命名遵循 `ix_<table>_<columns>` 约定，复合索引体现列组合语义。

### Testing Requirements

- 最少验证项：
  - `make db-migrate` 在干净环境成功执行；
  - 三张表和关键索引存在；
  - `src/db/models/__init__.py` 导出可被上层模块直接 import。
- 推荐补充：
  - 内存 SQLite 的模型建表测试；
  - Alembic 升级到 head 的 smoke test。

### Previous Story Intelligence (from 1.1)

- Story 1.1 已建立统一目录骨架、Makefile、settings、ruff/pytest 规范，且完成过一轮 code review 修复。
- `settings.py` 已提供 `database_url` 默认值，直接复用，不要重复定义配置入口。
- 项目当前 Python 文件极少（仅配置文件和测试），本 Story 要建立第一批真实业务模型，注意保持命名风格与导入结构清晰。

### Git Intelligence Summary

- 最近提交以规划文档为主，唯一功能提交是 `feat: 1-1-project-init-and-base-config.`，说明当前分支仍处于基础设施早期阶段。
- 既有提交已包含 `sprint-status.yaml` 与 Story 1.1 记录，建议本 Story 同步保持文档与状态一致更新。
- 代码层尚未引入复杂模式，适合在本 Story 确立“模型 + 迁移 + 会话”的标准模板，供后续 Story 复用。

### Latest Tech Information (Web Intelligence)

- `SQLAlchemy`：2.0 系列仍是稳定主线，继续坚持 2.0 API 可避免未来迁移成本。
- `Alembic`：最新文档持续强调 SQLite 使用 batch 模式处理结构变更，`render_as_batch=True` 仍为关键要求。
- `pydantic-settings`：v2 系列与 Pydantic v2 兼容稳定，当前配置体系可延续，无需在本 Story 调整配置范式。

### Project Context Reference

- 关键规则来源：
  - `_bmad-output/planning-artifacts/epics.md`（Story 1.2 AC 与 Epic 1 边界）
  - `_bmad-output/planning-artifacts/architecture.md`（数据架构、模块边界、迁移规范）
  - `_bmad-output/planning-artifacts/prd.md`（FR3/FR37/FR38 与 NFR 约束）
  - `_bmad-output/project-context.md`（实现规则：SQLAlchemy 2.0、pydantic-settings、Alembic、loguru）
  - `_bmad-output/implementation-artifacts/1-1-project-init-and-base-config.md`（前序故事经验）

### Story Completion Status

- Story 文档状态：`ready-for-dev`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Claude (Cursor IDE)

### Debug Log References

- `uv run pytest tests/test_db_models_and_session.py -v`（红灯：5 failed -> 绿灯：6 passed）
- `uv run pytest tests/test_db_migration.py -v`（红灯：缺少 migrations 目录 -> 绿灯：1 passed）
- `make db-migrate`（成功执行到 head，创建 `data/ai-post.db`）
- `make lint && make test`（最终通过：35 passed）

### Completion Notes List

- 实现 `Source`、`RawContent`、`ContentEvent` 三个核心模型与枚举，表名/字段命名符合复数 snake_case 约束
- `ContentEvent` 的数据库列名保留 `metadata`，通过 ORM 属性 `event_metadata` 映射以规避 SQLAlchemy 保留属性冲突
- 新增 `src/db/session.py`，通过 `get_settings()` 读取 `database_url` 创建 `engine` 与 `SessionLocal`（未使用 `os.getenv()`）
- 新增 Alembic 配置与首个迁移，`env.py` 在线/离线模式均启用 `render_as_batch=True`（SQLite 兼容）
- 初始迁移创建 `sources` / `raw_contents` / `content_events` 及索引：`ix_raw_contents_url`、`ix_raw_contents_status`、`ix_content_events_entity_type_entity_id`
- 完成迁移与模型回归测试：新增模型契约测试和 Alembic 升级 smoke test；全量回归 `35 passed`

### Code Review Fixes (2026-03-04)

- [H1] `session.py` 消除模块级副作用 — engine/SessionLocal 改为 `lru_cache` 懒加载，import 不再触发 settings 解析
- [H2] `alembic.ini` 补充 `sqlalchemy.url =` 占位行，使 ini 文件结构完整
- [H3] 模型 `default=dict` 改为 `insert_default=dict`，显式表达可调用默认值语义
- [M1] 新增 `tests/test_db_crud_integration.py`：ORM 完整往返、FK 约束、枚举写入/读取、`__repr__` 验证（7 tests）
- [M2] 三个模型补充 `__repr__`，调试友好
- [M3] `env.py` URL 覆盖逻辑添加优先级注释
- [M4] 删除无效 `test_timestamp_fields_are_datetime_compatible`，替换为 `test_get_db_session_yields_and_closes`
- 全量回归通过：42 passed，ruff lint/format 0 errors

### File List

- _bmad-output/implementation-artifacts/1-2-data-models-and-db-migration.md
- _bmad-output/implementation-artifacts/sprint-status.yaml
- alembic.ini
- src/db/session.py
- src/db/models/__init__.py
- src/db/models/base.py
- src/db/models/source.py
- src/db/models/raw_content.py
- src/db/models/content_event.py
- src/db/migrations/__init__.py
- src/db/migrations/env.py
- src/db/migrations/versions/__init__.py
- src/db/migrations/versions/202603040001_init_core_tables.py
- tests/test_db_models_and_session.py
- tests/test_db_migration.py
- tests/test_db_crud_integration.py
