# Story 1.5: RSS 统一抓取器

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统通过 RSS 抓取消息源内容并统一格式存入数据库，
so that 覆盖约 70% 的 Tier 1 源内容自动入库。

## Acceptance Criteria

1. **Given** `feeds_config.yaml` 中配置了 RSS 类型的源且源已同步到数据库，**When** 执行 RSS 抓取命令，**Then** 每个启用的 RSS 源的 feed 被解析，条目以统一格式存入 `raw_contents` 表（`title`, `url`, `content_text`, `author`, `published_at`, `raw_metadata`）。
2. 新条目状态设为 `fetched`，同时写入 `content_events`（`from_status=null`, `to_status=fetched`）。
3. 已存在的 URL 不重复插入（URL 唯一性检查）。
4. 来源渠道（`source_id`）、原始 URL 和消息源类型完整记录。
5. 单个源抓取失败时：记录 `loguru` 错误日志、`Source.fail_count += 1`，继续抓取其他源。
6. 单个源抓取成功时：`Source.success_count += 1`、`Source.last_success_at` 更新。
7. 使用 `httpx` 发起 HTTP 请求。
8. 至少 1 个 RSS 源可成功抓取返回数据。

## Tasks / Subtasks

- [x] Task 1: 实现 RSS 抓取核心模块 (AC: #1, #7, #8)
  - [x] 1.1 新建 `src/sources/rss_fetcher.py`，提供函数入口 `fetch_rss_sources(session: Session | None = None, source_ids: list[int] | None = None) -> FetchResult`
  - [x] 1.2 在同文件提供 CLI 入口（`argparse`），支持 `python -m src.sources.rss_fetcher` 独立运行
  - [x] 1.3 仅查询 `enabled=true` 且 `fetch_type='rss'` 的源；支持可选 `source_ids` 精确抓取
  - [x] 1.4 使用 `httpx.Client`（设置 connect/read 超时）拉取 feed，禁止 `requests`
- [x] Task 2: 实现 RSS 解析与统一字段映射 (AC: #1, #4)
  - [x] 2.1 引入并使用 `feedparser` 解析 RSS/Atom，处理缺失字段和 `bozo` 异常场景
  - [x] 2.2 统一映射规则：`title`、`url`、`content_text`、`author`、`published_at`、`raw_metadata`
  - [x] 2.3 `content_text` 取值优先级：`content`/`summary`/`description`，缺失时写空字符串并记录 warning
  - [x] 2.4 `published_at` 统一为 timezone-aware datetime（UTC）；原始时间字符串保留到 `raw_metadata`
- [x] Task 3: 实现入库、去重和状态事件 (AC: #2, #3, #4)
  - [x] 3.1 以 `raw_contents.url` 唯一索引做去重：已存在 URL 跳过写入并计入 `skipped`
  - [x] 3.2 新建 `RawContent` 记录默认 `status='fetched'`
  - [x] 3.3 每条新记录创建对应 `ContentEvent(entity_type='raw_content', from_status=None, to_status='fetched')`
  - [x] 3.4 `raw_metadata` 至少包含 `feed_title`, `entry_id`, `source_url`, `fetched_at`, `published_raw`
- [x] Task 4: 实现源级成功/失败统计与容错 (AC: #5, #6)
  - [x] 4.1 单源成功后更新 `Source.success_count` 与 `Source.last_success_at`
  - [x] 4.2 单源失败后更新 `Source.fail_count` 并记录结构化错误日志
  - [x] 4.3 确保单源异常不终止全流程（逐源 try/except 隔离）
- [x] Task 5: 测试与集成 (AC: #1-#8)
  - [x] 5.1 新建 `tests/test_rss_fetcher.py`，覆盖成功抓取、URL 去重、失败隔离、计数更新、事件写入、字段映射
  - [x] 5.2 使用 fixture RSS XML 样本（`tests/fixtures/`）和 `httpx` mock，避免外网依赖
  - [x] 5.3 在 `Makefile` 增加 `fetch-rss` 命令
  - [x] 5.4 更新 `src/sources/__init__.py` 导出抓取入口与结果类型

## Dev Notes

### Developer Context

- 本 Story 是 Epic 1 的第 5 个故事，直接承接 Story 1.4（YAML 源配置管理，已完成并标记 done）。
- `src/sources/feeds_config.yaml` 已有 12 个 Tier 1 源，其中大部分为 RSS；本 Story 目标是跑通统一 RSS 抓取主路径，覆盖约 70% 消息源。
- 数据模型、会话管理、状态跟踪基础已在 Story 1.2 完成（`Source`、`RawContent`、`ContentEvent`）；本 Story 不新增表结构。
- 本 Story 输出是后续 Story 1.6（HN API 抓取）与 Story 1.7（跨源去重）的共同输入基础。

### Technical Requirements

- HTTP 层必须用 `httpx`，推荐 `httpx.Client(timeout=httpx.Timeout(...))`。
- RSS 解析建议使用 `feedparser`（稳定文档版本 6.0.12），并使用 `bozo`/`bozo_exception` 做容错日志。
- 解析时间字段时，优先用 feedparser 产出的结构化时间；兜底可用 `dateutil`，并统一存 UTC aware datetime。
- 所有数据库查询遵循 SQLAlchemy 2.0 `select()` 风格。
- 所有日志通过 `loguru` 输出，禁止 `print`。

### Architecture Compliance

- 模块放置：`src/sources/rss_fetcher.py`（抓取实现），不跨层写到 `pipeline/` 或 `platforms/`。
- 通过 `src/db/session.py` 会话工厂管理 session 生命周期；外部注入 session 时不得强制 commit/rollback 外部事务。
- 状态双轨必须同时满足：`raw_contents.status` 字段更新 + `content_events` 状态事件记录。
- 单源失败不可中断其他源抓取（NFR14）。

### Library / Framework Requirements

- 现有依赖：`httpx`、`sqlalchemy`、`loguru`、`pytest`、`pyyaml`。
- 本 Story 建议新增依赖：
  - `feedparser`：RSS/Atom 解析
  - （可选）`python-dateutil`：复杂时间字符串兜底解析
- 版本策略：安装最新稳定版，不手写固定版本号。

### File Structure Requirements

**新建文件：**

- `src/sources/rss_fetcher.py`
- `tests/test_rss_fetcher.py`
- `tests/fixtures/rss_sample_*.xml`（可按源拆分）

**修改文件：**

- `src/sources/__init__.py`（导出 RSS 抓取入口）
- `src/sources/__main__.py`（可选：增加命令路由）
- `Makefile`（新增 `fetch-rss` 入口）

### Testing Requirements

- 覆盖最小集：
  1. 仅抓取 `enabled=true & fetch_type='rss'` 源
  2. 成功抓取时写入 `raw_contents` 并写 `content_events`
  3. URL 重复时跳过插入（幂等）
  4. 单源失败不影响其他源，且 `fail_count` 增加
  5. 单源成功后 `success_count` 和 `last_success_at` 更新
  6. 字段映射正确（title/url/content_text/author/published_at/raw_metadata）
  7. CLI 命令可执行并有可读汇总输出
  8. 全量测试与 lint 通过

### Previous Story Intelligence

- Story 1.4 已建立 YAML 校验与同步基座：`SourceConfig`、`FeedsConfigFile`、`sync_sources_from_yaml()` 可直接复用。
- 上一故事评审关键结论：避免 `print`、避免错误会话提交语义、严格模型字段类型；这些是本 Story 的高优先 guardrails。
- 已验证 `src/sources/__main__.py` 作为 CLI 入口模式可用，建议本 Story 沿用该模式。

### Git Intelligence Summary

- 最近提交集中在 Epic 1 基础设施：`1-1`、`1-2`、`1-3`、`1-4`，代码结构已稳定。
- `src/sources/` 已有配置同步能力但缺抓取实现，是当前最自然的增量点。
- 近期提交风格倾向：先实现函数入口，再补 CLI、测试与 Makefile 集成。

### Latest Tech Information

- `httpx` 最新稳定信息（公开 changelog）为 `0.28.1`；本项目已在该大版本范围内。
- `feedparser` 稳定文档版本为 `6.0.12`，支持 ETag/Last-Modified 条件抓取，可作为后续优化点（本 Story 可先不实现缓存协商）。
- RSS 时间解析建议：优先 feedparser 结构化结果，保留 `published_raw` 到 `raw_metadata` 便于排障。

### Project Structure Notes

- 本 Story 与统一结构一致：采集逻辑位于 `src/sources/`，不引入跨层耦合。
- 架构文档提到未来可拆分 `rss/` 子目录；MVP 阶段维持单文件 `rss_fetcher.py` 更利于快速交付。
- 若后续源数量继续增长，再拆分为 `src/sources/rss/`（parser/client/mapper）子模块。

### References

- Epic/Story 定义与 AC：`_bmad-output/planning-artifacts/epics.md`
- 产品需求与 NFR：`_bmad-output/planning-artifacts/prd.md`
- 架构约束与模块边界：`_bmad-output/planning-artifacts/architecture.md`
- AI 代理编码规则：`_bmad-output/project-context.md`
- 上一故事实现情报：`_bmad-output/implementation-artifacts/1-4-source-yaml-config-management.md`

### Story Completion Status

- Story 文档状态：`ready-for-dev`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Claude (claude-4.6-opus-high)

### Debug Log References

- RSS 解析库最终选型（`feedparser 6.0.12`）已确认安装：`uv add feedparser python-dateutil`
- 时间字段归一化策略：优先 feedparser `published_parsed`/`updated_parsed` → 兜底 `dateutil.parser.parse` → 统一 UTC aware datetime
- `Source` 模型无 `fetch_type` 字段：通过 YAML 配置读取 RSS URL 集合，再与数据库 Source 记录按 URL 匹配过滤，避免新增表结构
- 网络异常分类：httpx 超时/连接/HTTP 状态码错误均在逐源 try/except 中捕获并记录到 loguru 结构化日志

### Completion Notes List

- 已锁定目标故事：`1-5-rss-unified-fetcher`
- 已完成多文档上下文提取（epics/prd/architecture/project-context/previous-story/git）
- 已将 AC、任务拆解、开发护栏、测试要求、最新技术信息写入故事文件
- Task 1: 创建 `src/sources/rss_fetcher.py`，实现 `fetch_rss_sources()` 函数入口和 CLI 入口（argparse），使用 httpx.Client 拉取 feed
- Task 2: 使用 feedparser 解析 RSS/Atom，统一字段映射（title/url/content_text/author/published_at/raw_metadata），content_text 优先级 content>summary>description，published_at 统一 UTC
- Task 3: URL 唯一索引去重，新记录默认 status='fetched'，每条新记录创建 ContentEvent(from_status=None, to_status='fetched')，raw_metadata 包含 feed_title/entry_id/source_url/fetched_at/published_raw
- Task 4: 单源成功更新 success_count 和 last_success_at，单源失败更新 fail_count 并记录结构化错误日志，逐源 try/except 隔离确保单源异常不终止全流程
- Task 5: 27 个测试覆盖全部 AC（成功抓取、URL 去重、失败隔离、计数更新、事件写入、字段映射、CLI），使用 fixture XML 样本和 mock，Makefile 增加 fetch-rss 命令，__init__.py 导出 FetchResult 和 fetch_rss_sources
- 代码评审后已修复：`published_at` UTC 归一化（`timegm` + `astimezone(UTC)`）与 CLI 可执行/汇总输出测试缺口
- 全量回归测试 120/120 通过，零回归

### Implementation Plan

- 由于 Source 模型无 fetch_type 字段（Story 1.2 未定义），采用从 YAML 配置读取 RSS URL 集合再与数据库 Source 按 URL 匹配的方案，避免新增 migration
- feedparser + dateutil 双层时间解析策略确保最大兼容性
- 批量 URL 去重查询（一次 SELECT IN）减少 N+1 查询

### File List

- `src/sources/rss_fetcher.py`（新建：RSS 抓取核心模块）
- `tests/test_rss_fetcher.py`（新建：26 个测试用例）
- `tests/fixtures/rss_sample_valid.xml`（新建：标准 RSS 2.0 测试样本）
- `tests/fixtures/rss_sample_minimal.xml`（新建：最小化/缺失字段测试样本）
- `tests/fixtures/rss_sample_atom.xml`（新建：Atom feed 测试样本）
- `src/sources/__init__.py`（修改：导出 FetchResult, fetch_rss_sources）
- `Makefile`（修改：新增 fetch-rss 命令）
- `pyproject.toml`（修改：新增 feedparser, python-dateutil 依赖）
- `uv.lock`（修改：依赖锁文件更新）
- `_bmad-output/implementation-artifacts/1-5-rss-unified-fetcher.md`（修改：任务标记完成）
- `_bmad-output/implementation-artifacts/sprint-status.yaml`（修改：状态更新）

## Change Log

- 2026-03-04: 实现 RSS 统一抓取器全部 5 个 Task，26 个测试全部通过，119/119 全量回归通过
- 2026-03-04: code-review 修复高优先问题（UTC 时间归一化、CLI 可执行输出验证），测试更新为 27 个，回归 120/120
