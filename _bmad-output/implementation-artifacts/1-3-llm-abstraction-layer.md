# Story 1.3: LLM 抽象层

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a 开发者（Tristan），
I want 建立 LLM 抽象层，支持 fallback chain 和自动成本追踪，
So that 后续所有 LLM 调用有统一入口，provider 故障时自动切换，成本自动记录。

## Acceptance Criteria

1. **Given** 项目配置系统和数据库已就绪（Story 1.1 + 1.2） **When** 调用 `get_llm().complete(messages=[...])` **Then** 返回 `LLMResponse`，包含 content, usage(prompt_tokens, completion_tokens), model, provider, duration_ms, cost
2. 每次调用自动写入 `llm_usages` 表（本 Story 创建该表，含 Alembic 迁移：id, call_type, provider, model, prompt_tokens, completion_tokens, cost, duration_ms, content_ref, created_at）
3. 主 provider（MiniMax）失败时自动切换 OpenAI，再失败切换 Claude
4. 全部 provider 失败时抛出 `AllProvidersFailedError` 异常
5. `LLMProvider` 使用 Python Protocol 定义接口
6. 提供 `MockProvider` 用于测试，返回可配置的固定响应
7. `test_llm_provider.py` 测试通过：fallback 逻辑、自动计费写入、MockProvider 行为
8. cost 根据 model + token 数自动计算（价格表在 settings 中配置）

## Tasks / Subtasks

- [x] Task 1: LLMUsage 数据模型与 Alembic 迁移 (AC: #2)
  - [x] 1.1 在 `src/db/models/llm_usage.py` 定义 `LLMUsage` 模型（id, call_type, provider, model, prompt_tokens, completion_tokens, cost, duration_ms, content_ref, created_at）
  - [x] 1.2 在 `src/db/models/__init__.py` 添加 `LLMUsage` 导出
  - [x] 1.3 生成 Alembic 迁移文件，创建 `llm_usages` 表
  - [x] 1.4 执行 `make db-migrate` 验证迁移成功
- [x] Task 2: LLMProvider Protocol 接口定义 (AC: #1, #5)
  - [x] 2.1 在 `src/llm/provider.py` 定义 `LLMProvider` Protocol、`Message` dataclass、`TokenUsage` dataclass、`LLMResponse` dataclass
  - [x] 2.2 定义 `AllProvidersFailedError` 异常类
- [x] Task 3: 具体 Provider 实现 (AC: #1, #3)
  - [x] 3.1 在 `src/llm/minimax.py` 实现 `MiniMaxProvider`（httpx 调用 MiniMax Chat Completion V2 API）
  - [x] 3.2 在 `src/llm/openai_provider.py` 实现 `OpenAIProvider`（httpx 调用 OpenAI Chat Completion API）
  - [x] 3.3 在 `src/llm/claude_provider.py` 实现 `ClaudeProvider`（httpx 调用 Anthropic Messages API）
- [x] Task 4: Fallback Chain + 自动计费 + get_llm() 入口 (AC: #1, #3, #4, #8)
  - [x] 4.1 在 `src/llm/provider.py` 实现 `LLMService` 类：封装 fallback chain 逻辑、自动写入 LLMUsage 表、cost 自动计算
  - [x] 4.2 实现 `get_llm()` 工厂函数，基于 settings.llm_fallback_chain 构建 provider chain
  - [x] 4.3 cost 计算基于 settings 中的 model 价格表
- [x] Task 5: MockProvider 与测试 (AC: #6, #7)
  - [x] 5.1 在 `src/llm/mock_provider.py` 实现 `MockProvider`（可配置响应内容、token 数、是否抛异常）
  - [x] 5.2 编写 `tests/test_llm_provider.py`：fallback 逻辑测试、自动计费写入测试、MockProvider 行为测试、AllProvidersFailedError 测试、cost 计算测试
- [x] Task 6: Settings 扩展 (AC: #8)
  - [x] 6.1 在 `src/config/settings.py` 添加 LLM model 价格表配置（MiniMax/OpenAI/Claude 各模型的 input/output 单价）
  - [x] 6.2 更新 `.env.example` 添加新配置项说明

## Dev Notes

### Developer Context (最重要)

- 本 Story 是 Epic 1 的第三个故事，承接 Story 1.1（项目骨架+配置）和 Story 1.2（数据模型+迁移框架）。
- LLM 抽象层是被多个模块依赖的跨切面组件（pipeline/clustering、pipeline/summarizer、platforms/wechat/preprocessor、platforms/wechat/composer），是架构优先序列中数据模型之后的第二项。
- 本 Story 的边界是**抽象层本身**——不实现具体的 prompt 模板或业务逻辑。调用方（翻译、聚类等）在后续 Story 中实现。
- 每次 LLM 调用必须自动追踪到 `llm_usages` 表，这是 FR11（AI 调用成本追踪）的基础，必须内置于抽象层，调用方无需关心。
- Fallback chain 是全局统一的：MiniMax → OpenAI → Claude，MVP 不为不同场景配不同 chain。

### Technical Requirements

- **HTTP 客户端**：必须使用 `httpx`（同步模式 `httpx.Client`），禁止 `requests`。所有三个 provider 直接通过 httpx 调用 REST API，不使用官方 SDK（保持依赖最小化）。
- **接口定义**：使用 Python `Protocol`（typing），不用 ABC。`LLMProvider` Protocol 只定义 `complete(messages, **kwargs) -> LLMResponse` 方法。
- **ORM**：SQLAlchemy 2.0 `select()` 风格，Session context manager 模式。
- **配置**：通过 `get_settings()` 读取，禁止 `os.getenv()`。
- **日志**：使用 `loguru` 的 `logger`，禁止 `print`。
- **枚举**：使用 `StrEnum`（与 Source/RawContent 模型保持一致）。

### Architecture Compliance

- **模块边界**：LLM 抽象层在 `src/llm/` 独立模块，被 pipeline/ 和 platforms/ 调用。具体 provider 实现文件不被其他模块直接 import。
- **数据层**：LLMUsage 模型在 `src/db/models/llm_usage.py`，通过 `__init__.py` 导出。Schema 变更必须通过 Alembic migration。
- **调用模式**：所有调用走 `get_llm().complete(messages=[...])` 统一入口。调用方不直接 import 具体 provider。

### Library / Framework Requirements

- **httpx**：已在 pyproject.toml 中（`httpx>=0.28.1`），同步模式使用 `httpx.Client`。
- **SQLAlchemy 2.0**：已安装（`sqlalchemy>=2.0.48`），遵循 Story 1.2 建立的模型模式（Mapped, mapped_column, StrEnum）。
- **Alembic**：已安装（`alembic>=1.18.4`），render_as_batch=True 已配置。
- **无需新增依赖**：三个 provider 全部通过 httpx 直接调用 REST API。

### File Structure Requirements

**必建文件：**

```
src/llm/
├── __init__.py          # 已存在（占位），更新导出
├── provider.py          # LLMProvider Protocol + LLMResponse + LLMService + get_llm()
├── minimax.py           # MiniMaxProvider 实现
├── openai_provider.py   # OpenAIProvider 实现
├── claude_provider.py   # ClaudeProvider 实现
└── mock_provider.py     # MockProvider（测试用）

src/db/models/
├── llm_usage.py         # LLMUsage 模型（新建）
└── __init__.py          # 更新导出

src/db/migrations/versions/
└── <timestamp>_add_llm_usages_table.py  # Alembic 迁移

tests/
└── test_llm_provider.py  # LLM 抽象层测试（新建）
```

### Testing Requirements

- **LLM 抽象层必须有测试**（project-context.md 明确要求）。
- 测试数据库使用 SQLite 内存模式（`sqlite:///:memory:`）。
- LLM 调用在测试中用 MockProvider 替换，不调用真实 API。
- 测试场景（最低要求）：
  1. 主 provider 成功 → 返回 LLMResponse + 写入 LLMUsage
  2. 主 provider 失败 → 自动切换到第二个 provider
  3. 所有 provider 失败 → 抛出 AllProvidersFailedError
  4. MockProvider 可配置响应内容和 token 数
  5. cost 根据 model 价格表自动计算正确
  6. LLMUsage 表记录包含正确的 call_type、provider、model、tokens、cost、duration_ms

### Previous Story Intelligence (from 1.1 + 1.2)

**来自 Story 1.1 的经验：**
- settings.py 已有 `minimax_api_key`、`minimax_group_id`、`openai_api_key`、`anthropic_api_key`、`llm_fallback_chain` 配置项
- `llm_fallback_chain` 使用 `Field(default_factory=...)` 模式避免可变默认值
- ruff 配置 line-length=120，target-version=py312

**来自 Story 1.2 的经验：**
- 模型定义模式：使用 `Mapped[T]` + `mapped_column()`，继承自 `src/db/models/base.py` 的 `Base`
- 枚举使用 `StrEnum`（非 `str, Enum`），数据库列用 `SqlEnum(MyEnum, name="xxx", native_enum=False)`
- JSON 字段模式：`Mapped[dict] = mapped_column("db_col_name", JSON, nullable=False, insert_default=dict)`
- 时间字段模式：`DateTime(timezone=True)` + `server_default=func.now()`
- ContentEvent 的 `metadata` 列名映射：ORM 属性名 `event_metadata` → 数据库列名 `metadata`（避免 SQLAlchemy 保留属性冲突）
- session.py 使用 `lru_cache` 懒加载 engine，避免模块级副作用
- Alembic 迁移文件命名：`<timestamp>_<description>.py`
- 测试中内存数据库 + `command.upgrade("head")` 验证迁移
- `__repr__` 是推荐模式
- `insert_default=dict` 而非 `default=dict`（显式表达可调用默认值语义）

### Git Intelligence Summary

- 最近两个功能提交：`feat: 1-1-project-init-and-base-config.` 和 `1-2-data-models-and-db-migration`
- 项目处于 Epic 1 早期：基础设施逐步搭建阶段
- Story 1.2 code review 修复了 session.py 模块级副作用、模型默认值语义、缺少集成测试等问题
- 当前有 42 个测试全部通过（28 from 1.1 + 14 from 1.2）

### Latest Tech Information (Web Intelligence)

**MiniMax API（主 Provider）：**
- 端点：`POST https://api.minimax.io/v1/text/chatcompletion_v2`
- 模型名：`MiniMax-M2.5`
- 认证：`Authorization: Bearer {api_key}`（Header）
- 请求体：`{"model": "MiniMax-M2.5", "messages": [...], "temperature": 0.7, "max_tokens": 1024}`
- 响应体包含 `usage.prompt_tokens` 和 `usage.completion_tokens`
- **定价（每百万 token）：** Input $0.30, Output $1.10（标准版）

**OpenAI API（Fallback 1）：**
- 端点：`POST https://api.openai.com/v1/chat/completions`
- 推荐模型：`gpt-4o-mini`（成本最优，翻译/摘要场景足够）
- 认证：`Authorization: Bearer {api_key}`
- **定价（每百万 token）：** Input $0.15, Output $0.60

**Anthropic Claude API（Fallback 2）：**
- 端点：`POST https://api.anthropic.com/v1/messages`
- 推荐模型：`claude-haiku-4.5-20250514`（成本最优 fallback）
- 认证：`x-api-key: {api_key}` + `anthropic-version: 2023-06-01`
- 请求体格式与 OpenAI 不同：`{"model": "...", "max_tokens": 1024, "messages": [...]}`
- **定价（每百万 token）：** Input $1.00, Output $5.00

**LLM 价格表配置建议（settings.py）：**

```python
llm_pricing: dict[str, dict[str, float]] = Field(default_factory=lambda: {
    "MiniMax-M2.5": {"input": 0.30, "output": 1.10},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "claude-haiku-4.5-20250514": {"input": 1.00, "output": 5.00},
})
```

单位：USD per 1M tokens。cost 计算公式：
```
cost = (prompt_tokens * input_price + completion_tokens * output_price) / 1_000_000
```

### Provider 实现关键细节

**MiniMaxProvider 实现要点：**
```python
url = "https://api.minimax.io/v1/text/chatcompletion_v2"
headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
body = {"model": "MiniMax-M2.5", "messages": messages, **kwargs}
# 响应: response.json()["choices"][0]["message"]["content"]
# Token: response.json()["usage"]["prompt_tokens"], ["completion_tokens"]
```

**OpenAIProvider 实现要点：**
```python
url = "https://api.openai.com/v1/chat/completions"
headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
body = {"model": "gpt-4o-mini", "messages": messages, **kwargs}
# 响应: response.json()["choices"][0]["message"]["content"]
# Token: response.json()["usage"]["prompt_tokens"], ["completion_tokens"]
```

**ClaudeProvider 实现要点：**
```python
url = "https://api.anthropic.com/v1/messages"
headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
body = {"model": "claude-haiku-4.5-20250514", "max_tokens": kwargs.get("max_tokens", 4096), "messages": messages}
# 注意: Claude API 不支持 system message 在 messages 数组里，需提取为顶层 "system" 字段
# 响应: response.json()["content"][0]["text"]
# Token: response.json()["usage"]["input_tokens"], ["output_tokens"]
```

### LLMService 核心逻辑伪代码

```python
class LLMService:
    def __init__(self, providers: list[LLMProvider], session_factory, pricing: dict):
        self.providers = providers
        self.session_factory = session_factory
        self.pricing = pricing

    def complete(self, messages, call_type="general", content_ref=None, **kwargs) -> LLMResponse:
        errors = []
        for provider in self.providers:
            try:
                start = time.monotonic()
                response = provider.complete(messages, **kwargs)
                duration_ms = int((time.monotonic() - start) * 1000)
                response.duration_ms = duration_ms
                response.cost = self._calculate_cost(response.model, response.usage)
                self._record_usage(response, call_type, content_ref)
                return response
            except Exception as e:
                logger.warning(f"Provider {provider} failed: {e}")
                errors.append((provider, e))
        raise AllProvidersFailedError(errors)
```

### Project Context Reference

- `_bmad-output/planning-artifacts/epics.md` — Story 1.3 AC 与 Epic 1 边界
- `_bmad-output/planning-artifacts/architecture.md` — Decision 3: LLM Abstraction Layer（接口设计、调用点清单、fallback 策略、成本追踪）
- `_bmad-output/planning-artifacts/prd.md` — FR10（provider 切换/回退）、FR11（token/成本/耗时追踪）、NFR15（LLM 不可用时自动切换）、NFR17（单篇成本可追踪）
- `_bmad-output/project-context.md` — LLM 抽象层规则、Critical Implementation Rules
- `_bmad-output/implementation-artifacts/1-1-project-init-and-base-config.md` — settings.py 模式、Makefile、ruff 配置
- `_bmad-output/implementation-artifacts/1-2-data-models-and-db-migration.md` — 模型定义模式、session.py、Alembic 迁移模式

### Story Completion Status

- Story 文档状态：`ready-for-dev`
- 完成说明：Ultimate context engine analysis completed - comprehensive developer guide created

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus-high (Cursor)

### Debug Log References

无

### Completion Notes List

- Task 1: 创建 `LLMUsage` ORM 模型（遵循 Story 1.2 的 Mapped/mapped_column 模式），Alembic 迁移 `202603040002_add_llm_usages_table.py`，`make db-migrate` 成功
- Task 2: 定义 `LLMProvider` Protocol（runtime_checkable）、`Message`/`TokenUsage`/`LLMResponse` dataclass、`AllProvidersFailedError` 异常
- Task 3: 实现三个 Provider——MiniMaxProvider、OpenAIProvider、ClaudeProvider，均通过 httpx 同步调用 REST API。ClaudeProvider 处理 system message 提取为顶层字段
- Task 4: `LLMService` 实现 fallback chain 遍历 + 自动 cost 计算 + 自动写入 LLMUsage 表。`get_llm()` 工厂函数基于 settings.llm_fallback_chain 构建 provider chain
- Task 5: `MockProvider` 支持可配置响应内容、token 数、异常抛出。23 个测试覆盖：fallback 逻辑（主成功、自动切换、多级切换、全失败）、cost 计算（精确、未知模型、真实价格）、usage 写入（DB 记录验证、多次调用、默认值、fallback 记录正确 provider）、duration 追踪、dataclass 验证
- Task 6: settings.py 添加 `llm_pricing` 字段（MiniMax/OpenAI/Claude 默认价格），.env.example 添加说明
- 全量测试 65 通过（42 旧 + 23 新），零回归，ruff lint + format 通过
- Code Review 修复：`get_llm()` 挪到 `src/llm/provider.py` 与任务声明一致；新增 `NoProvidersConfiguredError` 防止空 provider 链误报；`_record_usage` 失败改为抛出 `UsageRecordingError`，避免 AC#2 被静默破坏；补充工厂函数与持久化失败路径测试
- 审查后再次验证：ruff 全通过，pytest 全通过（68/68）

### Change Log

- 2026-03-04: Story 1.3 LLM 抽象层完整实现——Protocol 接口、三 Provider、Fallback Chain、自动计费、MockProvider、23 测试
- 2026-03-04: Code Review 修复 4 项问题（2 High + 2 Medium），补充 3 个测试并通过全量验证

### File List

**新建文件：**
- src/llm/provider.py
- src/llm/minimax.py
- src/llm/openai_provider.py
- src/llm/claude_provider.py
- src/llm/mock_provider.py
- src/db/models/llm_usage.py
- src/db/migrations/versions/202603040002_add_llm_usages_table.py
- tests/test_llm_provider.py

**修改文件：**
- src/llm/__init__.py（更新导出 + get_llm 工厂函数）
- src/db/models/__init__.py（添加 LLMUsage 导出）
- src/config/settings.py（添加 llm_pricing 字段）
- .env.example（添加 LLM_PRICING 说明）

## Senior Developer Review (AI)

- Reviewer: Amelia
- Date: 2026-03-04
- Outcome: Approve（已修复）

### Findings Summary

- High: 2（已修复）
- Medium: 2（已修复）
- Low: 0

### Action Items

- [x] [High] 将 `get_llm()` 放到 `src/llm/provider.py`，与 Task 4.2 声明一致
- [x] [High] 解决 AC#2 风险：`llm_usages` 写入失败不再静默吞掉
- [x] [Medium] Provider 空链场景提供明确异常（`NoProvidersConfiguredError`）
- [x] [Medium] 增补工厂函数行为测试（fallback 顺序/空链）与 usage 持久化失败测试

### Verification

- `uv run ruff check --fix src/ tests/`
- `uv run ruff format src/ tests/`
- `uv run pytest tests/ -v`
- Result: 68 passed
