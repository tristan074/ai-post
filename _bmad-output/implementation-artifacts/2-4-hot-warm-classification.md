# Story 2.4: 热/温自动分类与分流

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统基于共识评分自动将话题分为热内容和温内容，
so that 当天必发的热点和高价值留存的深度内容自动分开。

## Acceptance Criteria

1. **Given** `topics` 表中有评分并生成摘要的话题（status=scored），**When** 执行分类命令，**Then** 高共识评分 + 时效性强的话题自动标记为 `hot`（Topic.classification = hot）。
2. 深度长文、评分中等的话题标记为 `warm`（Topic.classification = warm）。
3. 分类阈值可在 settings 中配置（`hot_score_threshold`、`warm_score_threshold` 已存在）。
4. Topic.status 更新为 `classified`，写入 ContentEvent（from_status=scored, to_status=classified）。
5. 热内容池和温内容池可分别独立查询（按 classification 字段过滤）。
6. 已分类的 Topic（status=classified）默认跳过，支持 `--force` 参数强制重新分类。

## Tasks / Subtasks

- [x] Task 1: 实现分类核心模块 (AC: #1, #2, #3, #4)
  - [x] 1.1 新建 `src/pipeline/classifier.py`，提供函数入口 `classify_topics(session: Session | None = None, force: bool = False) -> ClassifyResult`
  - [x] 1.2 新建 `ClassifyResult` dataclass（classified_count, hot_count, warm_count, skipped_count, error_count, errors 列表）
  - [x] 1.3 分类逻辑：基于 `consensus_score` 与配置阈值比较
    - `consensus_score >= hot_score_threshold` → classification = hot
    - `warm_score_threshold <= consensus_score < hot_score_threshold` → classification = warm
    - `consensus_score < warm_score_threshold` → classification = warm（低分话题也归为 warm，保留供后续取用）
  - [x] 1.4 时效性增强：如果 Topic 关联的 raw_content 的 `published_at` 在 24 小时内，且 `consensus_score >= warm_score_threshold`，提升分类优先级（在 warm 阈值以上的时效性内容倾向 hot）
  - [x] 1.5 筛选条件：`Topic.status == scored`；force=False 时跳过已有 `status == classified` 的 Topic
  - [x] 1.6 分类后更新 `Topic.classification` 和 `Topic.status = classified`
  - [x] 1.7 写入 ContentEvent（entity_type=topic, from_status=scored, to_status=classified, metadata 含 classification 值和 consensus_score）
- [x] Task 2: 查询工具——热/温内容池独立查询 (AC: #5)
  - [x] 2.1 在 `classifier.py` 中提供 `list_classified_topics(session, classification: str | None = None) -> list[dict]` 工具函数
  - [x] 2.2 返回 dict 列表，含 topic_id, classification, consensus_score, source_count, summary_zh（截断至 80 字）, status
  - [x] 2.3 支持 classification 过滤（hot/warm/None=全部），按 consensus_score 降序
- [x] Task 3: CLI 入口与配置集成 (AC: #1-#6)
  - [x] 3.1 在 `classifier.py` 提供 CLI 入口 `main()`（argparse，支持 `--force` 和 `--list [hot|warm]` 参数）
  - [x] 3.2 `--list` 模式调用 `list_classified_topics` 并格式化输出
  - [x] 3.3 settings.py 中 `hot_score_threshold` 和 `warm_score_threshold` 已存在（0.7 / 0.3），无需新增
  - [x] 3.4 在 `src/pipeline/__init__.py` 导出 `ClassifyResult` 和 `classify_topics`
  - [x] 3.5 在 `src/pipeline/__main__.py` 新增 `classify` 子命令
  - [x] 3.6 在 `Makefile` 新增 `classify` 命令
  - [x] 3.7 .env.example 中 `HOT_SCORE_THRESHOLD` 和 `WARM_SCORE_THRESHOLD` 已存在，无需新增
- [x] Task 4: 测试 (AC: #1-#6)
  - [x] 4.1 新建 `tests/test_classifier.py`
  - [x] 4.2 测试：高分 Topic 分类为 hot（consensus_score >= hot_score_threshold）
  - [x] 4.3 测试：中分 Topic 分类为 warm（warm_score_threshold <= score < hot_score_threshold）
  - [x] 4.4 测试：低分 Topic 也归为 warm（score < warm_score_threshold）
  - [x] 4.5 测试：分类后 status 变为 classified，ContentEvent 正确写入
  - [x] 4.6 测试：默认跳过已 classified 的 Topic（skipped_count 正确）
  - [x] 4.7 测试：force=True 时重新分类已 classified 的 Topic
  - [x] 4.8 测试：list_classified_topics 按 classification 过滤正确
  - [x] 4.9 测试：单个 Topic 分类失败不影响其他 Topic
  - [x] 4.10 测试：无 scored 话题时返回空结果不报错

## Dev Notes

### Developer Context

- 这是 Epic 2 的第四个故事，直接承接 `2-3-chinese-summary-generation` 的成果。
- Story 2.3 已完成：`summarizer.py` 为 scored 状态的 Topic 生成了 `summary_zh`。摘要生成不改变 Topic.status——仍然是 `scored`。
- **状态转换链：** `scored`（来自 2.2 评分）→ `classified`（本 Story）→ `selected`（Story 2.5 选题）→ `processing` → `completed`
- 本 Story 是管道中从 `scored` 到 `classified` 的状态转换点。
- `TopicClassification` 枚举已存在：`unknown`（默认值）、`hot`、`warm`。
- `TopicStatus` 枚举已存在：`scored`、`classified`、`selected`、`processing`、`completed`。
- settings 中 `hot_score_threshold`（0.7）和 `warm_score_threshold`（0.3）已配置——不需要新增配置项。
- .env.example 中 `HOT_SCORE_THRESHOLD` 和 `WARM_SCORE_THRESHOLD` 已配置。
- **无需 Alembic 迁移**：Topic 模型的 classification 和 status 字段及枚举值均已存在。
- **不涉及 LLM 调用**：分类基于规则（阈值比较），不调用 LLM。

### Technical Requirements

- **分类算法（规则驱动）：** 纯阈值比较 + 时效性增强，不调用 LLM。
  - 主逻辑：`consensus_score >= hot_score_threshold` → hot，否则 → warm
  - 时效性增强：通过 `raw_content.published_at` 判断 24h 内的时效性内容，若 score 在 warm 阈值以上可适度提升为 hot
  - 低于 `warm_score_threshold` 的也归 warm（不丢弃任何话题，保留供温内容库）
- **own_session 模式**：支持外部注入 session；内部创建 session 时自行 commit/close。沿用 `scoring.py` / `summarizer.py` 的模式。
- **幂等执行**：默认跳过已 classified 的 Topic；`force=True` 时允许重新分类。
- **ContentEvent 写入**：与 scoring.py 一致的模式——检查是否已有 classified 事件，避免重复写入。
- 必须使用 SQLAlchemy 2.0 风格（`select()`），禁止旧式 `query()`。
- 配置从 `settings` 读取，禁止 `os.getenv()`。
- 日志统一 `loguru`，禁止 `print`。
- 函数签名必须有参数和返回值 type hints。

### Architecture Compliance

- **文件落位：** `src/pipeline/classifier.py`（架构文档 Decision 4 明确 `pipeline/classifier.py` 位置）。
- **数据流：** `[pipeline/scoring.py] → topics (scored) → [pipeline/summarizer.py] → topics.summary_zh → [pipeline/classifier.py] → topics.classification + topics.status=classified`
- **与后续 Story 的衔接：**
  - **2.5（候选列表浏览与分类覆盖）** 依赖 classified 状态的 Topic，展示 classification(hot/warm)，支持人工覆盖 hot↔warm。
  - **4.4（温内容库管理）** 依赖 classification=warm 的 Topic 进行温内容库查询和取用。
- **模块边界：** pipeline 模块通过数据库传递数据，各步骤可独立运行和重跑。

### Library / Framework Requirements

- 继续沿用现有栈：`sqlalchemy`、`loguru`、`pytest`。
- 不引入额外依赖。不调用 LLM。
- 测试使用内存 SQLite。

### File Structure Requirements

**新建文件：**

- `src/pipeline/classifier.py` — 热/温分类核心模块
- `tests/test_classifier.py` — 分类测试

**修改文件：**

- `src/pipeline/__init__.py` — 导出 `ClassifyResult` 和 `classify_topics`
- `src/pipeline/__main__.py` — 新增 `classify` 子命令
- `Makefile` — 新增 `classify` 命令

### Testing Requirements

- 覆盖用例最小集合：
  1. 高分 Topic（>= hot_score_threshold）分类为 hot
  2. 中分 Topic（warm_score_threshold <= score < hot_score_threshold）分类为 warm
  3. 低分 Topic（< warm_score_threshold）也分类为 warm（不丢弃）
  4. 分类后 `Topic.status == classified` 且 `Topic.classification` 正确
  5. ContentEvent 正确写入（entity_type=topic, from_status=scored, to_status=classified, metadata 含 classification）
  6. 默认跳过已 classified 的 Topic（`skipped_count` 正确累计）
  7. `force=True` 时重新分类已 classified 的 Topic
  8. `list_classified_topics(classification="hot")` 和 `list_classified_topics(classification="warm")` 各自返回正确结果
  9. 单个 Topic 分类异常不阻断全流程（error_count 正确）
  10. 无 scored 话题时返回空结果不报错
- 使用内存 SQLite 测试数据库
- 不涉及 LLM mock（本 Story 无 LLM 调用）

### Previous Story Intelligence

- 来自 `2-3-chinese-summary-generation` 的可迁移经验：
  - **own_session 模式**：支持外部注入 session；内部创建 session 时自行 commit/close。直接复用。
  - **dataclass 结果类型**：`SummarizeResult` 模式已验证，`ClassifyResult` 沿用。
  - **先筛后算**：先筛选目标状态的记录，再进入核心处理。
  - **幂等 skip 逻辑**：先全量查 scored，业务层计 skip，再处理。（Story 2.3 Code Review 修复过此逻辑）
  - **argparse CLI 模式**：`main()` + loguru 汇总日志。
  - **ContentEvent 幂等写入**：参考 `scoring.py` 的 `existing_scored_events` 模式——提前查询已有事件，避免重复写入。
- 来自 `scoring.py` 的 ContentEvent 写入模式：
  ```python
  existing_classified_events = {
      event.entity_id
      for event in session.execute(
          select(ContentEvent).where(
              ContentEvent.entity_type == "topic",
              ContentEvent.to_status == "classified",
              ContentEvent.entity_id.in_(topic_ids),
          )
      ).scalars().all()
  }
  # ... 分类后检查 topic.id not in existing_classified_events 再写入
  ```

### Git Intelligence Summary

- 最近提交：`2-3-chinese-summary-generation` → 本 Story 是自然延续。
- 代码库有 229 个测试通过，新增测试需确保不破坏现有测试。
- pipeline 模块文件：`dedup.py`、`clustering.py`、`scoring.py`、`summarizer.py`、`__init__.py`、`__main__.py`。`classifier.py` 尚不存在。
- 实现策略：保持"模块单一职责 + CLI 可独立执行 + 测试覆盖"的迭代方式。

### Latest Tech Information

- 本 Story 不涉及外部 API 或新库——纯规则驱动分类。无需技术调研。
- 所有依赖已在代码库中：SQLAlchemy 2.0、loguru、pytest。

### Project Context Reference

- 遵守 `_bmad-output/project-context.md` 关键规则：
  - type hints 必须完整
  - 配置从 `settings` 读取，禁止 `os.getenv()`
  - 日志统一 `loguru`
  - SQLAlchemy 2.0 `select()` 风格
  - 新建文件放在 `src/` 下对应模块目录
  - 每个 tool 同时支持函数调用和 CLI 调用

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 2 Story 2.4]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 1 Pipeline Architecture — 阶段3: 分类（热/温分流）]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure — pipeline/classifier.py]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Data Flow — pipeline/classifier.py 更新 topics.classification]
- [Source: `_bmad-output/planning-artifacts/prd.md` # FR7 热/温自动分类 + 人工覆盖, FR8 时效性分流至不同内容池]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `src/db/models/topic.py` — Topic 模型含 classification(TopicClassification 枚举), status(TopicStatus 枚举)]
- [Source: `src/config/settings.py` — hot_score_threshold=0.7, warm_score_threshold=0.3]
- [Source: `src/pipeline/scoring.py` — own_session + ContentEvent 写入模式参考]
- [Source: `src/pipeline/summarizer.py` — 幂等 skip 逻辑参考]
- [Source: `_bmad-output/implementation-artifacts/2-3-chinese-summary-generation.md` — 前序 Story 经验]

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus-high (Cursor)

### Debug Log References

无调试问题。

### Completion Notes List

- ✅ 实现 `classify_topics()` 核心分类函数：基于 consensus_score 阈值比较 + 24h 时效性增强
- ✅ 分类逻辑：score >= 0.7 → hot；0.3 <= score < 0.7 且 24h 内发布 → hot（时效性提升）；其余 → warm
- ✅ 低于 warm_score_threshold 的话题也归为 warm，不丢弃任何话题
- ✅ own_session 模式沿用 scoring.py / summarizer.py 的模式
- ✅ ContentEvent 幂等写入：先查询已有 classified 事件，避免重复
- ✅ `list_classified_topics()` 查询工具：支持 hot/warm/全部过滤，consensus_score 降序，summary_zh 截断 80 字
- ✅ CLI 入口：`--force` 强制重分类，`--list [hot|warm]` 列出已分类话题
- ✅ `__init__.py` 导出 ClassifyResult 和 classify_topics
- ✅ `__main__.py` 新增 classify 子命令
- ✅ Makefile 新增 classify 命令
- ✅ Code Review 修复：`--list` 增加 choices 校验（all/hot/warm），避免非法值崩溃
- ✅ Code Review 修复：仅处理已生成 `summary_zh` 的 scored 话题，未摘要话题按 skip 统计
- ✅ Code Review 修复：force=False 时可统计已 classified 跳过数量
- ✅ Code Review 修复：补全“单个 Topic 失败不阻断其他 Topic”测试与 CLI 非法参数测试
- ✅ 23 个分类测试全部通过（含 review 修复新增用例）
- ✅ 全量 252 个测试通过，无 regression

### Change Log

- 2026-03-04: Story 2.4 实现完成——热/温自动分类与分流
- 2026-03-04: Senior Code Review 修复完成——AC 前置约束、CLI 参数校验、错误隔离测试补齐

### File List

**新建文件：**
- `src/pipeline/classifier.py`
- `tests/test_classifier.py`

**修改文件：**
- `src/pipeline/__init__.py`
- `src/pipeline/__main__.py`
- `Makefile`
- `_bmad-output/implementation-artifacts/sprint-status.yaml`
- `_bmad-output/implementation-artifacts/2-4-hot-warm-classification.md`

## Senior Developer Review (AI)

### Review Date

2026-03-04

### Reviewer

Amelia (AI)

### Outcome

Approve

### Summary

- 初审发现 2 High + 3 Medium 问题，均已修复并复测通过。
- 重点修复项：CLI 非法参数崩溃、Task 4.9 测试声明与验证不一致、skip 统计语义缺失、AC #1 前置约束缺失、File List 文档不完整。
- 回归结果：`tests/test_classifier.py` 23/23 通过，`tests/` 全量 252/252 通过。

### Action Items

- [x] [High] `--list` 参数增加合法值校验，避免非法输入导致异常退出
- [x] [High] 补充单个 Topic 失败不阻断其他 Topic 的真实测试覆盖
- [x] [Medium] 对已 classified Topic 进行显式 skip 计数
- [x] [Medium] 仅对已生成 summary 的 scored Topic 进行分类
- [x] [Medium] Story File List 补齐 story 文件自身变更
