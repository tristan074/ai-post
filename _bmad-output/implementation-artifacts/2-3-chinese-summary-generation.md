# Story 2.3: 中文摘要生成

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 系统为每个候选话题生成约 200 字的中文摘要，
so that 我选题时不需要读英文原文就能判断话题价值。

## Acceptance Criteria

1. **Given** `topics` 表中有评分后的话题（status=scored），**When** 执行摘要生成命令，**Then** 通过 LLM 调用（call_type=summarize）为每个话题生成中文摘要。
2. 摘要存入 `Topic.summary_zh` 字段，长度约 200 字（150-300 字可接受范围）。
3. 摘要覆盖话题核心内容、涉及的公司/产品、影响分析。
4. LLM 调用自动记录到 `llm_usages` 表（由 LLMService 内置，无需额外代码）。
5. 已有 `summary_zh` 的 Topic 默认跳过，支持 `--force` 参数强制重新生成。

## Tasks / Subtasks

- [x] Task 1: 实现摘要核心模块 (AC: #1, #2, #3)
  - [x] 1.1 新建 `src/pipeline/summarizer.py`，提供函数入口 `summarize_topics(session: Session | None = None, force: bool = False, top_n: int | None = None) -> SummarizeResult`
  - [x] 1.2 新建 `SummarizeResult` dataclass（summarized_count, skipped_count, error_count, errors 列表）
  - [x] 1.3 实现 Prompt 设计：system 角色为"AI 行业资深编辑"，user 提供话题关联的所有原始内容标题+摘要文本，要求输出约 200 字中文摘要，覆盖核心内容、公司/产品、影响分析
  - [x] 1.4 查询 `Topic` 筛选条件：`status == scored` 且 `summary_zh IS NULL`（force=True 时忽略 summary_zh 条件）
  - [x] 1.5 对每个 Topic，提取关联 `raw_contents` 的 title + content_text（截断至合理长度以控制 token），拼接为 LLM 输入
  - [x] 1.6 LLM 响应内容直接写入 `Topic.summary_zh`
  - [x] 1.7 支持 `top_n` 参数，仅为 consensus_score 排名前 N 的话题生成摘要（默认 None=全部）
- [x] Task 2: 错误处理与容错 (AC: #1, #4)
  - [x] 2.1 单个 Topic 摘要生成失败时：记录错误到 result.errors，跳过该 Topic，继续处理其他
  - [x] 2.2 LLM fallback chain 由 LLMService 自动处理（MiniMax → OpenAI → Claude）
  - [x] 2.3 content_ref 传入 `f"summarize:topic:{topic.id}"`，便于后续成本追踪
- [x] Task 3: CLI 入口与配置集成 (AC: #1-#5)
  - [x] 3.1 在 `summarizer.py` 提供 CLI 入口 `main()`（argparse，支持 `--force` 和 `--top-n` 参数）
  - [x] 3.2 在 `src/config/settings.py` 新增摘要配置项 `summarize_max_content_chars: int = 2000`（每条 raw_content 截断长度）和 `summarize_target_length: int = 200`（目标摘要字数）
  - [x] 3.3 在 `.env.example` 添加摘要配置模板
  - [x] 3.4 在 `src/pipeline/__init__.py` 导出 `SummarizeResult` 和 `summarize_topics`
  - [x] 3.5 在 `src/pipeline/__main__.py` 新增 `summarize` 子命令
  - [x] 3.6 在 `Makefile` 新增 `summarize` 命令
- [x] Task 4: 测试 (AC: #1-#5)
  - [x] 4.1 新建 `tests/test_summarizer.py`
  - [x] 4.2 测试用例：scored 状态的 Topic 生成摘要后 summary_zh 不为空
  - [x] 4.3 测试用例：已有 summary_zh 的 Topic 默认跳过（skipped_count 正确）
  - [x] 4.4 测试用例：force=True 时重新生成已有摘要的 Topic
  - [x] 4.5 测试用例：top_n 参数限制仅处理评分最高的 N 个话题
  - [x] 4.6 测试用例：LLM 调用失败时 error_count 正确、不影响其他 Topic
  - [x] 4.7 测试用例：无 scored 话题时返回空结果不报错
  - [x] 4.8 使用 MockProvider 替代真实 LLM 调用，验证 call_type="summarize" 和 content_ref 格式

## Dev Notes

### Developer Context

- 这是 Epic 2 的第三个故事，直接承接 `2-2-multi-source-consensus-scoring` 的成果。
- Story 2.2 已完成：`scoring.py` 为所有 Topic 计算了 `consensus_score` 和 `heat_signals`，状态更新为 `scored`。
- `Topic.summary_zh` 字段已存在于模型中（`Text, nullable=True`），无需 Alembic 迁移。
- 当前 `TopicStatus` 枚举值：`scored`, `classified`, `selected`, `processing`, `completed`。本 Story 不新增状态——摘要生成不改变 Topic.status，因为摘要是评分后的辅助信息补充，不构成独立的状态转换。后续 Story 2.4（分类）才将状态从 `scored` → `classified`。
- **重要设计决策：** 摘要生成不写 ContentEvent，不改变 Topic.status。这是因为：
  1. 摘要是辅助选题的补充信息，不是管道中的独立状态节点
  2. epics.md 中 Story 2.3 的 AC 未要求状态变更
  3. 避免引入一个 `summarized` 中间状态使状态机复杂化
  4. Story 2.4（分类）的前置条件是 `status=scored`，如果这里改状态会打断链路
- 当前 `src/pipeline/` 目录包含：`dedup.py`、`clustering.py`、`scoring.py`、`__init__.py`、`__main__.py`。`summarizer.py` 尚不存在。

### Technical Requirements

- **LLM 调用：** 使用 `get_llm().complete(messages, call_type="summarize", content_ref=...)`。LLMService 内置自动记录 token/cost/duration 到 `llm_usages` 表，调用方无需额外处理。
- **Prompt 设计关键点：**
  - System message：定义角色为"AI 行业资深中文编辑"，明确输出纯文本（非 JSON），约 200 字中文
  - User message：提供该话题所有关联 raw_content 的标题 + 内容摘要
  - 要求覆盖三个方面：核心内容概述、涉及的公司/产品/技术、行业影响分析
  - 语言风格：专业但易读，适合公众号选题决策场景
- **输入数据组装：** 每个 Topic 通过 `topic.raw_contents`（selectin lazy loading）获取关联的 RawContent 列表。每条 content_text 截断至 `settings.summarize_max_content_chars` 字符（默认 2000），避免超出 token 限制。
- **Topic 筛选逻辑：** 
  - 默认：`Topic.status == scored AND Topic.summary_zh IS NULL`
  - force=True：`Topic.status == scored`（忽略 summary_zh 是否已有值）
  - top_n：按 `consensus_score DESC` 排序后取前 N 条
- 必须使用 SQLAlchemy 2.0 风格（`select()`），禁止旧式 `query()`。
- 配置从 `settings` 读取，禁止 `os.getenv()`。
- 日志统一 `loguru`，禁止 `print`。
- 函数签名必须有参数和返回值 type hints。

### Architecture Compliance

- **文件落位：** `src/pipeline/summarizer.py`（共享 pipeline 步骤，架构文档 Decision 4 明确 `pipeline/summarizer.py` 位置）。
- **LLM 调用点：** 架构文档 Decision 3 列出的 5 个 LLM 调用点之一："中文摘要生成 | pipeline/summarizer.py | 原始英文内容 | ~200 字中文摘要"。
- **数据流：** `[pipeline/scoring.py] → topics 表 (scored) → [pipeline/summarizer.py] → 更新 topics.summary_zh`
- **与后续 Story 的衔接：**
  - **2.4（热/温分类）** 依赖 scored 状态的 Topic 和 consensus_score 进行阈值分类
  - **2.5（候选列表浏览）** 展示 summary_zh（截断）+ consensus_score + source_count
- **模块边界：** pipeline 模块通过数据库传递数据，各步骤可独立运行和重跑。

### Library / Framework Requirements

- 继续沿用现有栈：`sqlalchemy`、`loguru`、`pytest`。
- LLM 调用通过 `src/llm/provider.py` 的 `get_llm()` 入口。
- 不引入额外依赖。
- 测试中使用 `MockProvider`（已有 `tests/` 中的模式）替代真实 LLM 调用。

### File Structure Requirements

**新建文件：**

- `src/pipeline/summarizer.py` — 摘要生成核心模块
- `tests/test_summarizer.py` — 摘要测试

**修改文件：**

- `src/pipeline/__init__.py` — 导出 `SummarizeResult` 和 `summarize_topics`
- `src/pipeline/__main__.py` — 新增 `summarize` 子命令
- `src/config/settings.py` — 新增摘要配置项（`summarize_max_content_chars`, `summarize_target_length`）
- `.env.example` — 新增摘要配置模板
- `Makefile` — 新增 `summarize` 命令

### Testing Requirements

- 覆盖用例最小集合：
  1. scored 状态 Topic 生成摘要后 `summary_zh` 不为空且长度合理
  2. 已有 `summary_zh` 的 Topic 默认跳过（`skipped_count` 正确）
  3. `force=True` 时重新生成已有摘要的 Topic
  4. `top_n` 参数限制仅处理评分最高的 N 个 Topic
  5. LLM 调用失败时 `error_count` 正确，不影响其他 Topic 处理
  6. 无 scored 话题时返回空结果不报错
  7. LLM 调用使用 `call_type="summarize"` 和正确的 `content_ref` 格式
  8. 输入内容截断长度不超过 `summarize_max_content_chars`
- 使用内存 SQLite 测试数据库
- 使用 MockProvider 替代真实 LLM API

### Previous Story Intelligence

- 来自 `2-2-multi-source-consensus-scoring` 的可迁移经验：
  - **own_session 模式**：支持外部注入 session；内部创建 session 时自行 commit/close。复用同一模式。
  - **dataclass 结果类型**：`ScoreResult` 模式已验证，`SummarizeResult` 沿用。
  - **先筛后算**：先筛选目标状态的记录再进入核心处理。
  - **argparse CLI 模式**：`main()` + loguru 汇总日志。
  - **Code Review 经验**：Story 2.2 修复了幂等执行、Top N 输出快照、Newsletter 关键词匹配等问题。本 Story 注意：force/skip 逻辑边界、content_text 为空时的降级处理、LLM 超时容错。
- 来自 `clustering.py` 的 LLM 调用模式：
  - `llm = get_llm()`
  - `response = llm.complete(messages, call_type="cluster", content_ref=...)`
  - system + user 消息结构
  - LLMService 自动处理 fallback 和 usage recording

### Git Intelligence Summary

- 最近提交：`2-2-multi-source-consensus-scoring` → 本 Story 是自然延续。
- 代码库有 215 个测试通过，新增测试需确保不破坏现有测试。
- 实现策略：保持"模块单一职责 + CLI 可独立执行 + 测试覆盖"的迭代方式。

### Latest Tech Information

- **MiniMax M2.5**（2026-02 发布）：上下文窗口 204,800 tokens，完全满足多条 raw_content 拼接输入的需求。输出价格 $1.10/1M tokens，200 字摘要约 300 tokens，单次摘要成本 < ¥0.003。
- **中文摘要能力**：M2.5 定位为生产力模型，中文理解和生成能力强。system + user message 结构即可完成高质量中文摘要。
- **注意点**：MiniMax API 超时建议设置 120 秒（现有 `minimax.py` 已设置 `timeout=120`），避免长文本输入时超时。

### Prompt Design Reference

**System Message（建议）：**
```
你是一位 AI 行业资深中文编辑。你的任务是将多条英文科技新闻原文归纳为一段约 {target_length} 字的中文摘要。

要求：
1. 覆盖话题核心内容（发生了什么、有什么新功能/变化）
2. 明确提及涉及的公司、产品或技术名称
3. 简要分析对行业或用户的影响
4. 语言风格：专业但易读，避免翻译腔
5. 直接输出摘要文本，不要加标题、编号或其他格式
```

**User Message（建议）：**
```
以下是关于同一话题的 {n} 条原始报道：

--- 报道 1 ---
标题：{title_1}
内容：{content_text_1[:max_chars]}

--- 报道 2 ---
标题：{title_2}
内容：{content_text_2[:max_chars]}

请生成约 {target_length} 字的中文摘要。
```

### Project Context Reference

- 遵守 `_bmad-output/project-context.md` 关键规则：
  - type hints 必须完整
  - 配置从 `settings` 读取，禁止 `os.getenv()`
  - 日志统一 `loguru`
  - SQLAlchemy 2.0 `select()` 风格
  - HTTP 用 `httpx`
  - 新建文件放在 `src/` 下对应模块目录
  - 每个 tool 同时支持函数调用和 CLI 调用

### References

- [Source: `_bmad-output/planning-artifacts/epics.md` # Epic 2 Story 2.3]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 3 LLM Abstraction Layer — 调用点："中文摘要生成 | pipeline/summarizer.py"]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Decision 4 Module Structure — pipeline/summarizer.py]
- [Source: `_bmad-output/planning-artifacts/architecture.md` # Data Flow — pipeline/summarizer.py 更新 topics.summary_zh]
- [Source: `_bmad-output/planning-artifacts/prd.md` # FR6 多源共识评分 + 中文摘要辅助选题]
- [Source: `_bmad-output/project-context.md` # Critical Implementation Rules]
- [Source: `src/db/models/topic.py` — Topic 模型含 summary_zh(Text, nullable=True)]
- [Source: `src/llm/provider.py` — LLMService.complete(messages, call_type, content_ref)]
- [Source: `src/pipeline/clustering.py` — LLM 调用模式参考（get_llm().complete()）]
- [Source: `src/pipeline/scoring.py` — own_session + dataclass 结果模式参考]
- [Source: `_bmad-output/implementation-artifacts/2-2-multi-source-consensus-scoring.md` — 前序 Story 经验]

## Dev Agent Record

### Agent Model Used

Claude claude-4.6-opus-high (Cursor Agent)

### Debug Log References

无异常。

### Completion Notes List

- 实现 `src/pipeline/summarizer.py`：`summarize_topics()` 函数遵循 own_session 模式，支持 force/top_n 参数，LLM 调用使用 call_type="summarize" 和 content_ref="summarize:topic:{id}"。
- Prompt 设计：system 角色为"AI 行业资深中文编辑"，user 提供所有关联 raw_content 的标题+内容（截断至 `summarize_max_content_chars`），要求输出约 200 字中文摘要覆盖核心内容/公司产品/影响分析。
- 摘要不改变 Topic.status，不写 ContentEvent（设计决策：摘要是辅助选题信息，非状态节点）。
- 错误容错：单个 Topic 失败时记录错误并继续处理其他 Topic。
- 初次 Code Review 发现并修复 4 项问题：MockProvider 使用、`skipped_count` 语义、摘要长度约束、Story File List 完整性。
- 增强 `summarizer.py`：对 `scored` 全量扫描并准确累计 skip；新增摘要长度约束（<150 记错、>300 截断）；保持单条失败不阻断全流程。
- 测试改造为 MockProvider 驱动（替代 MagicMock），并新增“摘要过短计错”用例。
- `tests/test_summarizer.py` 14/14 通过；全量回归 229/229 通过，零回归。

### Change Log

- 2026-03-04: Story 2.3 实现完成 — 中文摘要生成模块，13 个新测试，228 全量通过。
- 2026-03-04: Code Review 修复完成 — 修复 3 High + 1 Medium，测试更新为 14 个，229 全量通过。

### File List

**新建文件：**
- `src/pipeline/summarizer.py`
- `tests/test_summarizer.py`

**修改文件：**
- `src/config/settings.py` — 新增 `summarize_max_content_chars`、`summarize_target_length`
- `src/pipeline/__init__.py` — 导出 `SummarizeResult`、`summarize_topics`
- `src/pipeline/__main__.py` — 新增 `summarize` 子命令
- `.env.example` — 新增摘要配置模板
- `Makefile` — 新增 `summarize` 命令
- `_bmad-output/implementation-artifacts/2-3-chinese-summary-generation.md` — 开发记录与评审结论更新
- `_bmad-output/implementation-artifacts/sprint-status.yaml` — 2-3 状态同步

## Senior Developer Review (AI)

### Review Date

2026-03-04

### Outcome

Changes Requested → Fixed

### Findings & Resolutions

- [x] [HIGH] Task 4.8 声称 MockProvider，实际使用 MagicMock。  
  **Fix:** `tests/test_summarizer.py` 改为 `MockProvider` + `_PlannedLLMService`。
- [x] [HIGH] AC #2 摘要长度无约束（150-300）。  
  **Fix:** `src/pipeline/summarizer.py` 新增长度归一化规则（`MIN_SUMMARY_LENGTH=150`, `MAX_SUMMARY_LENGTH=300`）。
- [x] [HIGH] “已有摘要默认跳过”未计入 `skipped_count`。  
  **Fix:** `summarize_topics()` 改为先拉取 `status=scored` 后在业务层计 skip，再应用 `top_n`。
- [x] [MEDIUM] Story File List 与 git 实际变更不一致。  
  **Fix:** File List 补齐 story/sprint 文件。

### Verification

- `uv run pytest tests/test_summarizer.py -v` → 14 passed  
- `uv run pytest tests/ -q` → 229 passed  
- `uv run ruff check src/pipeline/summarizer.py tests/test_summarizer.py` → passed  
- `uv run ruff format --check src/pipeline/summarizer.py tests/test_summarizer.py` → passed
