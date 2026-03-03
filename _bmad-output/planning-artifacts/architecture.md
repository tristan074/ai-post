---
stepsCompleted: [1, 2, 3, 4, 5, 6, 7, 8]
lastStep: 8
status: 'complete'
completedAt: '2026-03-03'
inputDocuments: ['_bmad-output/planning-artifacts/prd.md', '_bmad-output/planning-artifacts/research/domain-海外AI优质消息源调研-research-2026-03-01.md', '_bmad-output/project-context.md']
workflowType: 'architecture'
project_name: 'ai-post'
user_name: 'Tristan'
date: '2026-03-03'
---

# Architecture Decision Document

_This document builds collaboratively through step-by-step discovery. Sections are appended as we work through each architectural decision together._

## Project Context Analysis

### Requirements Overview

**功能需求分析（45 FR）：**

| 类别 | FR 数量 | 架构含义 |
|------|---------|---------|
| 消息源管理（FR1-4） | 4 | 统一抓取接口 + YAML 配置驱动 + 数据归一化 + 跨源去重 |
| 选题智能（FR5-8） | 4 | NLP 话题聚类 + 多源共识评分算法 + 热/温分流 |
| 内容加工（FR9-16） | 8 | LLM 多步骤管道 + LLM 抽象层 + AI 浓度检测 + 播客/视频转文字 |
| 内容审核与管理（FR17-22） | 6 | CLI 交互式审核 + 温内容库 CRUD |
| 公众号发布（FR23-27） | 5 | 微信 API 集成 + 定时发布 + 三波报道关联 |
| 抖音管道（FR28-36） | 9 | TTS + 视频生成 + Playwright 发布（Phase 2） |
| 数据追踪（FR37-38） | 2 | 内容生命周期状态机 + 来源溯源 |
| 平台分析（FR43-45） | 3 | 微信后台数据抓取（Phase 2+） |
| 运营支持（FR39-42） | 4 | 非技术用户界面（Phase 3+） |

**MVP 范围（Phase 1）：** FR1-27 + FR37-38 = 31 个 FR，聚焦公众号管道端到端跑通。

**非功能需求（架构驱动型）：**

| NFR 类别 | 关键约束 | 架构影响 |
|---------|---------|---------|
| 时效性 | 触发层→速报 ≤30min（p95）；发现层刷新 ≤30min | 管道延迟预算分配；触发层需高优先级处理路径 |
| 集成可靠性 | 单源失败不影响其他；LLM 不可用时自动切换 provider | 源级隔离 + LLM fallback chain |
| 成本控制 | AI API 月度 ≤200 元预警；消息源增量 ≤$15/月 | LLM 调用自动计费 + 成本聚合查询 |
| 可观测性 | 各源抓取成功率可查；连续 3 次失败告警；管道各阶段耗时追踪 | 结构化日志 + 状态表 + 告警逻辑 |
| 平台合规 | AI 文本浓度 <20%；遵守 robots.txt/ToS；来源标注 | 浓度检测工具 + 源归属元数据 |
| 安全 | API Key 走 .env；日志脱敏；browser context 不入 git | pydantic-settings 统一管理 |

### Scale & Complexity

- **主要领域：** CLI Tool / 自动化数据管道
- **复杂度：** 中等 — 多源整合 + 多步 LLM 加工 + 外部 API 集成（微信），但单用户、无并发、无实时 UI
- **预估架构组件：** ~12 个核心模块

### Technical Constraints & Dependencies

**外部依赖：**

| 依赖 | 类型 | 风险 |
|------|------|------|
| 消息源 RSS/API | 数据输入 | 各源独立，单点失败可隔离 |
| MiniMax / OpenAI / Claude API | AI 加工 | LLM 抽象层 + fallback chain |
| 微信公众号 API | 发布输出 | 单点依赖，需错误保留重试 |
| RSSHub（Tier 2 Twitter/X） | 数据输入 | 自部署 Docker，稳定性自控 |
| YouTube Transcript API | 数据输入 | 开源免费，风险低 |

### Cross-Cutting Concerns

1. **LLM 调用追踪** — 贯穿翻译、评分、聚类、浓度检测、标题生成等 6+ 环节，每次调用需记录 token/cost/duration
2. **内容生命周期状态管理** — 一条内容从"抓取"到"发布"经历 7+ 状态变更，需要统一的状态机设计
3. **错误处理与重试** — 所有外部调用（RSS 抓取、LLM API、微信 API）需统一的重试/fallback 策略
4. **配置管理** — 消息源配置（YAML）、AI 模型配置、发布平台配置、环境变量，需要清晰的分层
5. **跨源数据归一化** — RSS、API、网页抓取三种模式的数据必须统一为同一 schema 后存库
6. **来源溯源** — 每条发布内容需追溯到原始 URL + 原始源类型 + 翻译源选择原因

### Architecture Deviations from PRD

基于架构分析，以下决策覆盖或重新组织了 PRD 中的描述：

| 偏差点 | PRD 描述 | 架构决策 | 理由 |
|--------|---------|---------|------|
| 管道分层 | 翻译和发布混在一起描述 | 拆分为：预处理（翻译）→ 素材库 → 平台加工 → 发布 | 翻译是平台无关的预处理，产出共享素材；加工是平台相关的二次处理 |
| 分流点 | 未明确 | 预处理产出素材后按平台分流 | 素材是共享资产，不同平台对同一素材做不同加工 |
| 审核步骤 | 独立审核步骤 | 加工含 human-in-the-loop 时审核内嵌；纯自动管道可设轻量确认点 | 避免冗余步骤，公众号管道追求全自动 |
| 双入口约束 | 每个 tool 需函数+CLI 双入口 | MVP 不强制，后续按需迭代 | 先跑通再优化 |
| 技术栈归属 | PRD 中指定了具体技术选型 | 技术栈由架构师根据需求约束确定，PRD 技术描述视为参考输入 | 职责分离：PRD 定义"要什么"，架构定义"怎么做" |

## Starter Template Evaluation

### Primary Technology Domain

Python CLI Tool / 自动化数据管道 — 不适用前端脚手架模板。

### Starter Options Considered

| 选项 | 评估 | 结论 |
|------|------|------|
| cookiecutter-pypackage | 通用 Python 包模板，不含数据管道/LLM 模式 | 不适用 |
| copier-python | 类似 cookiecutter，偏库开发 | 不适用 |
| 手动初始化 | uv init + 逐步搭建项目结构 | **推荐** |

### Selected Approach: 手动初始化

**理由：**
- 项目架构（三层消息源 + LLM 管道 + 多平台发布）高度定制化，没有现成模板能覆盖
- 技术栈已确定，uv + pyproject.toml 即可完成依赖管理初始化
- 项目结构由后续架构决策驱动，不应由模板预设

**初始化命令：**

```bash
uv init ai-post --python 3.12
cd ai-post
uv add sqlalchemy alembic httpx pydantic-settings loguru
uv add --dev ruff pytest
```

**基础工具链决策：**

| 工具 | 选择 | 理由 |
|------|------|------|
| 包管理 | uv | 快速、lockfile 可复现 |
| Lint + Format | ruff | 替代 black + isort + flake8，单工具覆盖 |
| 测试 | pytest | Python 事实标准 |
| ORM | SQLAlchemy 2.0 | 支持 SQLite → PostgreSQL 迁移路径 |
| 迁移 | Alembic（render_as_batch=True） | SQLite 兼容 |
| HTTP | httpx | 同步/异步统一，替代 requests |
| 配置 | pydantic-settings | 类型安全的 .env 管理 |
| 日志 | loguru | 零配置结构化日志 |
| 数据库 | SQLite（data/ai-post.db） | MVP 单用户场景足够 |
| 开发入口 | Makefile | make setup / make lint / make test / make db-migrate |

**Note:** 项目目录结构将在下一步 Architecture Decisions 中根据管道架构确定。

## Core Architectural Decisions

### Decision 1: Pipeline Architecture（管道架构）

**核心管道模型：**

```
[阶段1: 采集]              → 原始内容入库（共享）
  消息源抓取（RSS/API/Web）
  ↓
[阶段2: 初筛]              → 候选话题池（共享）
  跨源去重 → 话题聚类(LLM) → 多源共识评分
  + 生成中文摘要(LLM)辅助选题
  ↓
[阶段3: 分类]              → 热/温分流（共享）
  热内容（当天必发）→ 候选池
  温内容（高价值留存）→ 内容库（按需取用时触发后续流程）
  ↓
═══════════════ 平台分流点 ═══════════════
  ↓                              ↓
[公众号管道]                [抖音管道（Phase 2）]
  ↓                              ↓
选题（为公众号选）          选题（为抖音选）
  ↓                              ↓
预处理（翻译润色）          预处理（摘要+脚本）
  ↓ (可能 human review)         ↓ (human in the loop)
加工（SEO标题+排版+点评）   加工（TTS+视频）
  ↓                              ↓
确认发布                    确认发布
  ↓                              ↓
公众号API发布               浏览器自动化发布
```

**关键架构决策：**

| 决策点 | 决策 | 理由 |
|--------|------|------|
| 分流位置 | 初筛+分类之后、选题之前 | 候选话题池共享，但选题和后续流程按平台独立 |
| 选题粒度 | 先选题再预处理 | 只翻译被选中的内容，节省 LLM 成本 |
| 选题辅助 | 初筛阶段为每个候选生成中文摘要（~200字），存入数据库 | 人工选题时需要中文上下文，摘要数据复用价值 |
| 预处理定位 | 平台相关的抽象层 | 公众号 = 翻译润色；抖音 = 摘要+脚本；不同平台各自定义 |
| 审核策略 | 预处理后可能需要 human review；发布前需要确认 | MVP 分步走，初期保留确认点，成熟后再推全自动 |
| 温内容时机 | 存入内容库后按需取用，取用时才触发选题→预处理→加工 | 避免浪费 LLM 资源预处理可能用不到的温内容 |
| 平台扩展 | MVP 硬编码公众号管道，Phase 2 做抖音时提取 PlatformProcessor 接口 | 先跑通再抽象 |

### Decision 2: Data Architecture（数据架构）

**核心实体模型：**

```
Source (消息源配置)
  ├── name, url, source_type(discovery/content/trigger/community/deep)
  ├── refresh_interval, priority, enabled
  └── fetch_stats (success_count, fail_count, last_success_at)

RawContent (抓取的原始内容)
  ├── source_id → Source
  ├── title, url, content_text, author, published_at
  ├── raw_metadata (JSON: points, upvotes, etc.)
  └── status: fetched → deduplicated → clustered

Topic (聚类后的话题)
  ├── raw_contents → [RawContent] (多对多)
  ├── consensus_score, source_count, heat_signals (JSON)
  ├── classification: hot / warm
  ├── summary_zh (中文摘要, ~200字)
  └── status: scored → classified → selected → ...

Material (平台相关的预处理产物)
  ├── topic_id → Topic
  ├── platform: wechat / douyin / ...
  ├── content_translated, seo_titles (JSON), images
  ├── ai_density_score
  └── status: draft → reviewed → approved

Publication (发布记录)
  ├── material_id → Material
  ├── platform, published_at, publish_url
  └── status: pending → publishing → published → failed

LLMUsage (LLM 调用记录)
  ├── call_type (summarize/cluster/translate/seo_title/density_check)
  ├── provider, model
  ├── prompt_tokens, completion_tokens, cost, duration_ms
  └── content_ref (关联的 topic_id 或 material_id)

ContentEvent (状态变更历史)
  ├── entity_type (raw_content/topic/material/publication)
  ├── entity_id
  ├── from_status, to_status, timestamp
  └── metadata (JSON, 可选的变更原因)
```

**数据架构决策：**

| 决策点 | 决策 | 理由 |
|--------|------|------|
| 状态管理 | 双轨制：实体上 status 字段（查询用）+ ContentEvent 表（历史追溯） | FR37 要求完整状态变更历史，status 字段保证查询效率 |
| Topic ↔ RawContent | 多对多关系（中间表） | 同一事件多源报道归入同一话题，一个源可能涉及多个话题 |
| 中文摘要 | 存在 Topic.summary_zh 字段 | 初筛阶段生成，辅助选题，可复用 |
| Material 平台字段 | 每条 Material 绑定一个 platform | 同一 Topic 可以为不同平台各生成一条 Material |
| JSON 字段 | heat_signals、seo_titles、raw_metadata 用 JSON 存储 | 半结构化数据，SQLite JSON 支持足够，避免过度范式化 |
| LLM 成本追踪 | 每次 LLM 调用即写入 LLMUsage 表 | 调用频率低（每天几十次），不存在性能问题，实时追踪成本 |

### Decision 3: LLM Abstraction Layer（LLM 抽象层）

**接口设计：**

```python
class LLMProvider(Protocol):
    def complete(self, messages: list[Message], **kwargs) -> LLMResponse: ...

@dataclass
class LLMResponse:
    content: str
    usage: TokenUsage       # prompt_tokens, completion_tokens
    model: str
    provider: str
    duration_ms: int
    cost: float             # 根据 model + usage 自动计算
```

**LLM 调用点清单（5 个）：**

| 调用点 | 所在模块 | 输入 | 输出 |
|--------|---------|------|------|
| 中文摘要生成 | pipeline/summarizer.py | 原始英文内容 | ~200 字中文摘要 |
| 话题聚类 | pipeline/clustering.py | 多条原始内容标题+摘要 | 聚类分组 |
| 翻译润色 | platforms/wechat/preprocessor.py | 原始英文全文 | 中文译文 |
| SEO 标题生成 | platforms/wechat/composer.py | 中文译文 | 2-3 个候选标题 |
| AI 浓度检测 | platforms/wechat/composer.py | 中文成品文本 | 浓度评分 0-100% |

**LLM 架构决策：**

| 决策点 | 决策 | 理由 |
|--------|------|------|
| Fallback 策略 | 全局统一 chain：MiniMax → OpenAI → Claude | MVP 不为不同场景配不同 chain，简单直接 |
| 成本追踪 | 每次调用自动写入 LLMUsage 表（内置于抽象层） | 调用方无需关心追踪逻辑，抽象层自动处理 |
| Prompt 管理 | 就近放在各模块代码里 | MVP 阶段 prompt 频繁迭代，集中管理反增维护成本 |
| 同步/异步 | MVP 全部同步调用 | 单用户场景无并发需求，后续按需切换 async |

### Decision 4: Module Structure（模块结构）

```
src/
├── sources/              # 阶段1: 采集（共享）
│   ├── rss_fetcher.py
│   ├── hn_fetcher.py
│   ├── web_scraper.py
│   └── feeds_config.yaml
│
├── pipeline/             # 阶段2-3: 初筛 + 分类（共享）
│   ├── dedup.py
│   ├── clustering.py     # LLM 调用
│   ├── scoring.py
│   ├── classifier.py
│   └── summarizer.py     # LLM 调用
│
├── platforms/            # 阶段4-6: 平台相关流程
│   ├── wechat/
│   │   ├── selector.py
│   │   ├── preprocessor.py   # LLM 调用
│   │   ├── composer.py       # LLM 调用 ×2
│   │   └── publisher.py
│   └── douyin/               # Phase 2
│       ├── selector.py
│       ├── preprocessor.py
│       ├── composer.py
│       └── publisher.py
│
├── llm/                  # LLM 抽象层
│   ├── provider.py
│   ├── minimax.py
│   ├── openai_provider.py
│   └── claude_provider.py
│
├── db/
│   ├── models/
│   │   ├── __init__.py
│   │   ├── source.py
│   │   ├── raw_content.py
│   │   ├── topic.py
│   │   ├── material.py
│   │   ├── publication.py
│   │   ├── llm_usage.py
│   │   └── content_event.py
│   ├── session.py
│   └── migrations/       # Alembic
│
├── schemas/              # Pydantic schemas
│
└── config/
    └── settings.py

data/                     # .gitignore
├── ai-post.db
└── browser_contexts/

tests/
├── fixtures/
└── test_*.py
```

**模块边界决策：**

| 决策点 | 决策 | 理由 |
|--------|------|------|
| pipeline vs platforms | pipeline 负责共享的初筛+分类；platforms 负责平台相关的选题→发布 | 热/温分类是平台无关的判断，属于共享 pipeline |
| platforms 内部结构 | 每个平台 4 个文件：selector → preprocessor → composer → publisher | 对应选题→预处理→加工→发布四阶段 |
| llm 独立模块 | LLM 抽象层独立于 pipeline 和 platforms | 被多个模块调用，是跨切面组件 |
| db/models vs schemas | SQLAlchemy models 用于数据库，Pydantic schemas 用于 API I/O 和验证，不混用 | 职责分离 |

### Decision 5: Infrastructure & Deployment（基础设施）

| 决策 | 选择 | 理由 |
|------|------|------|
| 运行环境 | 本地（Tristan 的机器） | 单用户，无需服务器 |
| 调度 | MVP 手动触发，后续 cron | 先跑通再自动化 |
| CI/CD | 无 | 个人项目 |
| 监控 | loguru 结构化日志 + 数据库状态查询 | 无需独立监控系统 |
| 数据库迁移触发 | PostgreSQL 触发条件：多管道并发写入冲突 / 多设备同时访问 / 数据量超出 SQLite 性能 | 不提前迁移 |

### Decision Impact Analysis

**实现优先序列：**

1. `db/models/` + Alembic 迁移 — 数据模型是一切的基础
2. `llm/` — LLM 抽象层被多个模块依赖
3. `config/` — 配置管理被所有模块依赖
4. `sources/` — 采集是管道入口
5. `pipeline/` — 初筛依赖采集产出
6. `platforms/wechat/` — 公众号管道是 MVP 核心

**跨组件依赖关系：**

```
config/ ←── 所有模块
db/     ←── 所有模块
llm/    ←── pipeline/clustering, pipeline/summarizer,
            platforms/wechat/preprocessor, platforms/wechat/composer
sources/ → pipeline/ → platforms/wechat/ → (发布)
```

## Implementation Patterns & Consistency Rules

### Naming Patterns

**数据库命名：**

| 元素 | 规则 | 示例 |
|------|------|------|
| 表名 | 复数、snake_case | `raw_contents`, `topics`, `materials` |
| 列名 | snake_case | `source_id`, `published_at`, `consensus_score` |
| 外键 | `{被引用表单数}_id` | `source_id`, `topic_id`, `material_id` |
| 索引 | `ix_{表名}_{列名}` | `ix_raw_contents_url`, `ix_topics_status` |
| 枚举 | Python Enum，值为 snake_case 字符串 | `class ContentStatus(str, Enum): fetched = "fetched"` |
| 多对多中间表 | `{表1单数}_{表2单数}` | `topic_raw_content` |

**代码命名：** 遵循 project-context.md（文件 snake_case，类 PascalCase，函数/变量 snake_case，常量 UPPER_SNAKE_CASE）。

### Structure Patterns

**平台模块文件结构约定：**

每个 `platforms/{platform}/` 目录下严格 4 个文件，职责不交叉：

| 文件 | 职责边界 |
|------|---------|
| `selector.py` | 从候选话题池中选择本平台要处理的话题；输出已选 Topic 列表 |
| `preprocessor.py` | 将原始内容转化为平台素材；LLM 调用在此；输出 Material |
| `composer.py` | 将素材加工为可发布成品（标题、排版、配图等）；输出 Publishable |
| `publisher.py` | 调用平台 API 执行发布；输出 Publication 记录 |

**Pipeline 模块边界：** 每个文件处理管道中的一个步骤，输入输出通过数据库传递（不通过内存传递），各步骤可独立运行。

### Format Patterns

**JSON 字段：** snake_case（与 Python 一致，pydantic 默认行为）。

**日期时间格式：**

| 场景 | 格式 |
|------|------|
| 数据库存储 | UTC datetime，SQLAlchemy `DateTime(timezone=True)` |
| 日志输出 | ISO 8601，`2026-03-03T06:30:00Z` |
| 面向用户展示 | 北京时间（UTC+8） |

**配置文件分层：**

| 配置类型 | 存放位置 | 格式 |
|---------|---------|------|
| 消息源定义 | `src/sources/feeds_config.yaml` | YAML |
| 环境变量/密钥 | `.env`（不入 git） | KEY=VALUE |
| 应用配置 | `src/config/settings.py` | pydantic-settings 类 |

### Process Patterns

**错误处理：**

| 场景 | 策略 |
|------|------|
| 单个消息源抓取失败 | 记录错误日志 + 更新 Source.fail_count + 继续抓取其他源 |
| LLM 主 provider 失败 | 自动切换下一个 provider（fallback chain） |
| LLM 全部 provider 失败 | 抛出异常，由调用方决定是否跳过该内容 |
| 微信 API 发布失败 | 保留 Material 为 approved 状态，不丢失内容，等待重试 |
| 数据库写入失败 | SQLAlchemy session context manager 自动 rollback |

**重试策略：** MVP 不做自动重试。失败即记录，人工触发重跑。后续按需加入 tenacity retry decorator。

**LLM 调用模式：** 所有 LLM 调用走统一路径，调用方不直接 import 具体 provider：

```python
from src.llm.provider import get_llm

response = get_llm().complete(messages=[...])
# 自动记录 token/cost/duration 到 LLMUsage 表
# 自动 fallback 到下一个 provider
```

### Enforcement Guidelines

**AI Agent 必须遵循：**

1. 数据库操作用 SQLAlchemy 2.0 `select()` 风格，禁止旧式 `query()`
2. HTTP 请求用 `httpx`，禁止 `requests`
3. LLM 调用走 `src/llm/provider.py` 统一入口
4. 配置从 `src/config/settings.py` 读取，禁止 `os.getenv()`
5. 日志用 `loguru` 的 `logger`，禁止 `print`
6. 状态变更时同时更新实体 status 字段和写入 ContentEvent 表
7. 数据库 schema 变更必须通过 Alembic migration

## Project Structure & Boundaries

### Complete Project Directory Structure

```
ai-post/
├── README.md
├── pyproject.toml
├── uv.lock                    # 提交 git，保证环境可复现
├── Makefile                   # make setup / lint / test / db-migrate / db-reset
├── .env.example               # API key 模板
├── .env                       # 实际密钥（.gitignore）
├── .gitignore
├── alembic.ini
│
├── src/
│   ├── __init__.py
│   │
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py        # pydantic-settings，所有配置入口
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── session.py          # engine + Session factory
│   │   ├── models/
│   │   │   ├── __init__.py     # 统一导出所有 models
│   │   │   ├── source.py       # Source
│   │   │   ├── raw_content.py  # RawContent
│   │   │   ├── topic.py        # Topic + topic_raw_content 中间表
│   │   │   ├── material.py     # Material
│   │   │   ├── publication.py  # Publication
│   │   │   ├── llm_usage.py    # LLMUsage
│   │   │   └── content_event.py # ContentEvent
│   │   └── migrations/
│   │       ├── env.py          # render_as_batch=True
│   │       └── versions/
│   │
│   ├── schemas/                # Pydantic schemas（与 db/models 分开）
│   │   ├── __init__.py
│   │   ├── source.py
│   │   ├── content.py
│   │   └── llm.py
│   │
│   ├── llm/                    # LLM 抽象层
│   │   ├── __init__.py
│   │   ├── provider.py         # LLMProvider Protocol + get_llm() + fallback + 自动计费
│   │   ├── minimax.py          # MiniMax 2.5 实现
│   │   ├── openai_provider.py  # OpenAI 实现
│   │   └── claude_provider.py  # Claude 实现
│   │
│   ├── sources/                # 阶段1: 采集
│   │   ├── __init__.py
│   │   ├── feeds_config.yaml   # 消息源 YAML 配置
│   │   ├── rss_fetcher.py      # 统一 RSS 抓取（覆盖 ~70% 源）
│   │   ├── hn_fetcher.py       # HN Algolia API 抓取
│   │   └── web_scraper.py      # 无 RSS 源网页抓取（TLDR AI 等）
│   │
│   ├── pipeline/               # 阶段2-3: 初筛 + 分类
│   │   ├── __init__.py
│   │   ├── dedup.py            # 跨源去重（URL + 标题相似度）
│   │   ├── clustering.py       # 话题聚类（LLM）
│   │   ├── scoring.py          # 多源共识评分
│   │   ├── classifier.py       # 热/温分类
│   │   └── summarizer.py       # 中文摘要生成（LLM）
│   │
│   └── platforms/              # 阶段4-6: 平台相关
│       ├── __init__.py
│       ├── wechat/             # 公众号管道（MVP）
│       │   ├── __init__.py
│       │   ├── selector.py     # 公众号选题
│       │   ├── preprocessor.py # 翻译润色（LLM）
│       │   ├── composer.py     # SEO标题 + 排版 + 浓度检测（LLM）
│       │   └── publisher.py    # 微信 API 发布
│       └── douyin/             # 抖音管道（Phase 2，先占位）
│           └── __init__.py
│
├── data/                       # .gitignore
│   ├── ai-post.db
│   └── browser_contexts/
│
├── output/                     # .gitignore，生成的成品文件暂存
│
└── tests/
    ├── __init__.py
    ├── conftest.py             # pytest fixtures：内存 SQLite、mock LLM provider
    ├── fixtures/               # 样本数据（RSS XML、HN JSON 等）
    ├── test_llm_provider.py    # LLM 抽象层测试（必须有）
    └── test_*.py               # 其他测试（MVP 不强制）
```

### Architectural Boundaries

**数据层边界：**
- 所有数据库访问通过 `src/db/session.py` 的 Session factory
- Models 只在 `src/db/models/` 定义，通过 `__init__.py` 统一导出
- Schemas 只在 `src/schemas/` 定义，用于函数参数验证和返回值类型

**LLM 层边界：**
- 所有 LLM 调用通过 `src/llm/provider.py` 的 `get_llm()` 入口
- 具体 provider 实现文件不被其他模块直接 import
- 每次调用自动写入 `llm_usages` 表

**平台层边界：**
- `src/platforms/wechat/` 只依赖 `src/llm/`、`src/db/`、`src/config/`
- 不直接依赖 `src/sources/` 或 `src/pipeline/`——通过数据库获取数据
- 各平台模块互不依赖

### Requirements to Structure Mapping

| FR 类别 | 主要模块 | 关联模块 |
|---------|---------|---------|
| FR1-4 消息源管理 | `src/sources/` | `src/db/models/source.py`, `src/config/` |
| FR5-8 选题智能 | `src/pipeline/` | `src/llm/`（聚类+摘要） |
| FR9-14 内容加工 | `platforms/wechat/preprocessor.py`, `composer.py` | `src/llm/` |
| FR15-16 播客/视频转文字 | `src/sources/`（后续新增 fetcher） | — |
| FR17-22 审核与管理 | `platforms/wechat/selector.py` | `src/db/` |
| FR23-27 公众号发布 | `platforms/wechat/publisher.py` | `src/config/` |
| FR37-38 数据追踪 | `src/db/models/content_event.py` | 所有模块 |

### Data Flow

```
feeds_config.yaml
      ↓
[sources/rss_fetcher.py] ──→ raw_contents 表
[sources/hn_fetcher.py]  ──→ raw_contents 表
[sources/web_scraper.py] ──→ raw_contents 表
      ↓
[pipeline/dedup.py]      ──→ 更新 raw_contents.status
      ↓
[pipeline/clustering.py] ──→ topics 表 + topic_raw_content 中间表
      ↓
[pipeline/scoring.py]    ──→ 更新 topics.consensus_score
      ↓
[pipeline/summarizer.py] ──→ 更新 topics.summary_zh
      ↓
[pipeline/classifier.py] ──→ 更新 topics.classification (hot/warm)
      ↓
[platforms/wechat/selector.py]     ──→ 更新 topics.status = selected
      ↓
[platforms/wechat/preprocessor.py] ──→ materials 表
      ↓  (human review 可能在此)
[platforms/wechat/composer.py]     ──→ 更新 materials（标题/排版/浓度）
      ↓
[platforms/wechat/publisher.py]    ──→ publications 表
```

每步之间通过数据库状态字段衔接，步骤可独立运行和重跑。

## Architecture Validation Results

### Coherence Validation ✅

**决策兼容性：** 无冲突。Python 3.12 + SQLAlchemy 2.0 + Alembic + httpx + pydantic-settings 是成熟组合。LLM 抽象层设计与 fallback chain + 自动计费需求一致。管道分层与模块结构完全对应。

**模式一致性：** 无矛盾。命名约定全链路一致。所有模块通过数据库状态字段衔接，支持步骤独立运行。错误处理策略与 NFR 对齐。

**结构对齐：** 良好。pipeline 步骤一文件一职责。平台层 4 文件结构与管道四阶段对应。

### Requirements Coverage

**FR 覆盖：**

| FR 范围 | 状态 | 说明 |
|---------|------|------|
| FR1-4 消息源管理 | ✅ | sources/ + feeds_config.yaml + Source model |
| FR5-8 选题智能 | ✅ | pipeline/ 完整覆盖 |
| FR9-14 内容加工 | ✅ | platforms/wechat/preprocessor + composer |
| FR15-16 播客/视频 | ⚠️ 延后 | 架构预留扩展点 |
| FR17-22 审核管理 | ✅ | selector + 状态管理 + human review 点 |
| FR23-27 公众号发布 | ✅ | platforms/wechat/publisher |
| FR28-36 抖音管道 | ⏸️ Phase 2 | douyin/ 占位已创建 |
| FR37-38 数据追踪 | ✅ | ContentEvent 表 + 实体 status 字段 |
| FR43-45 平台分析 | ⏸️ Phase 2+ | 架构不阻塞 |
| FR39-42 运营支持 | ⏸️ Phase 3+ | 架构不阻塞 |

**NFR 覆盖：** 时效性（管道步骤独立可优化）✅、源级隔离 ✅、LLM fallback ✅、成本追踪 ✅、可观测性 ✅、AI 浓度检测 ✅、安全 ✅。

### Gap Analysis

**无 Critical Gap。**

**Important Gaps（不阻塞 MVP）：**
1. 消息源告警机制 — Source.fail_count 已有，告警通知方式未定。MVP 用日志 + 手动查库。
2. 定时发布窗口 — FR25 要求。MVP 手动触发，后续 cron/APScheduler。
3. 三波报道关联 — Topic→Material 已支持一对多，建议 Material 补充 `wave_number` 字段。

### Completeness Checklist

- [x] 项目上下文分析 + PRD 偏差点记录
- [x] 管道架构（6 阶段 + 分流点）
- [x] 数据架构（7 核心实体 + 状态机 + 双轨状态管理）
- [x] LLM 抽象层（Protocol + fallback + 自动计费）
- [x] 模块结构（sources/pipeline/platforms 三层）
- [x] 基础设施（本地运行 + 手动触发）
- [x] 实现模式与一致性规则
- [x] 完整目录树 + 架构边界 + FR 映射 + 数据流图
- [x] 验证通过

### Readiness Assessment

**Status: READY FOR IMPLEMENTATION**
**Confidence: HIGH**

**实现优先序列：**
1. `db/models/` + Alembic 初始迁移
2. `llm/` 抽象层 + mock provider 测试
3. `config/settings.py`
4. `sources/rss_fetcher.py` + feeds_config.yaml（12 个 Tier 1 源）
5. `pipeline/` 初筛全流程
6. `platforms/wechat/` 公众号管道端到端
