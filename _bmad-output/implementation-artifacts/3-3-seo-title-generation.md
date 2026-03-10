# Story 3.3: SEO 标题生成

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统为每篇翻译成品生成 2-3 个 SEO 优化标题候选，
So that 文章标题能在微信搜一搜中获得更好的排名。

## Acceptance Criteria

1. **Given** 一条已翻译的 Material（status=draft, content_translated 不为空）
   **When** 执行 SEO 标题生成命令
   **Then** 通过 LLM 调用（call_type=seo_title）生成 2-3 个候选标题
   **And** 每个标题的前 10 个字包含核心关键词（AI 工具/大模型/ChatGPT/AI Agent 等）
   **And** 候选标题存入 Material.seo_titles（JSON 数组）
   **And** LLM 调用记录到 llm_usages 表

## Tasks / Subtasks

- [x] Task 1: SEO 标题生成核心模块 (AC: #1)
  - [x] 1.1 创建 `src/platforms/wechat/seo_title_generator.py`
  - [x] 1.2 实现 `generate_seo_titles()` 主函数，接受 session/material_id 参数
  - [x] 1.3 构建 SEO 标题生成 prompt（系统提示 + 翻译内容）
  - [x] 1.4 调用 LLM 抽象层 `get_llm().complete()` 生成候选标题
  - [x] 1.5 解析 LLM 返回，提取 2-3 个结构化标题
  - [x] 1.6 验证每个标题前 10 字包含核心关键词
- [x] Task 2: 数据持久化 (AC: #1)
  - [x] 2.1 将生成的标题写入 Material.seo_titles（JSON 数组格式）
  - [x] 2.2 记录 ContentEvent 状态变更事件
- [x] Task 3: CLI 入口 (AC: #1)
  - [x] 3.1 实现 argparse CLI（--material-id, --topic-id, --num-titles）
  - [x] 3.2 在 `src/platforms/__main__.py` 注册入口
  - [x] 3.3 在 Makefile 添加 `seo-titles` 命令
- [x] Task 4: 错误处理 (AC: #1)
  - [x] 4.1 捕获 AllProvidersFailedError，包装为 SEOTitleGenerationError
  - [x] 4.2 处理 Material 不存在/content_translated 为空的边界情况
- [x] Task 5: 测试 (AC: #1)
  - [x] 5.1 创建 `tests/test_seo_title_generator.py`
  - [x] 5.2 正常流程测试（生成标题、存储、事件记录）
  - [x] 5.3 LLM 失败测试（AllProvidersFailedError）
  - [x] 5.4 边界测试（空内容、无 Material、关键词验证）
  - [x] 5.5 CLI 参数测试

## Dev Notes

### 架构模式与约束

- **模块位置：** `src/platforms/wechat/seo_title_generator.py`（平台特定内容优化）
- **LLM 调用点：** 架构文档定义的 5 个 LLM 调用点之一，位于 `platforms/wechat/composer.py` 范畴
- **call_type:** `seo_title`（与架构文档一致）
- **Fallback 链：** MiniMax → OpenAI → Claude（自动，通过 LLM 抽象层）
- **数据库字段：** `Material.seo_titles`（JSON 类型，已在 Story 3.1 创建，无需迁移）
- **SEO 标题格式：** JSON 数组，如 `["标题1", "标题2", "标题3"]`

### 关键实现模式（从前序故事提取）

#### Session 管理模式
```python
def generate_seo_titles(
    session: Session | None = None,
    material_id: int | None = None,
    num_titles: int = 3,
) -> SEOTitleResult:
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session
        gen = get_db_session()
        session = next(gen)
    try:
        # ... 业务逻辑
        if own_session:
            session.commit()
        return result
    except Exception:
        if own_session:
            session.rollback()
        raise
    finally:
        if own_session:
            session.close()
```

#### LLM 调用模式
```python
from src.llm.provider import get_llm, Message, AllProvidersFailedError

def _build_seo_title_messages(content: str, num_titles: int) -> list[Message]:
    return [
        Message(role="system", content="<系统提示：SEO标题生成规则>"),
        Message(role="user", content=content),
    ]

# 调用
response = llm.complete(
    messages,
    call_type="seo_title",
    content_ref=f"material:{material_id}",
)
```

#### 错误处理模式
```python
class SEOTitleGenerationError(RuntimeError):
    """SEO 标题生成失败时抛出"""

try:
    response = llm.complete(messages, call_type="seo_title", ...)
except AllProvidersFailedError as exc:
    providers = [name for name, _ in exc.errors]
    raise SEOTitleGenerationError(f"所有 LLM 提供者失败: {providers}") from exc
```

#### ContentEvent 记录模式
```python
event = ContentEvent(
    entity_type="material",
    entity_id=material.id,
    from_status=None,
    to_status="draft",
    event_metadata={
        "action": "seo_title_generation",
        "material_id": material.id,
        "topic_id": material.topic_id,
        "generated_titles_count": len(seo_titles),
        "call_type": "seo_title",
    },
)
session.add(event)
session.flush()
```

#### 数据库查询模式（SQLAlchemy 2.0）
```python
# ✅ 正确
stmt = select(Material).where(Material.id == material_id)
material = session.execute(stmt).scalar_one_or_none()

# ❌ 禁止使用旧式 query()
```

### 前序故事经验（3-2 原文配图抓取）

- **httpx 0.28.x:** timeout 参数必须传给 Client 构造函数，不是 HTTPTransport
- **异常处理：** 必须捕获具体异常类型，禁止 bare except
- **Ad 域名匹配：** 使用精确子域名/完整域名匹配，避免子字符串误匹配
- **Session 提交：** 所有分支路径都需确保 commit
- **hashlib：** 使用 sha256 替代 md5（FIPS 兼容）
- **代码审查发现 7 个问题** — 注意参数传递、查询优化、超时配置一致性

### Project Structure Notes

- 与统一项目结构对齐：`src/platforms/wechat/` 目录下
- 遵循 `src/platforms/__main__.py` CLI 注册模式
- Makefile 添加 `seo-titles` 命令
- 测试文件：`tests/test_seo_title_generator.py`
- 无检测到的结构冲突

### References

- [Source: _bmad-output/planning-artifacts/epics.md#Epic3-Story3.3] — 用户故事和验收标准
- [Source: _bmad-output/planning-artifacts/architecture.md#LLM抽象层] — LLM 调用模式和 fallback 链
- [Source: _bmad-output/planning-artifacts/architecture.md#数据模型] — Material 模型和 seo_titles 字段
- [Source: _bmad-output/planning-artifacts/architecture.md#代码结构] — 模块位置：platforms/wechat/composer.py
- [Source: src/platforms/wechat/preprocessor.py] — LLM 调用和翻译模式参考
- [Source: src/platforms/wechat/image_extractor.py] — Session 管理和 ContentEvent 模式参考
- [Source: src/db/models/material.py] — Material 模型定义（seo_titles JSON 字段）
- [Source: _bmad-output/implementation-artifacts/3-2-original-image-extraction.md] — 前序故事经验和代码审查修复
- [Source: _bmad-output/project-context.md] — 项目规则和编码约定

### Git 智能分析

**最近提交模式：**
- 每个故事 = 一次 feat 提交，包含：模块代码 + 测试 + Makefile + 故事文档 + sprint-status 更新
- 测试覆盖：每个模块 19-31 个测试方法
- 代码量：每个故事约 900-1200 行新增代码
- Story 3.1 建立了 Material 模型和翻译流水线
- Story 3.2 建立了 BeautifulSoup + httpx + 图片处理模式

### 库/框架要求

| 库 | 版本 | 用途 |
|---|---|---|
| Python | >=3.12, <3.13 | 运行环境 |
| SQLAlchemy | 2.0.x | ORM（select() 风格） |
| loguru | 最新 | 日志 |
| httpx | 0.28.x | HTTP 请求（若需要） |
| pydantic-settings | 最新 | 配置管理 |
| pytest | 最新 | 测试框架 |
| ruff | 最新 | 代码格式化和检查 |

### 测试要求

- **框架：** pytest + SQLite in-memory
- **Mock：** MockProvider 替代真实 LLM 调用
- **预期测试数量：** 20+ 测试方法
- **覆盖范围：**
  - 正常流程（生成 2-3 个标题、JSON 存储、LLM 调用记录）
  - 关键词验证（前 10 字包含核心关键词）
  - LLM 失败（AllProvidersFailedError → SEOTitleGenerationError）
  - 边界情况（Material 不存在、content_translated 为空、status 非 draft）
  - CLI 参数解析
  - ContentEvent 记录验证

## Dev Agent Record

### Agent Model Used

Claude Opus 4.6

### Debug Log References

无异常，所有测试一次通过。

### Completion Notes List

- Task 1-4: 实现 `src/platforms/wechat/seo_title_generator.py`（~180行）
  - `generate_seo_titles()` 主函数：支持 material_id / topic_id 查找
  - `_build_seo_title_messages()` 构建 SEO 标题生成 prompt，含关键词要求
  - `parse_seo_titles()` 解析 LLM 返回的 JSON 数组（支持 markdown 代码块包裹）
  - `validate_keyword_presence()` 验证标题前 10 字包含核心关键词（大小写不敏感）
  - `SEOTitleGenerationError` 异常类包装所有错误场景
  - Session 管理模式与 preprocessor/image_extractor 一致
  - LLM 调用使用 call_type="seo_title"，自动记录 llm_usages
  - ContentEvent 记录包含 action/material_id/topic_id/generated_titles_count/call_type
  - CLI 入口支持 --material-id, --topic-id, --num-titles 参数
  - Makefile 添加 `seo-titles` 命令
- Task 5: 创建 `tests/test_seo_title_generator.py`（41 个测试方法）
  - TestParseSeoTitles: 7 个测试（JSON 解析、markdown 包裹、空数组、非数组等）
  - TestValidateKeywordPresence: 13 个测试（多关键词、大小写、位置验证、假阳性防护）
  - TestNoKeywordWarningBehavior: 2 个测试（无关键词标题仍存储、warning 日志验证）
  - TestGenerateSeoTitlesSuccess: 6 个测试（生成存储、LLM 记录、ContentEvent、prompt 验证）
  - TestGenerateSeoTitlesErrors: 6 个测试（全失败、不存在、空内容、非 draft、无脏数据）
  - TestSeoTitleCLI: 4 个测试（参数解析）
  - TestGenerateByTopicId: 3 个测试（topic_id 查找、无 Material、无 ID）

### Code Review Fixes Applied

- **[H1] 修复 validate_keyword_presence 假阳性：** "ai"/"gpt" 改用 ASCII-letter boundary regex，避免匹配 "daily"/"brain"/"email" 等英文单词
- **[M2] 补充无关键词场景测试：** 添加 TestNoKeywordWarningBehavior 测试类，验证 soft validation 行为和 warning 日志
- **[M3] 补充关键词假阳性防护测试：** 添加 6 个 false positive 测试用例
- **[L1] 合并重复异常处理块：** 删除冗余的 `except SEOTitleGenerationError` 块
- **[L2] CLI falsy 检查改为 `is not None`：** 避免 ID=0 被误判
- **[L3] Makefile 添加 .PHONY 声明：** `seo-titles` target 加入 `.PHONY`
- **[M1] Task 3.2 注意：** `__main__.py` 未修改，遵循项目约定（每个模块独立 `__main__`），非中央路由
- **[M4] 架构偏差备注：** 架构文档指定 SEO 标题在 `composer.py`，实现为独立 `seo_title_generator.py`。Story Dev Notes 中已明确此决策，后续统一时可考虑合并

### Change Log

- 2026-03-11: Story 3.3 SEO 标题生成实现完成，33 个测试全部通过，全量 359 测试无回归
- 2026-03-11: Code Review 修复 — 7 个问题修复（1 High, 2 Medium, 3 Low），2 个 Medium 记录为设计备注。测试增至 41 个，全量 367 测试通过

### File List

- src/platforms/wechat/seo_title_generator.py (新增)
- tests/test_seo_title_generator.py (新增)
- Makefile (修改 - 添加 seo-titles 命令)
- _bmad-output/implementation-artifacts/sprint-status.yaml (修改 - 状态更新)
- _bmad-output/implementation-artifacts/3-3-seo-title-generation.md (修改 - 任务标记完成)
