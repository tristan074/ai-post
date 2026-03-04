# Story 2.2: 多源共识评分与排名

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统基于多源交叉覆盖度和热度信号对话题进行共识评分和排名，
so that 我能快速看到今天最重要的 Top 5 AI 话题。

## Acceptance Criteria

1. **Given** `topics` 表中有聚类后的话题（含关联的 raw_contents），**When** 执行评分命令，**Then** 每个话题的 `consensus_score` 基于以下信号加权计算：源覆盖数量（3+ 源高权重）、Techmeme 头条位置、HN points、Newsletter 选入次数。
2. `heat_signals`(JSON) 记录各项信号的具体数值（如 `{"source_count": 4, "techmeme_position": true, "hn_points": 350, "newsletter_count": 2, "trigger_source": false, "source_type_diversity": 3}`）。
3. 被 3+ 源提及的话题评分显著高于仅 1 源提及的话题。
4. `Topic.status` 更新为 `scored`，写入 `ContentEvent`（from_status 为当前状态，to_status=scored）。
5. 输出按 `consensus_score` 降序排列的 Top 5 候选话题（含评分、source_count、关联源名称列表）。

## Tasks / Subtasks

- [x] Task 1: 实现评分核心模块 (AC: #1, #2, #3)
  - [x] 1.1 新建 `src/pipeline/scoring.py`，提供函数入口 `score_topics(session: Session | None = None) -> ScoreResult`
  - [x] 1.2 新建 `ScoreResult` dataclass（scored_count, skipped_count, top5 列表, error_count, errors 列表）
  - [x] 1.3 实现多信号加权评分算法：
    - 源覆盖数量权重（source_count: 1源=1.0, 2源=2.5, 3+源=5.0 指数递增）
    - Techmeme 来源加分（discovery 层 Techmeme 源出现 → +3.0）
    - HN points 加分（从 `raw_metadata.points` 提取，归一化后 ×2.0 权重）
    - Newsletter 选入次数（discovery 层 newsletter 类源命中数 × 1.5）
    - Trigger 源加分（来自 trigger 类型源 → +4.0，表示官方重大发布）
    - Source type diversity 加分（覆盖的 source_type 种类数 × 1.0）
  - [x] 1.4 评分结果写入 `Topic.consensus_score` 和 `Topic.heat_signals`(JSON)
- [x] Task 2: 状态与事件双轨更新 (AC: #4)
  - [x] 2.1 评分后更新 `Topic.status = scored`
  - [x] 2.2 写入 `ContentEvent(entity_type="topic", from_status=<当前>, to_status="scored")`
  - [x] 2.3 在 `event_metadata` 写入 `consensus_score` 值和 `reason=consensus_scored`
- [x] Task 3: Top 5 输出与日志 (AC: #5)
  - [x] 3.1 按 `consensus_score` 降序排列，输出 Top 5 候选话题
  - [x] 3.2 每条输出包含：排名、关联 raw_content 标题（截断）、consensus_score、source_count、关联源名称列表
  - [x] 3.3 使用 loguru 输出结构化摘要日志（评分总数、跳过数、Top 5 概要）
- [x] Task 4: CLI 入口与配置集成 (AC: #1-#5)
  - [x] 4.1 在 `scoring.py` 提供 CLI 入口 `main()`（argparse，支持 `--top-n` 参数，默认 5）
  - [x] 4.2 在 `src/config/settings.py` 新增评分权重配置项（`scoring_source_weight_*`, `scoring_hn_weight`, `scoring_newsletter_weight`, `scoring_trigger_weight`, `scoring_diversity_weight`）
  - [x] 4.3 在 `.env.example` 添加评分配置模板
  - [x] 4.4 在 `src/pipeline/__init__.py` 导出 `ScoreResult` 和 `score_topics`
  - [x] 4.5 在 `src/pipeline/__main__.py` 新增 `score` 子命令
  - [x] 4.6 在 `Makefile` 新增 `score` 命令
- [x] Task 5: 测试与回归保护 (AC: #1-#5)
  - [x] 5.1 新建 `tests/test_scoring.py`
  - [x] 5.2 测试用例：3+ 源话题评分 > 1 源话题评分（AC #3 核心验证）
  - [x] 5.3 测试用例：heat_signals JSON 包含所有信号字段
  - [x] 5.4 测试用例：评分后 Topic.status == scored 且 ContentEvent 写入正确
  - [x] 5.5 测试用例：Top N 输出按 consensus_score 降序排列
  - [x] 5.6 测试用例：幂等执行——重复运行不产生重复事件
  - [x] 5.7 测试用例：无候选话题时返回空结果不报错

## Dev Notes

### Developer Context

- 这是 Epic 2 的第二个故事，直接承接 `2-1-topic-model-and-clustering` 的成果。
- Story 2.1 已完成：`Topic` 模型（含 `consensus_score`, `source_count`, `heat_signals`, `status`, `classification` 字段）、`topic_raw_content` 中间表、`clustering.py` 聚类模块。
- 聚类后 Topic 的初始状态：`consensus_score=0.0`, `source_count` 已由聚类模块计算, `heat_signals={}`, `status=scored`（聚类时默认值）。
- **重要：** 聚类模块创建 Topic 时 `status` 默认为 `scored`（TopicStatus 枚举的默认值）。评分模块需要处理这一点——可以按"已有 Topic 但 heat_signals 为空"来判断是否需要评分，或者考虑在聚类后将 status 设为一个更合适的初始值。建议评分模块直接处理所有 `heat_signals` 为空字典的 Topic。
- 当前 `src/pipeline/` 目录包含：`dedup.py`、`clustering.py`、`__init__.py`、`__main__.py`。`scoring.py` 尚不存在。
- 可复用的实现模式来自 `clustering.py`：
  - `@dataclass` 结果类型
  - 可选 `session` 参数（外部注入或内部创建）
  - `argparse` CLI 入口
  - `loguru` 结构化日志
  - 双轨状态更新（实体字段 + ContentEvent）

### Technical Requirements

- 必须使用 SQLAlchemy 2.0 风格（`select()`），禁止旧式 `query()`。
- 评分算法为纯计算逻辑，**不调用 LLM**——所有信号从数据库现有数据中提取。
- 需要 JOIN 查询：`Topic` → `topic_raw_content` → `RawContent` → `Source`，提取每个话题关联的源信息。
- `raw_metadata` 是 JSON 字段，HN 抓取器存储 `{"points": N, "num_comments": N}`，需安全提取（key 可能不存在）。
- Source 模型的 `source_type` 枚举值：`discovery`, `content`, `trigger`, `community`, `deep`。
- Source 模型的 `name` 字段可用于识别特定源（如 "Techmeme", "Hacker News"）。
- Source 模型的 `priority` 字段（0-10）可作为辅助权重信号。
- 状态迁移必须双写：实体 status 字段 + ContentEvent 历史事件。
- 配置从 `settings` 读取，禁止 `os.getenv()`。
- 日志统一 `loguru`，禁止 `print`。

### Architecture Compliance

- 文件落位：`src/pipeline/scoring.py`（共享 pipeline 步骤）。
- 不应把评分逻辑放进 `sources/` 或 `platforms/`。
- 与后续 Story 的衔接：
  - **2.3（中文摘要生成）** 依赖评分后的 Topic（status=scored），为 Top 候选生成摘要。
  - **2.4（热/温分类）** 依赖 `consensus_score` 进行阈值分类。
  - **2.5（候选列表浏览）** 依赖评分排名和 heat_signals 展示。
- 数据流：`[pipeline/clustering.py] → topics 表 → [pipeline/scoring.py] → 更新 topics.consensus_score + heat_signals`

### Library / Framework Requirements

- 继续沿用现有栈：`sqlalchemy`、`alembic`（本 Story 无需新迁移）、`loguru`、`pytest`。
- 不引入额外依赖——评分算法为纯 Python 数学计算。
- 无需 LLM 调用，不依赖 `src/llm/`。

### File Structure Requirements

**新建文件：**

- `src/pipeline/scoring.py` — 评分核心模块
- `tests/test_scoring.py` — 评分测试

**修改文件：**

- `src/pipeline/__init__.py` — 导出 `ScoreResult` 和 `score_topics`
- `src/pipeline/__main__.py` — 新增 `score` 子命令
- `src/config/settings.py` — 新增评分权重配置项
- `.env.example` — 新增评分配置模板
- `Makefile` — 新增 `score` 命令

### Testing Requirements

- 覆盖用例最小集合：
  1. 3+ 源话题评分显著高于 1 源话题（AC #3 核心验证）
  2. `heat_signals` JSON 包含所有预期字段（source_count, techmeme_position, hn_points, newsletter_count, trigger_source, source_type_diversity）
  3. 评分后 `Topic.status == scored` 且 `ContentEvent` 写入正确
  4. Top N 输出按 `consensus_score` 降序排列
  5. 幂等执行：重复运行更新评分但不产生重复事件
  6. 无候选话题时返回空结果不报错
  7. HN points 缺失时（raw_metadata 无 points 字段）安全降级为 0
- 使用内存 SQLite 测试数据库
- 无需 MockProvider（本 Story 不调用 LLM）

### Previous Story Intelligence

- 来自 `2-1-topic-model-and-clustering` 的可迁移经验：
  - **own_session 模式**：支持外部注入 session；内部创建 session 时自行 commit/close。复用同一模式。
  - **结构化元数据**：事件 metadata 明确 `reason` 和关联实体 id，便于后续追溯。
  - **先筛后算**：先筛选目标状态的记录再进入核心算法。
  - **dataclass 结果**：`ClusterResult` 模式已验证，`ScoreResult` 沿用。
  - **CLI 模式**：`argparse` + `main()` + loguru 汇总日志。
  - **Code Review 经验**：Story 2.1 Code Review 发现 7 项问题（解析安全、token 截断等），本 Story 应注意：JSON 字段安全提取、边界条件处理、CLI 测试覆盖。

### Git Intelligence Summary

- 最近提交序列：`2-1-topic-model-and-clustering` → 本 Story 是自然延续。
- 代码库已有 199 个测试通过，新增测试需确保不破坏现有测试。
- 实现策略：保持"模块单一职责 + CLI 可独立执行 + 测试先行"的迭代方式。

### Scoring Algorithm Design Reference

**评分公式设计（建议）：**

```
consensus_score = (
    source_count_score        # 源覆盖数量得分
    + techmeme_bonus          # Techmeme 来源加分
    + hn_points_score         # HN points 归一化得分
    + newsletter_score        # Newsletter 选入加分
    + trigger_bonus           # Trigger 源（官方博客）加分
    + diversity_score         # Source type 多样性加分
)
```

**各信号提取方式：**

| 信号 | 数据来源 | 提取方式 |
|------|---------|---------|
| source_count | `Topic.source_count`（聚类已计算） | 直接读取 |
| techmeme_position | `Source.name == "Techmeme"` | JOIN 查询关联源名称 |
| hn_points | `RawContent.raw_metadata["points"]` | JSON 安全提取，HN 源的 raw_metadata |
| newsletter_count | discovery 层 newsletter 类源 | 统计关联源中 source_type=discovery 且 name 含 newsletter 特征的数量 |
| trigger_source | `Source.source_type == "trigger"` | 检查关联源中是否有 trigger 类型 |
| source_type_diversity | 关联源的 `source_type` 去重数 | COUNT DISTINCT source_type |

**Newsletter 类源识别（当前 Tier 1）：**
- TLDR AI（discovery）
- The Rundown AI（discovery）
- Ben's Bites（discovery）

**权重配置建议（可通过 settings 调整）：**
- `scoring_source_weight_single`: 1.0（1 源）
- `scoring_source_weight_double`: 2.5（2 源）
- `scoring_source_weight_multi`: 5.0（3+ 源）
- `scoring_hn_weight`: 2.0
- `scoring_hn_max_points`: 500（归一化上限）
- `scoring_newsletter_weight`: 1.5
- `scoring_techmeme_weight`: 3.0
- `scoring_trigger_weight`: 4.0
- `scoring_diversity_weight`: 1.0

### Project Context Reference

- 遵守 `_bmad-output/project-context.md` 关键规则：
  - type hints 必须完整
  - 配置从 `settings` 读取，禁止 `os.getenv()`
  - 日志统一 `loguru`
  - SQLAlchemy 2.0 `select()` 风格
  - 新建文件放在 `src/` 下对应模块目录

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 2 Story 2.2]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 2 Data Architecture]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure — pipeline/scoring.py]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Data Flow — pipeline/scoring.py 更新 topics.consensus_score]
- [Source: `_bmad-output/planning-artifacts/prd.md` # FR6 多源共识评分排名]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `src/db/models/topic.py` — Topic 模型含 consensus_score, source_count, heat_signals, status]
- [Source: `src/db/models/raw_content.py` — RawContent.raw_metadata JSON 字段]
- [Source: `src/db/models/source.py` — Source.source_type 枚举, Source.name, Source.priority]
- [Source: `src/pipeline/clustering.py` — 实现模式参考]
- [Source: `src/sources/feeds_config.yaml` — 12 个 Tier 1 源配置]
- [Source: `_bmad-output/implementation-artifacts/2-1-topic-model-and-clustering.md` — 前序 Story 经验]

### Story Completion Status

- Story 文档状态：`ready-for-dev`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus (Cursor)

### Debug Log References

无异常。全部 214 测试通过（含 15 个新增评分测试），零回归。

### Completion Notes List

- ✅ Task 1: 实现 `src/pipeline/scoring.py`，包含 `score_topics()` 入口和 `ScoreResult` dataclass。多信号加权评分算法覆盖 6 个信号维度（source_count、techmeme、hn_points、newsletter、trigger、diversity）。评分结果写入 `Topic.consensus_score` 和 `Topic.heat_signals` JSON。
- ✅ Task 2: 双轨状态更新——评分后 `Topic.status = scored`，同时写入 `ContentEvent(entity_type="topic", to_status="scored")`，`event_metadata` 含 `consensus_score` 和 `reason=consensus_scored`。
- ✅ Task 3: Top N 输出按 `consensus_score` 降序排列，每条含排名、标题（截断60字符）、评分、source_count、关联源名称。loguru 结构化日志输出评分汇总和 Top N 明细。
- ✅ Task 4: CLI 入口 `main()` 支持 `--top-n` 参数。`settings.py` 新增 9 个评分权重配置项。`.env.example` 新增评分配置模板。`__init__.py` 导出 `ScoreResult` 和 `score_topics`。`__main__.py` 新增 `score` 子命令。`Makefile` 新增 `score` 命令。
- ✅ Task 5: 16 个测试用例全部通过，覆盖：3+ 源 vs 1 源评分差异、heat_signals 字段完整性、HN points 提取与缺失降级、Techmeme/Trigger/Newsletter 加分、状态+事件双写、Top N 降序、幂等执行（重复执行不重复事件）、空输入、CLI 参数。
- 代码审查修复：评分模块改为每次运行重算 Topic 分数（不再只处理 `heat_signals == {}`）；`ContentEvent(topic→scored)` 仅首次写入，避免重复事件；Top N 改为基于本次评分快照；Newsletter 识别支持关键词匹配（不仅精确名称）。
- 遵循 clustering.py 的 own_session 模式、dataclass 结果类型、argparse CLI 入口。

### Change Log

- 2026-03-04: Story 2.2 实现完成 — 多源共识评分模块，15 个测试，全部 214 测试通过
- 2026-03-04: Code Review 修复完成 — 修复 3 High + 2 Medium 问题，新增 1 个测试，全部 215 测试通过

### File List

**新建文件：**
- `src/pipeline/scoring.py`
- `tests/test_scoring.py`

**修改文件：**
- `src/config/settings.py`
- `src/pipeline/__init__.py`
- `src/pipeline/__main__.py`
- `.env.example`
- `Makefile`
- `_bmad-output/implementation-artifacts/sprint-status.yaml`

## Senior Developer Review (AI)

### Review Date

2026-03-04

### Reviewer

Amelia (Developer Agent)

### Outcome

Approve

### Findings Summary

- High: 3（已修复）
- Medium: 2（已修复）
- Low: 0

### Fixed Items

- [x] [High] `score_topics()` 支持重复执行重算，不再只处理 `heat_signals == {}` 话题
- [x] [High] Top N 输出改为本次评分快照，避免混入历史无关结果
- [x] [High] Newsletter 识别支持关键词匹配（不是仅固定名单）
- [x] [Medium] `src/pipeline/__main__.py` 改为 `if __name__ == "__main__": main()`，消除 import 副作用
- [x] [Medium] Story File List 补充 `sprint-status.yaml` 变更记录
