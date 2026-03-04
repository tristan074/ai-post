# Story 3.1: Material 数据模型与多步骤翻译润色

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 对选定话题的原始内容执行多步骤 AI 翻译润色，
so that 得到高质量中文译文作为公众号素材。

## Acceptance Criteria

1. **Given** 一个已选定的 Topic（`status=selected`）及其关联的最佳 RawContent，**When** 执行翻译命令，**Then** 创建 `materials` 表（本 Story 含 Alembic 迁移），字段包含：`id, topic_id(FK->topics), platform(wechat/douyin), content_translated, seo_titles(JSON), images(JSON), ai_density_score, personal_comment, wave_number, status(draft/reviewed/approved/needs_polish/published), created_at, updated_at`。
2. 翻译通过多步骤 LLM 调用完成（`call_type=translate`）：第一步直译 -> 第二步意译润色 -> 第三步中文风格优化。
3. 每一步 LLM 调用自动记录到 `llm_usages` 表（含 token/cost/duration）。
4. 翻译成品写入 `Material`（`platform=wechat`, `status=draft`）。
5. 成品自动标注原文来源（作者/媒体名 + 原文链接）。
6. 任一步 provider 失败时按现有 fallback chain 自动切换（MiniMax -> OpenAI -> Claude），全部失败时返回可诊断错误，不产生脏数据。

## Tasks / Subtasks

- [x] Task 1: 新增 Material 模型与导出 (AC: #1)
  - [x] 1.1 新建 `src/db/models/material.py`，定义 `Material`、`MaterialPlatform`、`MaterialStatus`（`StrEnum`）。
  - [x] 1.2 `platform` 使用 `SqlEnum(..., native_enum=False)`，值至少覆盖 `wechat`、`douyin`。
  - [x] 1.3 `status` 使用 `SqlEnum(..., native_enum=False)`，值覆盖 `draft/reviewed/approved/needs_polish/published`。
  - [x] 1.4 `topic_id` 建立到 `topics.id` 的外键；为 `status`、`platform` 建索引（查询和后续发布流会频繁过滤）。
  - [x] 1.5 在 `src/db/models/__init__.py` 导出新模型与枚举，保证 Alembic metadata 可见。

- [x] Task 2: Alembic 迁移创建 materials 表 (AC: #1)
  - [x] 2.1 新增迁移文件 `src/db/migrations/versions/*_add_materials_table.py`。
  - [x] 2.2 按现有迁移模式创建表、索引与枚举约束（SQLite 兼容，沿用 `render_as_batch=True`）。
  - [x] 2.3 确保 upgrade/downgrade 对称可执行。
  - [x] 2.4 运行 `make db-migrate` 验证迁移链完整。

- [x] Task 3: 建立公众号预处理模块骨架 (AC: #2, #4, #5, #6)
  - [x] 3.1 新建目录 `src/platforms/wechat/`，新增 `__init__.py` 与 `preprocessor.py`。
  - [x] 3.2 在 `preprocessor.py` 提供函数入口：
    - [x] `translate_topic_to_material(session: Session | None = None, topic_id: int = ..., raw_content_id: int | None = None) -> Material | None`
    - [x] `translate_selected_topics(session: Session | None = None, limit: int | None = None) -> TranslateBatchResult`
  - [x] 3.3 查询条件严格限定 `Topic.status == selected`；如果传入 `topic_id` 需校验存在和状态合法。
  - [x] 3.4 “最佳 RawContent”选择策略：优先传入 `raw_content_id`，否则从 `topic.raw_contents` 中选择 `content_text` 最长者（保持与已有浏览器逻辑一致，避免重复策略）。
  - [x] 3.5 生成三步 prompt（直译/润色/中文风格优化），每一步调用 `get_llm().complete(..., call_type="translate", content_ref=...)`。
  - [x] 3.6 最终输出写入 `Material.content_translated`，并写入来源标注段（作者 + 媒体名/Source + URL）。
  - [x] 3.7 创建 `Material` 时固定 `platform=wechat`、`status=draft`、`wave_number=1`（默认首波，后续 Story 5.5 再扩展波次逻辑）。
  - [x] 3.8 本 Story 不生成 SEO 标题、不做 AI 浓度检测，相关字段允许空值（由 Story 3.3/3.4 完成）。

- [x] Task 4: 事件与状态一致性 (AC: #4, #6)
  - [x] 4.1 成功创建 Material 后写入 `ContentEvent`：`entity_type="material"`, `from_status=null`, `to_status="draft"`，metadata 含 `topic_id`、`raw_content_id`、`provider_chain_used`。
  - [x] 4.2 当 Topic 进入翻译处理中，可选更新 `Topic.status: selected -> processing`；若采用此策略，必须写入对应 `ContentEvent` 并在代码注释中说明状态语义。
  - [x] 4.3 失败路径不应创建半成品 Material；事务回滚后返回失败统计和错误详情。

- [x] Task 5: CLI 入口与 Makefile 命令 (AC: #2, #4)
  - [x] 5.1 为 `preprocessor.py` 增加 argparse CLI：支持 `--topic-id`、`--raw-content-id`、`--limit`。
  - [x] 5.2 新建 `src/platforms/__init__.py`、`src/platforms/__main__.py`（或在 `wechat/preprocessor.py` 直接支持 `python -m` 运行），确保“函数入口 + CLI 入口”规则满足。
  - [x] 5.3 在 `Makefile` 增加 `translate-wechat` 命令（调用 `python -m src.platforms.wechat.preprocessor`）。

- [x] Task 6: 测试与回归 (AC: #1-#6)
  - [x] 6.1 新建 `tests/test_material_model.py`：验证枚举、默认值、外键和 JSON 字段可读写。
  - [x] 6.2 新建 `tests/test_wechat_preprocessor.py`：覆盖三步翻译成功流、fallback 流、全 provider 失败流。
  - [x] 6.3 用 MockProvider 驱动三步翻译，不调用真实 API；断言 `llm_usages` 有 3 条 `call_type=translate` 记录。
  - [x] 6.4 断言 Material 创建后 `platform=wechat`、`status=draft`、`content_translated` 非空、来源标注存在。
  - [x] 6.5 断言对非 `selected` 的 Topic 不会创建 Material。
  - [x] 6.6 断言失败路径无脏数据（Material/ContentEvent 条数不增加）。

## Dev Notes

### Developer Context

- 这是 Epic 3 的首个故事，目标是打通“选题 -> 翻译素材”第一段，不要提前实现 Story 3.2/3.3/3.4 的功能。
- 现状中 `src/platforms/` 尚未落地；本 Story 需要先创建 `platforms/wechat` 基础结构。
- `llm` 抽象层与 fallback 已在 Story 1.3 完成并被 pipeline 使用，禁止绕过 `get_llm()` 直连 provider。
- 数据链路衔接：`Topic(selected)` -> `Material(draft)`；后续故事再在 Material 上追加图片、标题、浓度检测。

### Technical Requirements

- 严格使用 SQLAlchemy 2.0 `select()` 风格与现有 own_session 模式（参考 `src/pipeline/summarizer.py`、`src/pipeline/clustering.py`）。
- 保持事务边界清晰：同一 Topic 的三步翻译与 Material 入库应为单事务成功/失败。
- `content_ref` 建议格式统一，如：`translate:topic:{topic_id}:step:{1|2|3}`，便于成本追踪与审计。
- 来源标注最小内容：作者（缺失时可用 `Unknown`）+ 源名称 + 原文 URL；作为译文尾注写入 `content_translated`。
- Fallback 行为由 `LLMService.complete()` 管理；业务层只负责捕获并记录失败上下文，不重复实现 fallback。

### Architecture Compliance

- 文件落位遵循架构文档：
  - `src/db/models/material.py`
  - `src/platforms/wechat/preprocessor.py`
  - 迁移位于 `src/db/migrations/versions/`
- 模块边界：`platforms/wechat` 只能依赖 `db`、`llm`、`config`，不直接依赖 `sources` 抓取实现。
- 不引入新第三方依赖，沿用 `sqlalchemy`、`alembic`、`loguru`、`pytest`、`httpx`、`pydantic-settings`。

### Library / Framework Requirements

- Python: `>=3.12,<3.13`
- SQLAlchemy: 2.0.x（当前生态稳定，保持 2.0 API 用法）
- Alembic: 1.18.x（SQLite 迁移继续使用 `render_as_batch=True`）
- pydantic-settings: 2.x（与 Pydantic v2 兼容）
- httpx: 0.28.x（后续涉及网络抓取/发布时保持超时配置一致）

### File Structure Requirements

**新增文件：**

- `src/db/models/material.py`
- `src/platforms/__init__.py`
- `src/platforms/wechat/__init__.py`
- `src/platforms/wechat/preprocessor.py`
- `src/db/migrations/versions/*_add_materials_table.py`
- `tests/test_material_model.py`
- `tests/test_wechat_preprocessor.py`

**修改文件：**

- `src/db/models/__init__.py`
- `Makefile`
- （如采用分发 CLI）`src/platforms/__main__.py`

### Testing Requirements

- 单测优先，全部基于 SQLite 内存库 + MockProvider。
- 覆盖三步翻译中任一步失败的回滚语义。
- 覆盖 `call_type=translate` 的 usage 写入数量与 `content_ref` 格式。
- 覆盖来源标注拼装逻辑（作者缺失、source 缺失字段的降级处理）。

### Previous Story Intelligence

- 无（Epic 3 首个故事，无同 Epic 前置故事）。

### Git Intelligence Summary

- 当前实现主线已完成 `sources` 与 `pipeline`，`platforms` 目录尚空；本 Story 需补足平台层第一块能力并保持风格与 pipeline 一致。

### Latest Tech Information

- SQLAlchemy 2.0 持续维护中，建议坚持 2.0 typed ORM 写法，避免混用 legacy API。
- Alembic 最新稳定线已对 SQLite batch migration 方案成熟，当前项目配置已正确启用 `render_as_batch=True`，无需另行绕过迁移。
- pydantic-settings 2.x 与 Pydantic v2 兼容良好，当前配置方式可延续。
- httpx 仍建议显式 timeout（尽管本 Story 核心不依赖外部 HTTP 调用）。

### Project Context Reference

- 遵守 `_bmad-output/project-context.md` 关键规则：
  - type hints 完整
  - 禁止 `os.getenv()`，统一 settings
  - 禁止 `requests`，统一 `httpx`
  - 禁止 `print`，统一 `loguru`
  - schema 变更必须走 Alembic
  - 每个 tool 同时支持函数入口与 CLI 入口

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 3 Story 3.1]
- [Source: `_bmad-output/planning-artifacts/prd.md` # FR9, FR10, FR11, NFR5, NFR15]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 2 Data Architecture (Material), Decision 3 LLM Abstraction Layer, Decision 4 Module Structure]
- [Source: `_bmad-output/project-context.md` # Python/Framework/Critical Rules]
- [Source: `src/llm/provider.py` # fallback + usage recording contract]
- [Source: `src/db/models/topic.py` # Topic status/classification and relation]
- [Source: `src/db/models/raw_content.py` # RawContent fields used for translation input and source attribution]
- [Source: `src/db/models/content_event.py` # event audit pattern]
- [Source: `src/pipeline/summarizer.py` and `src/pipeline/clustering.py` # own_session + select() + CLI pattern]

## Dev Agent Record

### Agent Model Used

Codex GPT-5.3

### Debug Log References

- N/A（story creation phase）

### Implementation Plan

- Task 1: Material ORM 模型（MaterialPlatform/MaterialStatus StrEnum + Material SQLAlchemy model），在 `__init__.py` 统一导出。
- Task 2: Alembic 迁移 `202603040004_add_materials_table.py`，upgrade/downgrade 对称。
- Task 3: `src/platforms/wechat/preprocessor.py` — 三步翻译（直译/润色/中文风格优化），own_session 模式，来源标注拼装。
- Task 4: ContentEvent 审计（entity_type=material），失败路径事务回滚保证无脏数据。Topic.status 不更新中间态（单事务内完成，processing 态无必要）。
- Task 5: CLI argparse + `__main__.py` + Makefile `translate-wechat` 命令。
- Task 6: 24 个测试（8 model + 16 preprocessor），覆盖成功流、拒绝流、失败流、批量流。

### Completion Notes List

- Story context generated with architecture alignment, anti-reinvention guardrails, and explicit scope boundaries.
- Sprint status updated for Epic 3 kickoff and Story 3.1 readiness.
- 全部 6 个 Task 实现完成，24 个新测试通过，295 个全套回归测试通过。
- 4.2 决策更新：采用 processing 中间态，Topic 在翻译启动时从 selected 迁移到 processing，并记录状态事件。
- Lint/format 检查通过（ruff check + ruff format）。
- Code Review 修复后更新：采用 processing 中间态并补充 Topic 事件；批量翻译逐条提交保障外部 session 无脏数据；新增可诊断翻译错误。

### File List

- `src/db/models/material.py` (新增)
- `src/db/models/__init__.py` (修改 — 导出 Material/MaterialPlatform/MaterialStatus)
- `src/db/migrations/versions/202603040004_add_materials_table.py` (新增)
- `src/platforms/__init__.py` (新增)
- `src/platforms/__main__.py` (新增)
- `src/platforms/wechat/__init__.py` (新增)
- `src/platforms/wechat/preprocessor.py` (新增)
- `tests/test_material_model.py` (新增 — 8 tests)
- `tests/test_wechat_preprocessor.py` (新增 — 16 tests)
- `Makefile` (修改 — 新增 translate-wechat)
- `_bmad-output/implementation-artifacts/3-1-material-model-and-translation.md` (修改)
- `_bmad-output/implementation-artifacts/sprint-status.yaml` (修改)

### Change Log

- 2026-03-04: Story 3.1 实现完成 — Material 模型、Alembic 迁移、三步翻译预处理、ContentEvent 审计、CLI/Makefile、24 个测试。
- 2026-03-04: Code Review 修复完成 — 补齐 Topic processing 状态事件、增强翻译失败可诊断信息、修复外部 session 回滚脏数据风险并补全测试。

### Story Completion Status

- Story status: `done`
- Sprint tracking updated: `development_status["3-1-material-model-and-translation"] = "done"`
- All 6 tasks complete, 295 tests passing, 0 regressions.

## Senior Developer Review (AI)

- Review Date: 2026-03-04
- Reviewer: Amelia
- Outcome: **Approve**

### Findings Resolved

- ✅ [HIGH] Task 4.2 claim mismatch：已实现 `Topic.status selected -> processing`，并写入对应 `ContentEvent`。
- ✅ [HIGH] 外部 session 失败脏数据风险：异常路径统一 `session.rollback()`，批量翻译逐条成功提交。
- ✅ [MEDIUM] 失败可诊断性不足：新增 `TranslationPipelineError`，错误包含 `topic_id/raw_content_id/step/providers`。
- ✅ [MEDIUM] 失败详情覆盖不足：批量错误聚合包含可诊断错误信息，测试已覆盖。

### Validation Evidence

- `uv run pytest tests/test_wechat_preprocessor.py -q` → 16 passed
- `uv run ruff check src/platforms/wechat/preprocessor.py tests/test_wechat_preprocessor.py` → All checks passed
- `uv run pytest tests/ -q` → 295 passed

