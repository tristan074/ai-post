# Story 1.6: HN API 抓取器

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统通过 Hacker News Algolia API 抓取 AI 相关热门内容，
so that HN 社区的高分 AI 讨论纳入候选池。

## Acceptance Criteria

1. **Given** `feeds_config.yaml` 中配置了 HN 源且已同步到数据库，**When** 执行 HN 抓取命令，**Then** 使用 HN Algolia API 搜索 AI 相关热门帖子（按 points 排序）。
2. 结果以统一格式存入 `raw_contents` 表，`raw_metadata` 含 `points` 和 `num_comments`。
3. 新条目状态设为 `fetched`，同时写入 `content_events`（`from_status=null`, `to_status=fetched`）。
4. 已存在的 URL 不重复插入（URL 唯一性检查）。
5. 抓取失败时记录日志并更新 `Source.fail_count`，不影响其他抓取器。

## Tasks / Subtasks

- [x] Task 1: 实现 HN Algolia API 抓取核心模块 (AC: #1, #2)
  - [x] 1.1 新建 `src/sources/hn_fetcher.py`，提供函数入口 `fetch_hn_sources(session: Session | None = None, source_ids: list[int] | None = None, yaml_path: str | None = None) -> FetchResult`
  - [x] 1.2 在同文件提供 CLI 入口（`argparse`），支持 `python -m src.sources.hn_fetcher` 独立运行
  - [x] 1.3 从 YAML 配置读取 `fetch_type='api'` 且 URL 匹配 HN 域名的源，与数据库 Source 按 URL 匹配
  - [x] 1.4 使用 `httpx.Client`（复用 RSS 抓取器相同的超时配置）调用 HN Algolia API
  - [x] 1.5 调用 `http://hn.algolia.com/api/v1/search?query=AI&tags=story&numericFilters=points>50&hitsPerPage=50` 获取高分 AI 相关帖子
  - [x] 1.6 支持多关键词搜索（如 "AI", "LLM", "GPT", "machine learning", "artificial intelligence"），合并去重结果
- [x] Task 2: 实现 HN 数据到统一格式的字段映射 (AC: #1, #2)
  - [x] 2.1 映射规则：`title` → `title`，`url` → `url`（若为空则构造 HN item URL `https://news.ycombinator.com/item?id={objectID}`），`story_text` → `content_text`，`author` → `author`，`created_at` → `published_at`（ISO 8601 → UTC aware datetime）
  - [x] 2.2 `raw_metadata` 包含：`points`, `num_comments`, `objectID`, `hn_url`（`https://news.ycombinator.com/item?id={objectID}`），`source_url`, `fetched_at`, `search_query`
  - [x] 2.3 处理 `url` 为 null 的 Ask HN / Show HN 帖子：使用 HN item URL 作为 `url`
- [x] Task 3: 实现入库、去重和状态事件 (AC: #3, #4)
  - [x] 3.1 以 `raw_contents.url` 唯一索引做去重：已存在 URL 跳过写入并计入 `skipped`
  - [x] 3.2 新建 `RawContent` 记录默认 `status='fetched'`
  - [x] 3.3 每条新记录创建对应 `ContentEvent(entity_type='raw_content', from_status=None, to_status='fetched')`
  - [x] 3.4 批量 URL 去重查询（一次 SELECT IN）减少 N+1 查询，复用 RSS 抓取器的优化模式
- [x] Task 4: 实现源级成功/失败统计与容错 (AC: #5)
  - [x] 4.1 单源成功后更新 `Source.success_count` 与 `Source.last_success_at`
  - [x] 4.2 单源失败后更新 `Source.fail_count` 并记录结构化错误日志（含 HTTP 状态码、错误消息）
  - [x] 4.3 确保 API 调用异常不终止全流程（try/except 隔离）
  - [x] 4.4 处理 HN Algolia API 特有的速率限制（429 响应）：记录警告日志，标记为失败
- [x] Task 5: 测试与集成 (AC: #1-#5)
  - [x] 5.1 新建 `tests/test_hn_fetcher.py`，覆盖：成功抓取、URL 去重、失败隔离、计数更新、事件写入、字段映射、null URL 处理
  - [x] 5.2 使用 fixture JSON 样本（`tests/fixtures/hn_search_response.json`）和 `httpx` mock，避免外网依赖
  - [x] 5.3 在 `Makefile` 增加 `fetch-hn` 命令：`uv run python -m src.sources.hn_fetcher`
  - [x] 5.4 更新 `src/sources/__init__.py` 导出 `fetch_hn_sources`
  - [x] 5.5 全量测试与 lint 通过（`make test && make lint`）

## Dev Notes

### Developer Context

- 本 Story 是 Epic 1 的第 6 个故事，直接承接 Story 1.5（RSS 统一抓取器，已完成并标记 done）。
- `src/sources/feeds_config.yaml` 中已配置 HN 源（`fetch_type: api`，URL: `https://hacker-news.firebaseio.com/v0`）。
- **重要：** 虽然 YAML 中 HN 源的 URL 配置为 Firebase API（`hacker-news.firebaseio.com`），但根据 epics 文档要求使用 **HN Algolia API**（`hn.algolia.com/api/v1/`）进行搜索。Firebase API 不支持搜索功能，Algolia API 提供按 points 排序和关键词过滤能力，更适合本场景。开发时需注意 YAML 中的 URL 仅用于源标识匹配，实际 API 调用使用 Algolia 端点。
- 数据模型、会话管理、状态跟踪基础已在 Story 1.2 完成（`Source`、`RawContent`、`ContentEvent`）；本 Story 不新增表结构。
- 本 Story 输出与 Story 1.5 的 RSS 输出共同作为 Story 1.7（跨源去重）的输入。
- `FetchResult` dataclass 已在 `src/sources/rss_fetcher.py` 中定义并导出，本 Story 应复用该类型，不重复定义。

### Technical Requirements

- HTTP 层必须用 `httpx`，推荐复用 RSS 抓取器的超时配置：`httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)`。
- User-Agent 设置：`"ai-post/0.1 (+https://github.com/ai-post)"`。
- HN Algolia API 端点：
  - 按相关性+分数排序：`GET http://hn.algolia.com/api/v1/search?query=AI&tags=story&numericFilters=points>50&hitsPerPage=50`
  - 按日期排序：`GET http://hn.algolia.com/api/v1/search_by_date?query=AI&tags=story`
  - 推荐使用 `search`（按相关性排序）端点，配合 `numericFilters=points>50` 过滤低分帖子。
- HN Algolia API 返回的 JSON 结构：
  ```json
  {
    "hits": [
      {
        "title": "...",
        "url": "https://...",      // 可能为 null（Ask HN 等）
        "author": "username",
        "points": 150,
        "story_text": "...",       // Ask HN 的正文
        "num_comments": 42,
        "objectID": "12345",
        "created_at": "2026-03-04T10:00:00.000Z",
        "_tags": ["story", "author_xxx", "story_12345"]
      }
    ],
    "nbHits": 100,
    "page": 0,
    "nbPages": 5,
    "hitsPerPage": 20
  }
  ```
- 所有数据库查询遵循 SQLAlchemy 2.0 `select()` 风格。
- 所有日志通过 `loguru` 输出，禁止 `print`。
- 配置通过 `pydantic-settings` 读取，禁止 `os.getenv()`。

### Architecture Compliance

- 模块放置：`src/sources/hn_fetcher.py`（抓取实现），不跨层写到 `pipeline/` 或 `platforms/`。
- 通过 `src/db/session.py` 会话工厂管理 session 生命周期；外部注入 session 时不得强制 commit/rollback 外部事务。
- 状态双轨必须同时满足：`raw_contents.status` 字段更新 + `content_events` 状态事件记录。
- 单源失败不可中断其他源抓取（NFR14）。
- 模块间通过数据库状态字段衔接，各步骤可独立运行和重跑。

### Library / Framework Requirements

- 现有依赖已满足需求：`httpx`、`sqlalchemy`、`loguru`、`pytest`、`pyyaml`。
- 本 Story **不需要新增依赖**。HN Algolia API 返回标准 JSON，`httpx` 内置 `.json()` 解析即可。
- 时间解析：HN Algolia API 返回 ISO 8601 格式（`2026-03-04T10:00:00.000Z`），可用 `datetime.fromisoformat()` 直接解析，无需 `dateutil`。

### File Structure Requirements

**新建文件：**

- `src/sources/hn_fetcher.py` — HN Algolia API 抓取核心模块
- `tests/test_hn_fetcher.py` — HN 抓取器测试
- `tests/fixtures/hn_search_response.json` — HN Algolia API 搜索响应样本

**修改文件：**

- `src/sources/__init__.py` — 导出 `fetch_hn_sources`
- `Makefile` — 新增 `fetch-hn` 命令

### Testing Requirements

- 覆盖最小集：
  1. 仅抓取 YAML 中 `fetch_type='api'` 且 URL 匹配 HN 的源
  2. 成功抓取时写入 `raw_contents` 并写 `content_events`
  3. URL 重复时跳过插入（幂等）
  4. 单源失败不影响流程，且 `fail_count` 增加
  5. 单源成功后 `success_count` 和 `last_success_at` 更新
  6. 字段映射正确（title/url/content_text/author/published_at/raw_metadata 含 points 和 num_comments）
  7. `url` 为 null 时正确构造 HN item URL
  8. 多关键词搜索合并去重
  9. CLI 命令可执行并有可读汇总输出
  10. 全量测试与 lint 通过
- 测试模式：复用 RSS 抓取器的 fixture 模式（内存 SQLite、`@patch` mock httpx 调用）

### Previous Story Intelligence

- Story 1.5（RSS 统一抓取器）已建立完整的抓取→入库→事件记录模式，本 Story 应严格复用以下模式：
  - `FetchResult` dataclass 作为返回类型（从 `rss_fetcher.py` import，不重复定义）
  - Session 管理：`own_session` 模式（外部传入 session 不 commit/rollback/close）
  - 批量 URL 去重查询（一次 SELECT IN）
  - 逐源 try/except 隔离
  - 源级 success_count/fail_count/last_success_at 更新
  - ContentEvent 创建模式
- Story 1.5 评审关键结论：避免 `print`、避免错误会话提交语义、严格模型字段类型、`published_at` 必须 UTC aware datetime。
- Story 1.4 已验证 YAML 配置中 `fetch_type` 字段不在数据库 Source 模型中，需从 YAML 读取并按 URL 匹配数据库记录。

### Git Intelligence Summary

- 最近 5 个提交：`1-5-rss-unified-fetcher` → `1-4-source-yaml-config-management` → `1-3-llm-abstraction-layer` → `1-2-data-models-and-db-migration` → `1-1-project-init-and-base-config`
- 代码结构已稳定，`src/sources/` 已有 RSS 抓取能力，HN 抓取器是该目录的自然增量。
- 提交风格：按故事编号命名（如 `1-5-rss-unified-fetcher.`），中文 commit message。
- 近期提交模式：先实现函数入口，再补 CLI、测试与 Makefile 集成。

### Latest Tech Information

- **HN Algolia API** 是免费公开 API，无需 API Key 认证。
- 端点基础 URL：`http://hn.algolia.com/api/v1/`
- 搜索端点：`/search`（按相关性排序）和 `/search_by_date`（按日期排序）
- 关键参数：
  - `query=` — 全文搜索关键词
  - `tags=story` — 仅返回 story 类型（排除 comment、poll 等）
  - `numericFilters=points>50` — 过滤低分帖子
  - `hitsPerPage=50` — 每页返回数量（默认 20，最大 1000）
  - `page=` — 分页控制
- 返回字段：`title`, `url`, `author`, `points`, `num_comments`, `story_text`, `objectID`, `created_at`, `_tags`
- 速率限制：API 文档未明确声明速率限制，但建议合理控制请求频率（每次搜索间隔 ≥1 秒）
- `url` 字段可能为 `null`（Ask HN、Show HN 等无外部链接的帖子），需要特殊处理

### Project Structure Notes

- 本 Story 与统一结构一致：采集逻辑位于 `src/sources/`，不引入跨层耦合。
- `hn_fetcher.py` 与 `rss_fetcher.py` 平行放置，遵循架构文档中 `src/sources/` 目录结构。
- 两个抓取器共享 `FetchResult` 类型，未来如需更多抓取器可提取公共基类或工具函数。

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Story 1.6: HN API 抓取器]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4: Module Structure]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Enforcement Guidelines]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `_bmad-output/implementation-artifacts/1-5-rss-unified-fetcher.md` # Previous Story Intelligence]
- [Source: `src/sources/feeds_config.yaml` # HN 源配置]
- [Source: HN Algolia API 文档 — https://hn.algolia.com/api]

### Story Completion Status

- Story 文档状态：`done`
- 完成说明：实现完成并通过高级代码评审，关键问题已修复

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus-high (Cursor)

### Debug Log References

- 测试 `test_field_mapping_in_db` 初始失败：SQLite 不保留 `DateTime(timezone=True)` 的 tzinfo，round-trip 后 datetime 变为 naive。`_parse_published_at` 正确生成 UTC aware datetime，但 SQLite 存取后丢失 tzinfo。调整测试不断言 DB round-trip 后的 tzinfo（与 RSS 抓取器行为一致）。

### Completion Notes List

- ✅ Task 1: 实现 `src/sources/hn_fetcher.py`，函数入口 `fetch_hn_sources` 复用 `FetchResult` dataclass，CLI 入口支持 `python -m src.sources.hn_fetcher`
- ✅ Task 2: 字段映射完整实现，`url` 为 null 时构造 HN item URL，`raw_metadata` 包含 points/num_comments/objectID/hn_url/source_url/fetched_at/search_query
- ✅ Task 3: 批量 URL 去重（SELECT IN），新记录写入 `raw_contents` + `content_events` 双轨
- ✅ Task 4: 逐源 try/except 隔离，HTTP 429 特殊处理，success_count/fail_count/last_success_at 更新
- ✅ Task 5: 34 个 HN 测试全部通过（154 总测试），fixture JSON 样本 + httpx mock，Makefile `fetch-hn` 命令，`__init__.py` 导出
- 多关键词搜索（5 个默认关键词）按 objectID 去重，搜索间隔 1 秒防止速率限制
- 严格复用 RSS 抓取器模式：own_session 管理、批量去重、ContentEvent 创建、源级统计
- ✅ Code Review 修复：合并结果按 `points` 降序排序；HN 域名改为基于 host 精确匹配；429/HTTP 失败日志增加结构化 `status_code` 字段；补充对应测试

### Change Log

- 2026-03-04: Story 1.6 HN API 抓取器实现完成，全部 5 个 Task 通过
- 2026-03-04: Code Review 修复完成（排序、域名匹配、结构化错误日志、测试增强），状态更新为 done

### File List

**新建文件：**
- `src/sources/hn_fetcher.py` — HN Algolia API 抓取核心模块（228 行）
- `tests/test_hn_fetcher.py` — HN 抓取器测试（34 个测试用例）
- `tests/fixtures/hn_search_response.json` — HN Algolia API 搜索响应样本

**修改文件：**
- `src/sources/__init__.py` — 导出 `fetch_hn_sources`
- `Makefile` — 新增 `fetch-hn` 命令
- `_bmad-output/implementation-artifacts/sprint-status.yaml` — 同步 Story 状态（review -> done）

## Senior Developer Review (AI)

### Review Summary

- Reviewer: Amelia
- Date: 2026-03-04
- Outcome: **Approve**

### Findings and Resolution

- [x] [HIGH] AC#1 points 排序不完整：在 `_fetch_all_queries` 合并去重后新增按 `points` 降序排序
- [x] [HIGH] HN 源匹配过宽：`_load_hn_urls_from_yaml` 改为 `urlparse(...).hostname` 精确匹配白名单 host
- [x] [MEDIUM] 结构化错误日志不足：429 和其他 HTTP 错误日志均输出 `status_code` 与 message
- [x] [MEDIUM] Story File List 缺失：补充 `_bmad-output/implementation-artifacts/sprint-status.yaml`
- [x] [LOW] 测试噪音：移除未使用 fixture/helper，并新增排序与域名匹配测试

### Validation

- `uv run pytest tests/test_hn_fetcher.py -v` 通过（36/36）
- `uv run pytest tests/ -v` 通过（156/156）
- `uv run ruff check --fix src/sources/hn_fetcher.py tests/test_hn_fetcher.py` 通过
