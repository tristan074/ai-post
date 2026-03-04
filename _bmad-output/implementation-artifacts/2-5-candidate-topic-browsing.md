# Story 2.5: 候选话题列表浏览与分类覆盖

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 浏览候选话题列表（含共识评分、中文摘要、推荐翻译源），并可以修改系统的热/温分类，
so that 我能快速决定今天发什么并纠正分类错误。

## Acceptance Criteria

1. **Given** 话题已评分、生成摘要并完成热/温分类（status=classified），**When** 执行查看候选列表命令，**Then** 列表按 consensus_score 降序排列。
2. 每条显示：排名、话题标题（取关联 raw_content 中最具代表性的标题）、共识评分、source_count、中文摘要（截断）、分类(hot/warm)、推荐翻译源（content_text 最长的 raw_content 对应的 Source 名称）。
3. Tristan 可以将 hot 改为 warm 或反之，修改后持久化到数据库。
4. 分类覆盖写入 ContentEvent（metadata 记录 `manual_override=true` 和原始分类值）。
5. 支持按分类过滤（`--filter hot|warm`）和限制数量（`--top-n`）。

## Tasks / Subtasks

- [x] Task 1: 实现候选列表浏览功能 (AC: #1, #2, #5)
  - [x] 1.1 新建 `src/pipeline/browser.py`，提供函数入口 `browse_candidates(session: Session | None = None, classification: str | None = None, top_n: int | None = None) -> list[CandidateItem]`
  - [x] 1.2 新建 `CandidateItem` dataclass（rank, topic_id, title, consensus_score, source_count, summary_zh, classification, recommended_source）
  - [x] 1.3 查询逻辑：`Topic.status == classified`，可选按 `classification` 过滤，按 `consensus_score DESC` 排序
  - [x] 1.4 话题标题选取：从 `topic.raw_contents` 中选择 `content_text` 最长的那条 RawContent 的 `title` 作为代表标题
  - [x] 1.5 推荐翻译源选取：从 `topic.raw_contents` 中找 `content_text` 最长的 RawContent，取其关联 `Source.name` 作为推荐翻译源
  - [x] 1.6 summary_zh 截断至 100 字
  - [x] 1.7 支持 `top_n` 参数限制返回数量
- [x] Task 2: 实现分类覆盖（人工修改 hot↔warm）功能 (AC: #3, #4)
  - [x] 2.1 在 `browser.py` 提供 `override_classification(session: Session | None = None, topic_id: int = ..., new_classification: str = ...) -> bool`
  - [x] 2.2 校验 `new_classification` 必须为 "hot" 或 "warm"
  - [x] 2.3 校验 topic 存在且 `status == classified`（不允许对非 classified 的 topic 覆盖分类）
  - [x] 2.4 更新 `Topic.classification` 为新值
  - [x] 2.5 写入 ContentEvent：entity_type=topic, from_status=classified, to_status=classified, metadata 含 `manual_override=true`、`old_classification`、`new_classification`、`consensus_score`
  - [x] 2.6 注意：分类覆盖不改变 `Topic.status`（仍保持 classified），只改变 `classification` 字段
- [x] Task 3: CLI 入口 (AC: #1-#5)
  - [x] 3.1 在 `browser.py` 提供 CLI 入口 `main()`（argparse）
  - [x] 3.2 支持 `--filter [hot|warm]` 按分类过滤
  - [x] 3.3 支持 `--top-n N` 限制显示数量
  - [x] 3.4 支持 `--override TOPIC_ID hot|warm` 修改分类
  - [x] 3.5 列表模式：格式化表格输出（排名、标题、评分、源数、分类、推荐翻译源、摘要截断）
  - [x] 3.6 在 `src/pipeline/__init__.py` 导出 `CandidateItem` 和 `browse_candidates`
  - [x] 3.7 在 `src/pipeline/__main__.py` 新增 `browse` 子命令
  - [x] 3.8 在 `Makefile` 新增 `browse` 命令
- [x] Task 4: 测试 (AC: #1-#5)
  - [x] 4.1 新建 `tests/test_browser.py`
  - [x] 4.2 测试：browse_candidates 返回按 consensus_score 降序排列的候选列表
  - [x] 4.3 测试：每条 CandidateItem 包含正确的 title、score、source_count、classification、summary_zh（截断）、recommended_source
  - [x] 4.4 测试：classification 过滤——只返回指定分类的 Topic
  - [x] 4.5 测试：top_n 参数限制返回数量
  - [x] 4.6 测试：override_classification 成功将 hot→warm 和 warm→hot
  - [x] 4.7 测试：override_classification 写入 ContentEvent 含 manual_override=true
  - [x] 4.8 测试：override_classification 对不存在的 topic_id 返回 False
  - [x] 4.9 测试：override_classification 对非 classified 状态的 topic 返回 False
  - [x] 4.10 测试：override_classification 传入非法 classification 值（如 "unknown"）返回 False
  - [x] 4.11 测试：无 classified 话题时返回空列表不报错
  - [x] 4.12 测试：推荐翻译源逻辑——选择 content_text 最长的 raw_content 对应的 source name

## Dev Notes

### Developer Context

- 这是 Epic 2 的最后一个故事（Story 2.5），也是整个"智能选题与内容分流"Epic 的收尾。
- Story 2.4 已完成：`classifier.py` 将 scored 状态的 Topic 分为 hot/warm 并更新 status 为 classified。
- **注意：Story 2.4 已有 `list_classified_topics()` 函数**——但它是一个简单的查询工具，返回 dict 列表，不含"推荐翻译源"和"代表标题"。本 Story 需要更丰富的浏览功能，**新建 `browser.py` 而非扩展 `classifier.py`**，保持模块单一职责。
- **文件命名选择 `browser.py` 而非 `selector.py`**：`selector.py` 在架构中属于 `platforms/wechat/selector.py`（选题后进入翻译管道），与本 Story 的"浏览+分类覆盖"功能不同。`browser.py` 对应"候选列表浏览"功能。
- **状态转换链：** `scored` → `classified`（Story 2.4）→ 本 Story 在 classified 状态上操作（浏览 + 覆盖分类）→ `selected`（Epic 4 Story 4.1 选取发布）
- **本 Story 不改变 Topic.status**——浏览和分类覆盖都在 `classified` 状态上操作，不推进状态机。
- **不涉及 LLM 调用**：纯数据库查询 + 更新。
- **不涉及 Alembic 迁移**：不新增表或字段。

### Technical Requirements

- **推荐翻译源逻辑：** 从 `topic.raw_contents`（已通过 `selectin` lazy loading 加载）中找 `content_text` 最长的 RawContent，再通过 `raw_content.source`（relationship）获取 `Source.name`。这需要加载 Source 关系——RawContent 模型已有 `source = relationship("Source")` 定义。
- **代表标题：** 同上，取 content_text 最长的 RawContent 的 title。逻辑：longest_rc = max(topic.raw_contents, key=lambda rc: len(rc.content_text or ""))。
- **own_session 模式**：沿用 pipeline 全系列的模式（scoring.py / summarizer.py / classifier.py）。
- **ContentEvent 写入格式（分类覆盖）：**
  ```python
  ContentEvent(
      entity_type="topic",
      entity_id=topic.id,
      from_status="classified",
      to_status="classified",  # status 不变，只改 classification
      event_metadata={
          "manual_override": True,
          "old_classification": old_classification.value,
          "new_classification": new_classification,
          "consensus_score": topic.consensus_score,
      },
  )
  ```
- 必须使用 SQLAlchemy 2.0 风格（`select()`），禁止旧式 `query()`。
- 配置从 `settings` 读取，禁止 `os.getenv()`。
- 日志统一 `loguru`，禁止 `print`。
- 函数签名必须有参数和返回值 type hints。

### Architecture Compliance

- **文件落位：** `src/pipeline/browser.py`（pipeline 阶段 2-3 的共享功能，浏览候选列表属于选题前的辅助工具）。
- **与 `platforms/wechat/selector.py` 的区别：** `selector.py` 是选题动作（将 Topic.status 从 classified → selected），属于平台层。`browser.py` 是浏览+人工覆盖分类，属于 pipeline 层的辅助功能。
- **数据流：** `[pipeline/classifier.py] → topics (classified) → [pipeline/browser.py] 浏览/覆盖分类 → topics (classified, classification 可能被覆盖) → [platforms/wechat/selector.py] 选题`
- **与后续 Story 的衔接：**
  - **4.1（选取发布内容）** 依赖 classified 状态的 Topic，Tristan 在浏览列表后选取要发布的话题，Status 从 classified → selected。
  - **3.1（Material 数据模型与翻译）** 依赖 selected 状态的 Topic 及其关联的 RawContent 进行翻译。推荐翻译源的 RawContent 即为翻译的首选输入。
- **模块边界：** pipeline 模块通过数据库传递数据，各步骤可独立运行和重跑。

### Library / Framework Requirements

- 继续沿用现有栈：`sqlalchemy`、`loguru`、`pytest`。
- 不引入额外依赖。不调用 LLM。
- 测试使用内存 SQLite。

### File Structure Requirements

**新建文件：**

- `src/pipeline/browser.py` — 候选列表浏览与分类覆盖模块
- `tests/test_browser.py` — 浏览测试

**修改文件：**

- `src/pipeline/__init__.py` — 导出 `CandidateItem` 和 `browse_candidates`
- `src/pipeline/__main__.py` — 新增 `browse` 子命令
- `Makefile` — 新增 `browse` 命令

### Testing Requirements

- 覆盖用例最小集合：
  1. browse_candidates 返回按 consensus_score 降序排列的候选列表
  2. 每条 CandidateItem 含正确的 title、score、source_count、classification、summary_zh（截断 100 字）、recommended_source
  3. classification 过滤正确
  4. top_n 限制数量正确
  5. override_classification 成功覆盖 hot→warm 和 warm→hot
  6. override_classification 写入 ContentEvent 含 `manual_override=true`、`old_classification`、`new_classification`
  7. override 不存在的 topic_id 返回 False
  8. override 非 classified 状态的 topic 返回 False
  9. override 传入非法 classification 值返回 False
  10. 无 classified 话题时返回空列表不报错
  11. 推荐翻译源选取 content_text 最长的 raw_content 对应的 source name
- 使用内存 SQLite 测试数据库
- 不涉及 LLM mock（本 Story 无 LLM 调用）
- 测试需构造 Topic + RawContent + Source 的关联数据

### Previous Story Intelligence

- 来自 `2-4-hot-warm-classification` 的可迁移经验：
  - **own_session 模式**：已验证 4 次（scoring → summarizer → classifier → browser）。
  - **`list_classified_topics()` 已存在于 `classifier.py`**——本 Story 的 `browse_candidates` 是增强版本，增加了 title、recommended_source 字段和 dataclass 返回类型。不应修改 `classifier.py` 中的 `list_classified_topics()`，保持它作为简单查询工具。
  - **ContentEvent 写入模式**：分类覆盖的 ContentEvent 模式特殊——from_status 和 to_status 都是 classified（status 不变），通过 metadata 记录覆盖信息。
  - **argparse CLI 模式**：`main()` + loguru 汇总日志。
  - **Code Review 修复经验**：Story 2.4 补了 `--list choices` 校验——本 Story 的 `--override` 也需要对 classification 值做 choices 校验。
  - **Topic.raw_contents 关系**：`lazy="selectin"` 已配置，不需要额外 join 即可访问关联的 RawContent。
  - **RawContent.source 关系**：已定义 `source = relationship("Source")`，但非 `selectin`——访问时可能触发 lazy load。在测试中需确保 Source 数据存在。如果遇到性能问题可考虑 joinedload，但 MVP 阶段数量少，lazy load 可接受。
- 全量 252 个测试通过，新增测试需确保不破坏现有测试。

### Git Intelligence Summary

- 最近提交：`2-4-hot-warm-classification` → 本 Story 是自然延续。
- pipeline 模块文件：`dedup.py`、`clustering.py`、`scoring.py`、`summarizer.py`、`classifier.py`、`__init__.py`、`__main__.py`。`browser.py` 尚不存在。
- 实现策略：保持"模块单一职责 + CLI 可独立执行 + 测试覆盖"的迭代方式。

### Latest Tech Information

- 本 Story 不涉及外部 API 或新库——纯数据库查询+更新。无需技术调研。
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

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 2 Story 2.5]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 1 Pipeline Architecture — 阶段3: 分类/分流后的浏览确认]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure — pipeline/ 层负责共享的初筛+分类]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Data Flow — pipeline/classifier.py → platforms/wechat/selector.py 之间的衔接]
- [Source: `_bmad-output/planning-artifacts/prd.md` # FR7 热/温自动分类 + 人工覆盖, FR17 浏览候选内容列表]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `src/db/models/topic.py` — Topic 模型含 classification, status, raw_contents(selectin)]
- [Source: `src/db/models/raw_content.py` — RawContent 模型含 source_id, title, content_text, source=relationship("Source")]
- [Source: `src/db/models/source.py` — Source 模型含 name, source_type]
- [Source: `src/db/models/content_event.py` — ContentEvent 模型含 event_metadata(JSON)]
- [Source: `src/pipeline/classifier.py` — list_classified_topics() 简单查询工具参考；分类覆盖 ContentEvent 模式参考]
- [Source: `_bmad-output/implementation-artifacts/2-4-hot-warm-classification.md` — 前序 Story 经验]

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus-high (Cursor)

### Debug Log References

无调试问题——一次性通过。

### Completion Notes List

- ✅ Task 1: `browse_candidates()` 实现完成——查询 classified 状态 Topic，按 consensus_score DESC 排序，支持 classification 过滤和 top_n 限制。标题和推荐翻译源从 content_text 最长的 RawContent 提取。summary_zh 截断 100 字。
- ✅ Task 2: `override_classification()` 实现完成——校验 topic 存在且 classified 状态、new_classification 合法性。更新 classification 字段并写入 ContentEvent（manual_override=true, from/to=classified）。
- ✅ Task 3: CLI 入口完成——`main()` argparse 支持 `--filter`、`--top-n`、`--override`。`__init__.py` 导出 CandidateItem/browse_candidates。`__main__.py` 新增 browse 子命令。Makefile 新增 browse 命令。
- ✅ Task 4: 19 个测试全部通过，覆盖所有 12 个 story 要求的测试用例（部分拆分为多个测试方法）。
- ✅ 全量回归 267 测试通过，零回归。
- ✅ ruff lint 检查通过。
- ✅ Code Review 修复：`browse_candidates()` 增加 `classification` 非法值保护与 `top_n <= 0` 保护，CLI `--top-n` 改为正整数校验；补充 4 个负向测试；全量回归更新为 271 通过。

### Change Log

- 2026-03-04: Story 2.5 实现完成——候选话题列表浏览与分类覆盖功能
- 2026-03-04: Code Review 修复完成——边界校验与负向测试补齐

### File List

**新建文件：**
- `src/pipeline/browser.py`
- `tests/test_browser.py`

**修改文件：**
- `src/pipeline/__init__.py`
- `src/pipeline/__main__.py`
- `Makefile`
- `src/pipeline/browser.py`
- `_bmad-output/implementation-artifacts/2-5-candidate-topic-browsing.md`
- `_bmad-output/implementation-artifacts/sprint-status.yaml`

## Senior Developer Review (AI)

### Review Date

2026-03-04

### Outcome

Approve

### Summary

- 修复 1 个 High + 2 个 Medium 问题，无剩余 High/Medium。
- 覆盖新增边界测试：非法分类、`top_n=0`、`top_n<0`、CLI 非法 `--top-n`。
- 全量测试通过：271 passed。

### Action Items

- [x] [High] 为 `top_n` 增加正整数校验（函数与 CLI）
- [x] [Medium] 为 `classification` 增加非法值保护（函数入口）
- [x] [Medium] 增补负向测试覆盖边界输入
