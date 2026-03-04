# Story 2.1: Topic 数据模型与话题聚类

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统将去重后的内容按话题自动聚类，识别同一事件的多源报道，
so that 我看到的是“话题”而不是一堆零散的文章链接。

## Acceptance Criteria

1. **Given** `raw_contents` 表中有去重后（status=fetched，非 deduplicated）的内容，**When** 执行聚类命令，**Then** `topics` 表被创建（本 Story 含 Alembic 迁移：id, consensus_score, source_count, heat_signals(JSON), classification, summary_zh, status(枚举: scored/classified/selected/processing/completed), created_at, updated_at）。
2. `topic_raw_content` 中间表被创建（topic_id, raw_content_id）。
3. 通过 LLM 调用（`call_type=cluster`）将语义相近的内容归入同一话题。
4. 同一事件的 3+ 源报道被归入同一 Topic，关联记录写入中间表。
5. 聚类后 `raw_content.status` 更新为 `clustered`，并写入 `content_events`。
6. `Topic.source_count` 记录该话题被多少个独立源报道。

## Tasks / Subtasks

- [x] Task 1: 建立 Topic 领域数据模型与迁移 (AC: #1, #2, #6)
  - [x] 1.1 新建 `src/db/models/topic.py`，定义 `TopicStatus` 与 `TopicClassification` 枚举
  - [x] 1.2 在同文件定义 `Topic` 模型与 `topic_raw_content` 中间表（多对多）
  - [x] 1.3 为 `Topic` 增加索引（建议：`status`、`consensus_score`）
  - [x] 1.4 创建 Alembic migration：新增 `topics` 与 `topic_raw_content`
  - [x] 1.5 更新 `src/db/models/__init__.py` 导出 `Topic` 与中间表符号
- [x] Task 2: 实现聚类核心模块与 CLI 入口 (AC: #3, #4)
  - [x] 2.1 新建 `src/pipeline/clustering.py`，提供函数入口 `cluster_raw_contents(session: Session | None = None, min_cluster_size: int = 2, source_ids: list[int] | None = None) -> ClusterResult`
  - [x] 2.2 在同文件提供 CLI 入口（`python -m src.pipeline.clustering`）
  - [x] 2.3 新建 `ClusterResult` dataclass（候选数、聚类数、更新数、事件数、异常数）
  - [x] 2.4 仅处理 `RawContent.status == fetched` 的记录，跳过 `deduplicated/clustered`
- [x] Task 3: LLM 聚类调用与提示词策略 (AC: #3, #4)
  - [x] 3.1 通过 `get_llm().complete(..., call_type="cluster", content_ref=...)` 调用统一 LLM 入口
  - [x] 3.2 输入最小字段集（id/title/content_text/source_id/published_at）并限制单批大小
  - [x] 3.3 约束模型输出为可解析结构（JSON schema 或严格格式）
  - [x] 3.4 对无效输出做降级策略：记录错误并保守处理，不阻塞整批流程
- [x] Task 4: 状态与事件双轨更新 (AC: #4, #5, #6)
  - [x] 4.1 对被纳入话题的原始内容更新 `status=clustered`
  - [x] 4.2 为每条状态变化写入 `ContentEvent(entity_type="raw_content", from_status="fetched", to_status="clustered")`
  - [x] 4.3 在 `event_metadata` 写入 `topic_id`、`reason=cluster_assigned`、`cluster_batch_id`
- [x] Task 5: Topic 统计与一致性约束 (AC: #4, #6)
  - [x] 5.1 `Topic.source_count` 按“去重后的独立 `source_id` 数”计算
  - [x] 5.2 同一 `raw_content_id` 不可重复绑定到同一 `topic_id`
  - [x] 5.3 聚类完成后输出摘要日志（候选数、成簇数、未成簇数、异常数）
- [x] Task 6: 配置与命令集成
  - [x] 6.1 在 `src/config/settings.py` 增加聚类参数（如 `cluster_batch_size`, `cluster_min_confidence`）
  - [x] 6.2 在 `.env.example` 添加对应配置模板
  - [x] 6.3 在 `Makefile` 新增 `cluster` 命令：`uv run python -m src.pipeline.clustering`
  - [x] 6.4 更新 `src/pipeline/__init__.py` 导出聚类入口
- [x] Task 7: 测试与回归保护 (AC: #1-#6)
  - [x] 7.1 新建 `tests/test_clustering.py`，覆盖模型创建、中间表写入、状态更新、事件写入
  - [x] 7.2 使用 `MockProvider` 模拟聚类返回，验证 `call_type=cluster` 记录到 `llm_usages`
  - [x] 7.3 验证“3+ 源同事件”被聚为同一 Topic，且 `source_count==3`
  - [x] 7.4 验证幂等执行：重复运行不产生重复关联和错误状态回退

## Dev Notes

### Developer Context

- 这是 Epic 2 的首个故事，直接承接 Epic 1 的 `1-7-cross-source-dedup` 已完成成果。
- 当前代码基线尚未包含 `Topic` 模型和 `clustering` 模块；`src/pipeline/` 目前仅有 `dedup.py`。
- 现有可复用能力：
  - 数据层：`RawContent`、`ContentEvent`、`LLMUsage` 已可直接复用。
  - LLM 层：`src/llm/provider.py` 已内建 fallback + cost + usage 记录。
  - 管道模式：`dedup.py` 已形成“函数入口 + CLI + dataclass 结果 + 结构化日志”的实现模板。

### Technical Requirements

- 必须使用 SQLAlchemy 2.0 风格（`select()`）读取候选数据，禁止旧式 `query()`。
- LLM 调用统一走 `get_llm()`，并显式标记 `call_type="cluster"`，确保成本与调用链可追踪。
- 仅处理 `status=fetched` 的数据，避免重复处理已去重或已聚类内容。
- 聚类输入建议按 batch 处理，防止 token 爆炸；批次边界需稳定可复现（固定排序）。
- 聚类输出必须可机器解析（严格 JSON 结构）；解析失败时不得静默吞错。
- 状态迁移必须双写：实体状态字段 + `ContentEvent` 历史事件。

### Architecture Compliance

- 文件落位必须遵循架构边界：
  - `src/db/models/topic.py`（数据模型）
  - `src/pipeline/clustering.py`（共享 pipeline 步骤）
- 不应把聚类逻辑放进 `sources/` 或平台模块（`platforms/`），避免职责污染。
- 与后续 Story 2.2/2.3 的衔接要求：
  - 2.2 依赖 `topics` 与 `source_count`。
  - 2.3 依赖 `Topic` 作为摘要目标实体。

### Library / Framework Requirements

- 继续沿用现有栈：`sqlalchemy`、`alembic`、`loguru`、`pytest`。
- LLM 相关仅使用项目内抽象层，不引入 LangChain 等额外编排框架。
- Migration 保持 Alembic + SQLite 兼容（沿用 `render_as_batch=True` 环境约束）。

### File Structure Requirements

**新建文件：**

- `src/db/models/topic.py`
- `src/pipeline/clustering.py`
- `tests/test_clustering.py`
- `src/db/migrations/versions/<new_revision>_add_topics_and_topic_raw_content.py`

**修改文件：**

- `src/db/models/__init__.py`（导出 Topic）
- `src/pipeline/__init__.py`（导出聚类入口）
- `src/pipeline/__main__.py`（可选：统一子命令入口）
- `src/config/settings.py`（聚类配置）
- `.env.example`（聚类配置模板）
- `Makefile`（新增 cluster 命令）

### Testing Requirements

- 覆盖用例最小集合：
  1. migration 后 `topics/topic_raw_content` 可创建并可读写
  2. cluster 成功后写入 Topic 与中间表关系
  3. 对应 `raw_contents` 状态从 `fetched` 变更为 `clustered`
  4. `content_events` 写入完整（from/to + metadata）
  5. `source_count` 基于独立 source 计数正确
  6. 重复执行幂等，不重复插入关系
  7. `llm_usages` 中出现 `call_type=cluster` 记录

### Previous Story Intelligence

- 来自 `1-7-cross-source-dedup` 的可迁移经验：
  - **稳定排序优先**：去重中按 `(fetched_at, id)` 稳定顺序处理，聚类也应沿用，确保结果可复现。
  - **own_session 模式**：支持外部注入 session；内部创建 session 时自行 commit/close。
  - **结构化元数据**：事件 metadata 明确 `reason` 和关联实体 id，便于后续追溯。
  - **先筛后算**：先筛选 `status=fetched` 再进入核心算法，减少无效计算与误处理。

### Git Intelligence Summary

- 最近提交序列显示了清晰节奏：数据抓取 → 去重 → 进入选题智能阶段。
- 最近 5 条提交：
  - `feat: 1-7-cross-source-dedup`
  - `feat: 1-6-hn-api-fetcher.`
  - `1-5-rss-unified-fetcher.`
  - `1-4-source-yaml-config-management.`
  - `1-3-llm-abstraction-layer`
- 推断的实现策略：优先保持“模块单一职责 + CLI 可独立执行 + 测试先行”的迭代方式。

### Latest Tech Information

- SQLAlchemy 最新稳定版本为 `2.0.48`（2026-03），并包含连接参数并发共享问题修复；建议继续锁定 2.0 主线而非提前跳 2.1 beta。
- Alembic 最新稳定版本在 `1.18.x`（2026），已改进 autogenerate 相关回归问题；建议使用 1.18 主线并保留 migration 审核。
- `pydantic-settings` 当前稳定版本 `2.13.1`（2026-02），兼容 Python 3.10+；与本项目 Python 3.12 兼容。

### Project Context Reference

- 遵守 `_bmad-output/project-context.md` 关键规则：
  - type hints 必须完整
  - HTTP 用 `httpx`（本 Story 非核心）
  - 配置从 `settings` 读取，禁止 `os.getenv()`
  - 日志统一 `loguru`
  - schema 变更必须走 Alembic migration

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 2 Story 2.1]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 2 Data Architecture]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `src/db/models/raw_content.py`]
- [Source: `src/db/models/content_event.py`]
- [Source: `src/llm/provider.py`]
- [Source: `_bmad-output/implementation-artifacts/1-7-cross-source-dedup.md`]
- [Source: [SQLAlchemy Blog](https://www.sqlalchemy.org/blog/2026/03/02/sqlalchemy-2.0.48-released/)]
- [Source: [Alembic Releases](https://github.com/sqlalchemy/alembic/releases)]
- [Source: [pydantic-settings on PyPI](https://pypi.org/project/pydantic-settings/)]

### Story Completion Status

- Story 文档状态：`ready-for-dev`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Codex (GPT-5.3)

### Debug Log References

- 聚类流程建议复用 `dedup.py` 的会话管理与日志模式，减少实现分歧
- 聚类输出解析必须具备 schema 校验与错误回退策略，防止“模型格式漂移”导致批次失败
- 实现采用稳定排序 `(fetched_at, id)` + batch 处理，保障输入顺序可复现
- 外部 session 模式下显式 `flush()`，确保同事务内可观测状态与中间表写入

### Completion Notes List

- 已基于 Epic/PRD/Architecture/Project Context 生成 Story 2.1 完整开发上下文
- 已补充前序 Story（1.7）经验迁移、Git 演进信号与当前技术版本提示
- 已给出 AC 映射任务拆解（7 个 Task，覆盖数据模型、聚类、状态事件、配置、测试）
- 已实现 Topic 数据模型、聚类 pipeline、LLM cluster 调用、状态/事件双写、配置与命令集成
- 已新增聚类专项测试并通过全量回归：`uv run pytest tests/ -v`（197 passed）
- Code Review 修复 7 项（3 High + 4 Medium）：解析安全、token 截断、子命令入口、冗余约束移除、CASCADE 级联、跨 batch 限制文档、CLI 测试补全
- 修复后全量回归通过：199 passed

### File List

- `src/db/models/topic.py` (新增)
- `src/db/models/__init__.py` (更新导出)
- `src/db/migrations/versions/202603040003_add_topics_and_topic_raw_content.py` (新增)
- `src/pipeline/clustering.py` (新增)
- `src/pipeline/__init__.py` (更新导出)
- `src/pipeline/__main__.py` (改为 subcommand dispatcher: dedup|cluster)
- `src/config/settings.py` (新增聚类配置)
- `.env.example` (新增聚类环境变量模板)
- `Makefile` (新增 `cluster` 命令)
- `tests/test_clustering.py` (新增)
- `tests/test_db_models_and_session.py` (补 Topic 断言)
- `tests/test_db_migration.py` (补 topics 迁移断言)
- `tests/test_settings.py` (补聚类配置断言)
- `tests/test_project_structure.py` (补 .env 聚类键断言)
- `_bmad-output/implementation-artifacts/2-1-topic-model-and-clustering.md` (任务勾选、记录更新、状态更新)
- `_bmad-output/implementation-artifacts/sprint-status.yaml` (状态 ready-for-dev -> in-progress)

## Change Log

- 2026-03-04: 完成 Story 2.1 实现与测试，新增 Topic/聚类能力并通过全量回归。
- 2026-03-04: Code Review 修复 7 项 issues（H1-H3, M1-M4），全量回归 199 passed，状态 → done。
