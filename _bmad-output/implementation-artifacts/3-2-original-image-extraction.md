# Story 3.2: 原文配图抓取

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统从原文中抓取配图用于翻译后的内容，
so that 公众号文章有配图而不是纯文本。

## Acceptance Criteria

1. **Given** 一条 RawContent 对应的原始网页含有图片，**When** 执行配图抓取（在翻译流程中自动触发或单独执行），**Then** 从原始 URL 页面提取主要图片 URL（过滤广告图、图标等小图）。
2. 图片下载到本地 `output/images/` 目录。
3. 图片 URL 列表存入 `Material.images`（JSON 数组，格式：`[{"url": "原始URL", "local_path": "本地路径", "width": ..., "height": ...}]`）。
4. 成品中包含至少 1 张来自原文的图片（有图可抓的情况下）。
5. 图片抓取失败不阻塞翻译流程，记录日志后继续。

## Tasks / Subtasks

- [x] Task 1: 创建图片抓取模块 (AC: #1, #4, #5)
  - [x] 1.1 新建 `src/platforms/wechat/image_extractor.py`，提供函数入口：
    - `extract_images_from_url(url: str, min_width: int = 200, min_height: int = 150) -> list[ImageInfo]`
    - `extract_images_for_material(session: Session | None = None, material_id: int | None = None, topic_id: int | None = None) -> ImageExtractResult`
  - [x] 1.2 使用 httpx 抓取原始 URL 页面 HTML 内容（遵循项目 httpx 统一规则，设置合理 timeout 和 User-Agent）。
  - [x] 1.3 解析 HTML 提取 `<img>` 标签的 `src` 属性，以及 `<meta property="og:image">` 等 Open Graph 图片。
  - [x] 1.4 图片过滤策略：
    - 排除 data URI（`data:image/`）
    - 排除 SVG 图标（`.svg` 后缀）
    - 排除尺寸过小的图片（通过 URL 中的尺寸参数推断、或 HTML 属性中的 width/height）
    - 排除常见广告/追踪像素域名（如 `pixel.`、`track.`、`analytics.`、`ad.`、`doubleclick.net`、`googlesyndication.com`）
    - 排除明确的图标/favicon（路径含 `favicon`、`icon`、`logo` 且尺寸小的）
    - 将相对 URL 转为绝对 URL
  - [x] 1.5 提取优先级：OG image > 文章正文大图 > 其他图片，最多提取 5 张。

- [x] Task 2: 图片下载到本地 (AC: #2, #5)
  - [x] 2.1 图片下载到 `output/images/{material_id}/` 目录，文件名使用 hash 避免冲突。
  - [x] 2.2 使用 httpx 下载图片，设置 timeout=30s，支持重定向。
  - [x] 2.3 单张图片下载失败时记录 loguru 警告日志，跳过该图片继续处理其他图片。
  - [x] 2.4 下载后验证文件为有效图片（检查文件头 magic bytes：JPEG/PNG/GIF/WebP）。
  - [x] 2.5 限制单张图片最大 5MB，超过则跳过并记录日志。

- [x] Task 3: 更新 Material.images 字段 (AC: #3)
  - [x] 3.1 将图片元信息列表写入 `Material.images` JSON 字段。
  - [x] 3.2 格式：`[{"original_url": "...", "local_path": "output/images/{material_id}/{hash}.{ext}", "filename": "..."}]`。
  - [x] 3.3 写入后记录 ContentEvent（metadata 含 `image_count`、`skipped_count`）。

- [x] Task 4: CLI 入口与 Makefile (AC: #1)
  - [x] 4.1 在 `image_extractor.py` 增加 argparse CLI：支持 `--material-id`、`--topic-id`、`--url`（直接测试单个 URL）。
  - [x] 4.2 在 `Makefile` 增加 `extract-images` 命令。

- [x] Task 5: 测试 (AC: #1-#5)
  - [x] 5.1 新建 `tests/test_image_extractor.py`。
  - [x] 5.2 测试 HTML 解析逻辑：含 OG image、正文图片、小图过滤、广告域名过滤、相对URL 转绝对 URL。
  - [x] 5.3 测试图片下载：使用 httpx mock，验证文件写入和格式校验。
  - [x] 5.4 测试失败场景：URL 不可达、图片下载超时、无图页面，均不抛异常而是返回空列表/部分结果。
  - [x] 5.5 测试 Material.images 更新和 ContentEvent 写入。
  - [x] 5.6 测试 CLI 参数解析。

## Dev Notes

### Developer Context

- 这是 Epic 3 的第二个故事，紧接 Story 3.1（Material 模型与翻译），目标是为翻译成品补充配图。
- `Material.images` JSON 字段已在 Story 3.1 创建，允许 null，本 Story 负责写入。
- `output/images/` 目录已在 `.gitignore`（output/ 整个目录）。
- **不需要新建数据库迁移**——`Material.images` 字段已存在（JSON 类型）。
- 本 Story 不修改翻译流程（`preprocessor.py`），图片抓取作为独立步骤可单独执行，也可在后续整合到翻译管道中。
- `web_scraper.py` 尚未实现（src/sources/ 目录中没有），本模块独立实现 HTML 解析抓图逻辑。

### Technical Requirements

- 使用 httpx 做所有 HTTP 请求（禁止 requests）。
- HTML 解析：项目当前无 HTML 解析依赖。需要新增 `beautifulsoup4` 或使用 Python 内置 `html.parser`。**建议新增 `beautifulsoup4`**，它是 Python 生态中最成熟的 HTML 解析库，比手写正则更健壮。
- 图片格式验证使用 Python 内置 `imghdr` 或直接检查文件头 magic bytes（`imghdr` 在 Python 3.13 已弃用，建议直接检查 magic bytes 以保持前向兼容）。
- 配置从 `src/config/settings.py` 读取（如有图片相关配置需求），禁止 `os.getenv()`。
- 日志使用 loguru，禁止 print。
- 文件路径处理使用 `pathlib.Path`。

### Architecture Compliance

- 新文件落位：`src/platforms/wechat/image_extractor.py`（遵循平台层文件结构）。
- 模块边界：`platforms/wechat` 只依赖 `db`、`config`，本模块还需要 `httpx` 做网络请求（已有依赖）。
- 不直接依赖 `src/sources/` 模块。
- 新增的 `beautifulsoup4` 需要在 `pyproject.toml` 中声明。

### Library / Framework Requirements

- Python: `>=3.12,<3.13`
- httpx: `0.28.x`（已有，用于下载页面和图片）
- **beautifulsoup4: 最新稳定版**（新增依赖，用于 HTML 解析提取 img 标签）
  - 安装命令：`uv add beautifulsoup4`
  - beautifulsoup4 4.12.x 是当前最新稳定版，与 Python 3.12 完全兼容
  - 默认使用 Python 内置 `html.parser`，不需要额外安装 `lxml`
- SQLAlchemy: `2.0.x`（已有）
- loguru（已有）

### File Structure Requirements

**新增文件：**

- `src/platforms/wechat/image_extractor.py`
- `tests/test_image_extractor.py`

**修改文件：**

- `pyproject.toml`（新增 beautifulsoup4 依赖）
- `Makefile`（新增 extract-images 命令）

**不需要修改：**

- `src/db/models/` — Material.images 字段已存在
- `src/platforms/wechat/preprocessor.py` — 本 Story 不整合到翻译流程

### Testing Requirements

- 全部基于 SQLite 内存库 + httpx mock（httpx 提供 `httpx.MockTransport` 可 mock 请求）。
- 不调用真实网页，使用 fixtures 中的示例 HTML 片段。
- 覆盖正常流、过滤流、失败流、空图流。
- 覆盖 Material.images 写入和 ContentEvent 审计。
- 建议新增 `tests/fixtures/sample_article.html` 作为测试用 HTML 样本。

### Previous Story Intelligence

**来自 Story 3.1 的关键信息：**

- `Material` 模型使用 `own_session` 模式（参考 `preprocessor.py` 中的 session 处理方式）。
- `ContentEvent` 审计模式：`entity_type="material"`，需记录操作元数据。
- 三步翻译成功后 Material 状态为 `draft`，图片抓取应能处理任何状态的 Material。
- `Material.images` 字段类型为 `JSON`，允许 null，直接写入 Python list/dict 即可。
- CLI 模式参考：`preprocessor.py` 的 argparse 实现。
- 测试模式参考：`test_wechat_preprocessor.py` 的 fixture 和 mock 模式。

### Git Intelligence Summary

- 最近 3 个 commit：3-1-material-model-and-translation、2-5-candidate-topic-browsing、2-4-hot-warm-classification。
- `src/platforms/wechat/` 当前只有 `__init__.py` 和 `preprocessor.py` 两个文件。
- 项目中尚无 HTML 解析相关代码。
- `output/` 目录已在 .gitignore 中。

### Latest Tech Information

- **beautifulsoup4 4.12.x**（2024 年发布）：API 稳定，与 Python 3.12 兼容。使用 `html.parser` 作为默认解析器无需额外依赖。
- **httpx 0.28.x**：`httpx.MockTransport` 可用于测试中 mock HTTP 响应，无需额外测试依赖。
- **图片格式验证**：常见 magic bytes — JPEG: `\xff\xd8\xff`，PNG: `\x89PNG`，GIF: `GIF8`，WebP: `RIFF...WEBP`。

### Project Context Reference

- 遵守 `_bmad-output/project-context.md` 关键规则：
  - type hints 完整
  - 禁止 `os.getenv()`，统一 settings
  - 禁止 `requests`，统一 `httpx`
  - 禁止 `print`，统一 `loguru`
  - 每个 tool 同时支持函数入口与 CLI 入口
  - 新建文件必须放在 `src/` 下对应模块目录中

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 3 Story 3.2]
- [Source: `_bmad-output/planning-artifacts/prd.md` # FR12]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure (platforms/wechat)]
- [Source: `_bmad-output/project-context.md` # Python/Framework/Critical Rules]
- [Source: `src/db/models/material.py` # Material.images JSON field]
- [Source: `src/platforms/wechat/preprocessor.py` # session handling pattern, CLI pattern]
- [Source: `_bmad-output/implementation-artifacts/3-1-material-model-and-translation.md` # previous story learnings]

## Dev Agent Record

### Agent Model Used

Claude Opus 4.6

### Debug Log References

- httpx 0.28.x HTTPTransport 不接受 timeout 参数，timeout 需在 Client 构造时传入

### Completion Notes List

- 新建 `src/platforms/wechat/image_extractor.py`：完整图片抓取模块
  - `extract_images_from_url()`: 从 URL 页面提取图片候选（BeautifulSoup 解析 HTML）
  - `download_images()`: 下载图片到本地，验证 magic bytes（JPEG/PNG/GIF/WebP）
  - `extract_images_for_material()`: 完整流程——从 Material/Topic 关联的 RawContent URL 提取并下载图片，更新 Material.images 字段，记录 ContentEvent
  - CLI 入口支持 `--material-id`、`--topic-id`、`--url`
- 图片过滤策略：排除 data URI、SVG、广告追踪域名、小图标/favicon、尺寸过小图片
- 优先级：OG image > 正文大图 > 其他，最多 5 张
- 新增 beautifulsoup4 依赖（html.parser 默认解析器）
- Makefile 新增 `extract-images` 命令
- 31 个测试全部通过，326 个回归测试全部通过

### File List

- `src/platforms/wechat/image_extractor.py` (新增)
- `tests/test_image_extractor.py` (新增)
- `tests/fixtures/sample_article.html` (新增)
- `pyproject.toml` (修改 - 新增 beautifulsoup4 依赖)
- `uv.lock` (修改 - 依赖锁文件更新)
- `Makefile` (修改 - 新增 extract-images 命令)

### Change Log

- 2026-03-11: Story 3.2 实现完成，原文配图抓取模块上线
- 2026-03-11: Code Review 修复 — 7 个 issues（4 High + 3 Medium）
  - H1: min_width/min_height 参数现在正确传递到过滤逻辑
  - H2: 广告追踪域名匹配改为精确子域名/全域名匹配，避免误过滤
  - H3: no-source-url 分支增加 own_session commit
  - H4: broad except Exception 缩窄为具体异常类型
  - M1: download_images 现使用 DOWNLOAD_TIMEOUT(30s) 而非 PAGE_TIMEOUT(15s)
  - M2: _find_raw_content_url 重构消除冗余 Material 查询
  - M3: hashlib.md5 替换为 sha256（FIPS 兼容）
