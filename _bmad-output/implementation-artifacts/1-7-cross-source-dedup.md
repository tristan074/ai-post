# Story 1.7: 跨源去重

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统自动对抓取的内容进行跨源去重，
so that 同一事件被多个源报道时候选池中不会重复出现。

## Acceptance Criteria

1. **Given** `raw_contents` 表中有来自多个源的内容，部分内容报道同一事件，**When** 执行去重命令，**Then** 通过 URL 精确匹配识别完全重复的条目。
2. 通过标题相似度检测（阈值可配置）识别内容高度重复的条目。
3. 重复条目的 `status` 更新为 `deduplicated`，保留最早抓取的一条作为主条目。
4. 同一事件被 3 个源报道时，去重后候选池中仅保留 1 条主条目。
5. 状态变更写入 `content_events` 表（`from_status=fetched`, `to_status=deduplicated`）。
6. 去重结果通过 `loguru` 记录摘要日志（去重前数量、去重后数量、移除数量）。

## Tasks / Subtasks

- [x] Task 1: 实现跨源去重核心模块与 CLI 入口 (AC: #1, #2, #6)
  - [x] 1.1 新建 `src/pipeline/dedup.py`，提供函数入口 `deduplicate_raw_contents(session: Session | None = None, threshold: float | None = None, source_ids: list[int] | None = None) -> DedupResult`
  - [x] 1.2 在同文件提供 CLI 入口（`argparse`），支持 `python -m src.pipeline.dedup`
  - [x] 1.3 新建 `DedupResult` dataclass（例如：`total_candidates`, `url_duplicates`, `title_duplicates`, `deduplicated_count`, `kept_count`, `errors`）
  - [x] 1.4 仅处理 `status='fetched'` 的 `raw_contents`，避免重复处理已去重记录
- [x] Task 2: URL 精确去重实现 (AC: #1, #3, #4)
  - [x] 2.1 对 URL 做归一化（去尾部 `/`、统一 scheme/host 大小写、移除追踪参数如 `utm_*`）
  - [x] 2.2 按归一化 URL 分组，保留每组最早 `fetched_at`（若并列按最小 `id`）作为主条目
  - [x] 2.3 组内其余条目标记为 `deduplicated`
- [x] Task 3: 标题相似度去重实现 (AC: #2, #3, #4)
  - [x] 3.1 标题预处理：lowercase、去标点、折叠空白、移除通用前后缀（如 `breaking:`）
  - [x] 3.2 引入相似度算法（推荐 `rapidfuzz.fuzz.token_set_ratio`），基于可配置阈值识别重复标题
  - [x] 3.3 在同一时间窗口内（建议 48-72 小时，可配置）进行标题相似匹配，降低误杀历史话题
  - [x] 3.4 若命中标题重复，按“最早抓取优先”保留主条目，其余标记 `deduplicated`
- [x] Task 4: 状态与事件双轨更新 (AC: #3, #5)
  - [x] 4.1 每条被去重记录更新 `raw_contents.status='deduplicated'`
  - [x] 4.2 每条状态变更写入 `ContentEvent(entity_type='raw_content', from_status='fetched', to_status='deduplicated')`
  - [x] 4.3 在 `event_metadata` 记录原因：`reason=url_exact|title_similarity`、`canonical_id`、`similarity_score`（若适用）
- [x] Task 5: 配置与命令集成 (AC: #2, #6)
  - [x] 5.1 在 `src/config/settings.py` 增加去重参数：`dedup_title_similarity_threshold`（默认建议 85.0）和 `dedup_time_window_hours`（默认建议 72）
  - [x] 5.2 在 `.env.example` 增加对应环境变量模板
  - [x] 5.3 在 `Makefile` 增加 `dedup` 命令：`uv run python -m src.pipeline.dedup`
  - [x] 5.4 新建 `src/pipeline/__init__.py` 并导出入口
- [x] Task 6: 测试与质量保障 (AC: #1-#6)
  - [x] 6.1 新建 `tests/test_dedup.py`，覆盖 URL 去重、标题相似去重、阈值边界、最早抓取保留、事件写入、幂等执行
  - [x] 6.2 新建 `tests/fixtures/dedup_samples.json`（包含 URL 重复 + 标题近似 + 非重复样本）
  - [x] 6.3 验证执行两次幂等：第二次不应再产生新增去重
  - [x] 6.4 执行 `make test && make lint` 全量通过

## Dev Notes

### Developer Context

- 本 Story 是 Epic 1 最后一个实现故事，直接承接 Story 1.6（HN API 抓取器，已完成并标记 done）。
- 当前代码库已有抓取输入：`src/sources/rss_fetcher.py` 与 `src/sources/hn_fetcher.py`；但尚无 `src/pipeline/` 目录和去重实现。
- 数据层已就绪：`RawContent.status` 已包含 `fetched/deduplicated/clustered`，`ContentEvent` 可记录状态迁移。
- 本 Story 产出是 Epic 2（话题聚类）的直接输入质量门：聚类前必须先完成跨源去重，减少重复噪声与成本。

### Technical Requirements

- HTTP 相关不在本 Story 核心路径；重点是数据库批处理与字符串相似度算法。
- 数据库操作统一 SQLAlchemy 2.0 `select()` 风格。
- 日志统一 `loguru`，禁止 `print`。
- 去重顺序必须固定：**先 URL 精确去重，再标题相似去重**，避免重复比较与结果不稳定。
- 标题相似度阈值必须可配置，默认值写入 settings。
- 去重过程需保证可重跑（幂等）：同一批数据重复执行，不应反复产生状态变化或重复事件。

### Architecture Compliance

- 文件位置：`src/pipeline/dedup.py`，符合架构文档中 pipeline 分层职责。
- 模块边界：不在 `sources/` 中混入去重逻辑；抓取与去重保持解耦。
- 双轨状态：更新实体状态 + 写入 `content_events`，两者必须同时完成。
- 单步骤可独立运行：去重命令应可独立于抓取命令执行。

### Library / Framework Requirements

- 现有依赖：`sqlalchemy`, `loguru`, `pytest`。
- 建议新增：`rapidfuzz`（字符串相似度，当前稳定版 3.14.x，Python 3.10+）。
- 若引入新依赖，按现有流程使用 `uv add rapidfuzz`，并同步 `pyproject.toml` 与 `uv.lock`。

### File Structure Requirements

**新建文件：**

- `src/pipeline/__init__.py`
- `src/pipeline/dedup.py`
- `tests/test_dedup.py`
- `tests/fixtures/dedup_samples.json`

**修改文件：**

- `src/config/settings.py`（新增去重配置项）
- `.env.example`（新增去重配置模板）
- `Makefile`（新增 `dedup` 命令）

### Testing Requirements

- 最小覆盖：
  1. URL 完全重复命中并正确保留最早记录
  2. 标题相似命中并按阈值控制
  3. 非重复内容不应被误标记
  4. 每条去重记录写入正确 `ContentEvent`
  5. 幂等执行（重复运行第二次无新增变更）
  6. CLI 可执行并输出摘要统计
- 建议增加回归测试：Story 1.5/1.6 已写入的 `raw_metadata` 字段不被去重流程破坏。

### Previous Story Intelligence

- Story 1.6 已形成稳定模式：函数入口 + CLI 入口 + 结构化日志 + 批量 SQL 查询 + 详尽测试。
- Story 1.6 代码评审重点（排序稳定性、严格匹配条件、结构化错误字段）可迁移到本 Story：
  - 去重结果需稳定可预测（固定排序/固定保留策略）
  - 匹配规则需明确，避免“过宽匹配”误杀
  - 调试信息要结构化（便于追查误判）
- Story 1.5/1.6 都采用 `own_session` 管理模式；本 Story建议延续，外部注入 session 时不擅自 commit/close。

### Git Intelligence Summary

- 最近提交集中在 Epic 1 采集链路：`1-5-rss-unified-fetcher`、`1-6-hn-api-fetcher`。
- 代码演进模式清晰：先实现模块主流程，再补 CLI/Makefile，再补测试和评审修复。
- 当前是从“采集完成”到“去重治理”的自然下一步，范围应聚焦 pipeline 层，避免提前进入聚类逻辑。

### Latest Tech Information

- `rapidfuzz` 当前稳定版本为 3.14.x，适合高性能标题近似匹配。
- 常用 scorer 中 `token_set_ratio` 对词序变化更鲁棒，适合新闻标题去重场景。
- 实践建议：仅在候选子集上比较（如同时间窗口、同语言近似长度），避免全量 O(n^2) 爆炸。

### Project Context Reference

- 遵守 `project-context.md` 规则：type hints、SQLAlchemy 2.0、loguru、禁止 `os.getenv()`、测试使用 pytest。
- 遵守 architecture 规则：`pipeline/` 负责共享步骤，平台模块不直接承担去重职责。

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Story 1.7]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Enforcement Guidelines]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `_bmad-output/implementation-artifacts/1-6-hn-api-fetcher.md`]
- [Source: `src/sources/hn_fetcher.py`]
- [Source: [RapidFuzz on PyPI](https://pypi.org/project/RapidFuzz/)]

### Story Completion Status

- Story 文档状态：`done`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus-high (Cursor)

### Debug Log References

- 测试中发现 `raw_contents.url` 有 UNIQUE 约束，URL 精确去重的测试用例需使用归一化后相同但原始值不同的 URL（如 trailing slash / utm params）
- `rapidfuzz.fuzz.token_set_ratio` 在一方标题是另一方子集时返回 100.0，阈值边界测试需使用真正不同的标题对

### Implementation Plan

- 去重顺序：先 URL 精确去重 → 再标题相似度去重（避免重复比较）
- URL 归一化：lowercase scheme/host、去 trailing slash、移除 utm_*/fbclid/gclid/ref/source/campaign 追踪参数
- 标题归一化：NFKC normalize → lowercase → 去 Breaking:/Update:/Exclusive: 前缀 → 去标点 → 折叠空白
- 标题相似度：rapidfuzz.fuzz.token_set_ratio，阈值和时间窗口均从 settings 读取
- Session 管理：延续 own_session 模式，外部注入 session 时不 commit/close
- 双轨状态更新：每条去重记录同时更新 status 和写入 ContentEvent（含 reason/canonical_id/similarity_score）

### Completion Notes List

- 已完成 Epic 1 Story 1.7 上下文生成，包含 AC 映射、任务拆解、架构护栏、依赖建议、测试策略
- 完成全部 6 个 Task（24 个子任务），实现跨源去重模块
- 新增依赖 rapidfuzz==3.14.3
- 31 个去重测试全部通过，187 个全量测试无回归（含评审修复新增用例）
- ruff check + format 全部通过

### File List

- `src/pipeline/__init__.py` (修改)
- `src/pipeline/__main__.py` (新建)
- `src/pipeline/dedup.py` (新建)
- `src/config/settings.py` (修改 - 新增 dedup 配置项)
- `.env.example` (修改 - 新增 dedup 环境变量模板)
- `Makefile` (修改 - 新增 dedup 命令)
- `pyproject.toml` (修改 - 新增 rapidfuzz 依赖)
- `uv.lock` (修改 - 锁定 rapidfuzz)
- `tests/test_dedup.py` (新建)
- `tests/fixtures/dedup_samples.json` (新建)
- `_bmad-output/implementation-artifacts/1-7-cross-source-dedup.md` (修改)
- `_bmad-output/implementation-artifacts/sprint-status.yaml` (修改)

### Change Log

- 2026-03-04: 实现跨源去重模块（URL 精确去重 + 标题相似度去重），含 CLI 入口、配置集成、28 个测试用例
- 2026-03-04: 代码评审修复（参数顺序归一化、threshold 校验、标题去重时间窗口提前终止）并补充 3 个测试

## Senior Developer Review (AI)

### Review Date

2026-03-04

### Reviewer

Amelia

### Outcome

Approve

### Summary

- 已完成对抗式审查并修复全部 High/Medium 问题
- AC #1 的 URL 归一化漏判风险已消除（query 参数顺序规范化）
- 增加阈值输入校验，防止异常配置导致误去重
- 标题相似度比较在超时间窗口后提前终止，降低无效比较

### Action Items

- [x] [High] URL query 参数顺序标准化，确保语义等价 URL 一致归一化 [`src/pipeline/dedup.py`]
- [x] [Medium] 对 `threshold`（0-100）和 `dedup_time_window_hours`（>0）增加运行时校验 [`src/pipeline/dedup.py`]
- [x] [Medium] 标题去重循环在超时间窗口后 `break`，避免无效 O(n^2) 比较 [`src/pipeline/dedup.py`]
- [x] [Medium] 补充 “参数顺序不同 URL 等价” 和阈值校验测试 [`tests/test_dedup.py`]
- [x] [Low] 修正 story 文件记录与 git 事实不一致项（`src/pipeline/__init__.py` 标注为修改） [`_bmad-output/implementation-artifacts/1-7-cross-source-dedup.md`]
