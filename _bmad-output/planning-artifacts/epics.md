---
stepsCompleted: ['step-01-validate-prerequisites', 'step-02-design-epics', 'step-03-create-stories', 'step-04-final-validation']
inputDocuments: ['_bmad-output/planning-artifacts/prd.md', '_bmad-output/planning-artifacts/architecture.md']
status: 'complete'
completedAt: '2026-03-03'
---

# ai-post - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for ai-post, decomposing the requirements from the PRD and Architecture requirements into implementable stories.

## Requirements Inventory

### Functional Requirements

**消息源管理（4 个）**
- FR1: Tristan 可以通过配置文件管理消息源，配置每个源的基本属性（名称、地址、类型、刷新频率、优先级）；可启用/禁用已接入的源。验证：新增一个源后，下次抓取该源内容出现在候选池中；禁用后不再抓取
- FR2: 系统可以按渠道独立抓取消息源内容，支持 Feed 订阅、API 调用、网页抓取三种抓取模式。验证：每种抓取模式至少有 1 个源成功返回数据
- FR3: 系统可以将不同渠道抓取的内容转换为统一格式存入数据库。验证：不同渠道的内容可在同一列表中混合展示且字段完整
- FR4: 系统可以跨消息源去重，避免重复内容进入候选池。验证：同一事件被 3 个源报道时，候选池中仅出现 1 条

**选题智能（4 个）**
- FR5: 系统可以将来自不同消息源的条目按话题自动聚类，识别同一事件的多源报道。验证：同一事件的 3+ 源报道被归入同一话题簇
- FR6: 系统可以基于多个选题信号源的交叉覆盖度和加权热度信号对话题进行共识评分和排名，输出 Top 5 候选。验证：被 3+ 源提及的话题评分高于仅 1 源提及的话题
- FR7: 系统可以基于多源共识评分结果，自动将内容分类为热内容（当天必发）或温内容（高价值留存）；Tristan 可以确认或修改分类。验证：分类结果可被人工覆盖且覆盖后持久生效
- FR8: 系统可以将内容按时效性分流至不同内容池（当天必发 / 高价值留存）。验证：热内容池和温内容池分别可独立查询和浏览

**内容加工（8 个）**
- FR9: 系统可以对原始内容执行多步骤 AI 翻译润色处理，确保成品 AI 文本浓度 <20%。验证：成品通过 AI 浓度检测且浓度值 <20%
- FR10: 系统可以切换不同 AI 服务提供商，单个提供商不可用时可回退到备选。验证：主提供商 API 返回错误时，自动调用备选提供商并成功完成翻译
- FR11: 系统可以自动记录每次 AI 调用的 token 用量、成本和耗时，支持按时间段汇总追踪。验证：任意时间段可查询该段内的总 token 数、总成本和平均耗时
- FR12: 系统可以从原文抓取配图用于加工后的内容。验证：成品中包含至少 1 张来自原文的图片
- FR13: 系统可以为每篇待发布内容生成 2-3 个 SEO 优化标题候选，确保前 10 字包含核心关键词。验证：生成的标题候选数为 2-3 个且前 10 字含目标关键词
- FR14: 系统可以对成品内容进行 AI 文本浓度检测，标记浓度 ≥20% 的内容供人工润色。验证：浓度 ≥20% 的成品被标记为"需润色"状态
- FR15: 系统可以获取播客和视频内容的文字稿。验证：指定播客/视频 URL 后返回完整文字稿文本
- FR16: 系统可以将一期播客/视频访谈拆解为多个独立话题，每个话题可独立进入翻译管道。验证：一期 60 分钟访谈被拆解为 ≥3 个独立话题，各话题可单独触发翻译

**内容审核与管理（6 个）**
- FR17: Tristan 可以浏览候选内容列表，含多源共识评分和推荐翻译源。验证：列表按共识评分降序排列，每条显示评分和推荐源
- FR18: Tristan 可以选取当天要发布的内容。验证：选取操作将内容标记为"已选取"并进入翻译队列
- FR19: Tristan 可以审核 AI 加工后的成品并决定发布或驳回。验证：驳回的内容回到待加工状态，通过的进入待发布状态
- FR20: Tristan 可以为每篇成品添加一句话个人点评。验证：点评内容出现在最终发布的文章中
- FR21: Tristan 可以将温内容存入内容库待后续发布。验证：存入的温内容可在内容库中按时间、来源、话题检索
- FR22: Tristan 可以从内容库手动选取温内容进入发布流程。验证：选取后温内容进入翻译管道，后续流程与热内容一致

**公众号发布（5 个）**
- FR23: 系统可以通过微信公众号官方 API 创建图文草稿。验证：草稿在公众号后台可见
- FR24: 系统可以通过微信公众号官方 API 发布图文内容。验证：发布后内容在公众号主页可访问
- FR25: 系统支持定时发布，Tristan 可以设定发布窗口（如 7:30-8:00、19:30）。验证：设定 7:30 发布的内容在 7:30±5 分钟内实际发出
- FR26: 系统可以记录每条内容的发布状态和发布时间。验证：任意内容可查询其当前状态（草稿/已发布/失败）和精确发布时间
- FR27: 对于重大 AI 发布事件，系统支持同一话题的多波次内容生成：速报 → 追加评测 → 综合分析。验证：同一话题可关联 ≤3 篇不同波次的文章，各波次文章互相引用

**数据追踪（2 个）**
- FR37: 系统可以记录每条内容从抓取到发布的完整生命周期状态。验证：任意内容可查询完整状态变更历史（时间戳+状态）
- FR38: 系统可以记录每条内容的来源渠道、原始 URL 和消息源类型。验证：已发布内容可追溯到原始 URL 和源类型

**抖音管道 Phase 2（9 个）**
- FR28: 系统可以对原始内容生成 AI 翻译摘要。验证：摘要长度 200-500 字且覆盖原文核心观点
- FR29: Tristan 可以为摘要内容输入个人观点和评论角度。验证：输入的观点被保存并传入脚本生成环节
- FR30: 系统可以根据摘要和观点生成视频脚本。验证：生成脚本时长 1-3 分钟（按 250 字/分钟计算）
- FR31: Tristan 可以审核和修改视频脚本。验证：修改后的脚本覆盖原版本并用于后续环节
- FR32: 系统可以调用 TTS 服务将脚本转换为语音。验证：生成音频文件可正常播放且语音清晰
- FR33: 系统可以生成 PPT 风格的视频画面。验证：画面包含标题文字和配图，与语音节奏对应
- FR34: 系统可以合成语音和画面生成完整视频。验证：输出视频文件可正常播放，音画同步
- FR35: Tristan 可以预览生成的视频成品。验证：预览画面与最终发布版本一致
- FR36: 系统可以通过浏览器自动化发布视频到抖音。验证：发布后视频在抖音可搜索到

**平台分析 Phase 2+（3 个）**
- FR43: 系统可以从微信公众号后台获取已发布文章的阅读量、完读率、在看数、分享数。验证：发布 48 小时后可查询到各项指标数值
- FR44: 系统可以追踪文章在微信搜一搜中的关键词排名表现。验证：指定关键词可返回该关键词下本账号文章的排名位置
- FR45: 系统可以生成周度/月度内容效果汇总，包含各指标趋势和 Top 内容排名。验证：汇总报告含本期 vs 上期对比数据

**运营支持 Phase 3+（4 个）**
- FR39: April 可以通过简化界面浏览待审核的内容列表。验证：April 无需命令行操作即可看到待审核列表
- FR40: April 可以审核成品并放行发布或标记驳回。验证：放行的内容自动进入发布队列，驳回的回到待修改状态
- FR41: 系统可以按计划分发内容到多个平台（头条、知乎、小红书）。验证：同一内容在 ≥2 个平台成功发布
- FR42: 系统可以将公众号内容转换为音频通过播客平台分发。验证：生成的音频文件可在播客平台正常收听

### NonFunctional Requirements

**安全**
- NFR1: API Key、密码、Token 等敏感信息通过 .env 管理，禁止硬编码或提交 git
- NFR2: Playwright 浏览器 cookie/session 数据视为敏感信息，存储在 data/browser_contexts/（已加 .gitignore）
- NFR3: 日志中禁止输出完整 API Key 或用户敏感数据，必要时脱敏处理
- NFR4: 数据库连接字符串从环境变量读取

**平台合规**
- NFR5: 成品内容 AI 文本浓度控制在 20% 以下，避免微信平台对 AI 生成内容的限流
- NFR6: 不使用平台明确禁止的自动化手段发布内容
- NFR7: 遵守各消息源的 robots.txt 和 Terms of Service
- NFR8: 翻译内容须标注原文来源（作者/媒体名+原文链接）

**时效性**
- NFR9: 触发层源（官方博客）检测到更新到速报发布：端到端 ≤30 分钟（p95，含抓取 + 翻译 + 审核）
- NFR10: 发现层源刷新间隔：≤30 分钟
- NFR11: 内容层源刷新间隔：≤60 分钟
- NFR12: 社区层源刷新间隔：≤120 分钟

**集成可靠性**
- NFR13: 各外部依赖（消息源、AI API、发布平台 API）的调用需有错误处理和重试机制
- NFR14: 单个消息源渠道抓取失败不应影响其他渠道的正常运行
- NFR15: AI 服务不可用时，系统应能切换到备选 provider（通过 LLM 抽象层）
- NFR16: 公众号 API 调用失败时，内容应保留在待发布状态，不丢失

**成本控制**
- NFR17: 单篇 AI 加工成本可追踪（token 用量 × 单价）
- NFR18: 消息源总增量成本 ≤$15/月
- NFR19: AI API 月度总成本预警阈值：200 元，超出时通知 Tristan

**可观测性**
- NFR20: 每个消息源的抓取成功率和最近成功抓取时间可查
- NFR21: 连续 3 次抓取失败触发告警（阈值可配置）
- NFR22: 管道各阶段（抓取 → 评分 → 翻译 → 审核 → 发布）耗时可追踪

### Additional Requirements

**来自 Architecture 的技术需求：**

- 手动项目初始化：`uv init` + 手动搭建目录结构（无 starter template）
- 基础工具链：uv（包管理）、ruff（lint+format）、pytest（测试）、SQLAlchemy 2.0（ORM）、Alembic（迁移，render_as_batch=True）、httpx（HTTP）、pydantic-settings（配置）、loguru（日志）、SQLite（数据库）、Makefile（开发入口）
- 7 个核心数据实体：Source, RawContent, Topic（+ topic_raw_content 中间表）, Material, Publication, LLMUsage, ContentEvent
- 双轨状态管理：实体 status 字段（查询用）+ ContentEvent 表（历史追溯）
- LLM 抽象层：Protocol 接口 + fallback chain（MiniMax → OpenAI → Claude）+ 每次调用自动写入 LLMUsage 表
- 5 个 LLM 调用点：中文摘要生成、话题聚类、翻译润色、SEO 标题生成、AI 浓度检测
- 模块间通过数据库状态字段衔接，各步骤可独立运行和重跑
- 平台层 4 文件结构：selector → preprocessor → composer → publisher
- Material 需补充 `wave_number` 字段支持三波报道关联（FR27）
- 实现优先序列：db/models → llm → config → sources → pipeline → platforms/wechat
- AI Agent 编码规则：SQLAlchemy 2.0 select() 风格、httpx、统一 LLM 入口、pydantic-settings 配置、loguru 日志、双轨状态更新、Alembic 迁移

### FR Coverage Map

| FR | Epic | 简要说明 |
|-----|------|---------|
| FR1 | Epic 1 | 配置文件管理消息源 |
| FR2 | Epic 1 | 三种抓取模式（Feed/API/Web） |
| FR3 | Epic 1 | 统一格式存库 |
| FR4 | Epic 1 | 跨消息源去重 |
| FR5 | Epic 2 | 话题自动聚类 |
| FR6 | Epic 2 | 多源共识评分排名 |
| FR7 | Epic 2 | 热/温自动分类 + 人工覆盖 |
| FR8 | Epic 2 | 时效性分流至不同内容池 |
| FR9 | Epic 3 | 多步骤 AI 翻译润色 |
| FR10 | Epic 3 | LLM provider 切换/回退 |
| FR11 | Epic 3 | AI 调用 token/成本/耗时追踪 |
| FR12 | Epic 3 | 原文配图抓取 |
| FR13 | Epic 3 | SEO 优化标题生成 |
| FR14 | Epic 3 | AI 文本浓度检测与标记 |
| FR15 | Epic 6 | 播客/视频文字稿获取 |
| FR16 | Epic 6 | 访谈拆解为独立话题 |
| FR17 | Epic 2 | 浏览候选内容列表 |
| FR18 | Epic 4 | 选取当天发布内容 |
| FR19 | Epic 4 | 审核成品发布/驳回 |
| FR20 | Epic 4 | 一句话个人点评 |
| FR21 | Epic 4 | 温内容存入内容库 |
| FR22 | Epic 4 | 温内容取用发布 |
| FR23 | Epic 5 | 微信 API 创建草稿 |
| FR24 | Epic 5 | 微信 API 发布内容 |
| FR25 | Epic 5 | 定时发布窗口 |
| FR26 | Epic 5 | 发布状态和时间记录 |
| FR27 | Epic 5 | 重大事件多波报道 |
| FR28 | Epic 7 | AI 翻译摘要 |
| FR29 | Epic 7 | 个人观点输入 |
| FR30 | Epic 7 | 视频脚本生成 |
| FR31 | Epic 7 | 脚本审核修改 |
| FR32 | Epic 7 | TTS 语音合成 |
| FR33 | Epic 7 | PPT 视频画面生成 |
| FR34 | Epic 7 | 音视频合成 |
| FR35 | Epic 7 | 视频预览 |
| FR36 | Epic 7 | 浏览器自动化发布抖音 |
| FR37 | Epic 1 | 内容生命周期状态记录 |
| FR38 | Epic 1 | 来源渠道/URL/类型追溯 |
| FR39 | Epic 9 | 简化操作界面 |
| FR40 | Epic 9 | April 审核放行/驳回 |
| FR41 | Epic 9 | 多平台分发 |
| FR42 | Epic 9 | 播客音频分发 |
| FR43 | Epic 8 | 公众号阅读/互动数据 |
| FR44 | Epic 8 | 搜一搜关键词排名 |
| FR45 | Epic 8 | 周/月效果汇总 |

## Epic List

### Epic 1: 项目基础设施与消息源采集
Tristan 可以配置消息源并抓取海外 AI 内容到本地数据库，验证"信息采集"这条腿跑通。包含项目初始化（uv + 数据模型 + Alembic 迁移 + 配置管理 + LLM 抽象层 + Makefile）、消息源 YAML 配置管理、RSS/API/Web 三种抓取模式、统一格式存库、跨源去重、内容生命周期状态记录和来源追溯。
**FRs covered:** FR1, FR2, FR3, FR4, FR37, FR38

### Epic 2: 智能选题与内容分流
Tristan 每天早上可以看到系统自动评分排名的 Top 5 AI 候选话题，并确认选题，知道"今天该发什么"。包含话题聚类（LLM）、多源共识评分、中文摘要生成（辅助选题）、热/温自动分类、分流至不同内容池、候选列表浏览。
**FRs covered:** FR5, FR6, FR7, FR8, FR17

### Epic 3: AI 内容加工管道
Tristan 选定话题后，一键触发 AI 翻译润色，得到高质量中文成品，控制 AI 浓度 <20%。包含多步骤 AI 翻译润色、LLM provider fallback、token/成本追踪、原文配图抓取、SEO 标题生成、AI 浓度检测与标记。
**FRs covered:** FR9, FR10, FR11, FR12, FR13, FR14

### Epic 4: 内容审核、点评与管理
Tristan 可以审核成品、添加个人点评、管理温内容库，完成"人工把关"环节。包含选取发布内容、审核通过/驳回、一句话点评插入、温内容入库和取用。
**FRs covered:** FR18, FR19, FR20, FR21, FR22

### Epic 5: 公众号发布与多波报道
Tristan 确认内容后，通过微信公众号 API 完成发布，支持定时窗口和重大事件多波报道——公众号管道端到端跑通。包含微信 API 草稿创建、发布、定时发布窗口、发布状态记录、三波报道关联。
**FRs covered:** FR23, FR24, FR25, FR26, FR27

### Epic 6: 播客与视频内容工厂（Post-MVP）
Tristan 可以将播客/YouTube 深度访谈拆解为多个独立话题，充实温内容库，保证新闻淡日有高质量内容。包含播客/视频文字稿获取、访谈拆解为独立话题。
**FRs covered:** FR15, FR16

### Epic 7: 抖音视频管道（Phase 2）
Tristan 可以从温内容库选取内容，输入观点，自动生成并发布抖音视频。包含翻译摘要、观点输入、脚本生成、TTS、PPT 视频、合成、预览、浏览器自动化发布。
**FRs covered:** FR28, FR29, FR30, FR31, FR32, FR33, FR34, FR35, FR36

### Epic 8: 平台数据分析（Phase 2+）
Tristan 可以追踪内容表现数据，用数据驱动选题和运营策略优化。包含公众号阅读/互动数据获取、搜一搜排名追踪、周/月效果汇总。
**FRs covered:** FR43, FR44, FR45

### Epic 9: 多平台分发与运营移交（Phase 3+）
April 可以独立审核发布内容，系统支持多平台一键分发。包含简化操作界面、审核放行/驳回、头条/知乎/小红书分发、播客音频分发。
**FRs covered:** FR39, FR40, FR41, FR42

---

## Epic 1: 项目基础设施与消息源采集

Tristan 可以配置消息源并抓取海外 AI 内容到本地数据库，验证"信息采集"这条腿跑通。

### Story 1.1: 项目初始化与基础配置

As a 开发者（Tristan），
I want 初始化项目骨架，包含依赖管理、配置系统和开发工具链，
So that 后续所有模块有统一的项目结构和配置基础可依赖。

**Acceptance Criteria:**

**Given** 一台安装了 Python 3.12 和 uv 的开发机器
**When** 执行 `make setup`
**Then** 项目依赖全部安装完成，`src/` 目录结构按架构文档建立
**And** `src/config/settings.py` 使用 pydantic-settings 从 `.env` 读取配置（DATABASE_URL、各 AI provider API Key 等）
**And** `.env.example` 包含所有需要的配置项模板（含注释说明）
**And** `Makefile` 包含 setup / lint / test / db-migrate 命令
**And** `ruff check` 和 `ruff format --check` 通过
**And** `.gitignore` 已配置（data/、.env、browser_contexts/、output/、__pycache__/）
**And** `pyproject.toml` 声明了所有核心依赖（sqlalchemy, alembic, httpx, pydantic-settings, loguru, ruff, pytest）

### Story 1.2: 数据模型与数据库迁移

As a 开发者（Tristan），
I want 建立 Source、RawContent 和 ContentEvent 数据模型并完成初始数据库迁移，
So that 消息源配置和抓取的内容有地方持久化存储，且状态变更可追溯。

**Acceptance Criteria:**

**Given** 项目已初始化（Story 1.1 完成）
**When** 执行 `make db-migrate`
**Then** SQLite 数据库在 `data/ai-post.db` 创建成功
**And** `sources` 表含字段：id, name, url, source_type(枚举: discovery/content/trigger/community/deep), refresh_interval, priority, enabled, success_count, fail_count, last_success_at, created_at, updated_at
**And** `raw_contents` 表含字段：id, source_id(FK→sources), title, url, content_text, author, published_at, raw_metadata(JSON), status(枚举: fetched/deduplicated/clustered), fetched_at, created_at
**And** `content_events` 表含字段：id, entity_type, entity_id, from_status, to_status, timestamp, metadata(JSON)
**And** Alembic 配置 `render_as_batch=True`（SQLite 兼容）
**And** `db/session.py` 提供 engine 和 Session factory，数据库路径从 settings 读取
**And** `db/models/__init__.py` 统一导出所有 model
**And** 所有表名使用复数 snake_case（sources, raw_contents, content_events）
**And** 索引：raw_contents.url（唯一性检查用）、raw_contents.status、content_events.entity_type + entity_id

### Story 1.3: LLM 抽象层

As a 开发者（Tristan），
I want 建立 LLM 抽象层，支持 fallback chain 和自动成本追踪，
So that 后续所有 LLM 调用有统一入口，provider 故障时自动切换，成本自动记录。

**Acceptance Criteria:**

**Given** 项目配置系统和数据库已就绪（Story 1.1 + 1.2）
**When** 调用 `get_llm().complete(messages=[...])`
**Then** 返回 `LLMResponse`，包含 content, usage(prompt_tokens, completion_tokens), model, provider, duration_ms, cost
**And** 每次调用自动写入 `llm_usages` 表（本 Story 创建该表，含 Alembic 迁移：id, call_type, provider, model, prompt_tokens, completion_tokens, cost, duration_ms, content_ref, created_at）
**And** 主 provider（MiniMax）失败时自动切换 OpenAI，再失败切换 Claude
**And** 全部 provider 失败时抛出 `AllProvidersFailedError` 异常
**And** `LLMProvider` 使用 Python Protocol 定义接口
**And** 提供 `MockProvider` 用于测试，返回可配置的固定响应
**And** `test_llm_provider.py` 测试通过：fallback 逻辑、自动计费写入、MockProvider 行为
**And** cost 根据 model + token 数自动计算（价格表在 settings 中配置）

### Story 1.4: 消息源 YAML 配置管理

As a Tristan，
I want 通过 YAML 配置文件管理消息源，可以新增、修改和禁用源，
So that 无需写代码即可管理 Tier 1 消息源。

**Acceptance Criteria:**

**Given** `src/sources/feeds_config.yaml` 存在
**When** 在 YAML 中添加一个新源（含 name, url, source_type, refresh_interval, priority, enabled）
**Then** 执行源同步命令后，新源出现在 `sources` 数据库表中
**And** YAML 中设置 `enabled: false` 的源在数据库中标记为禁用
**And** YAML 中修改已有源的属性后，同步命令更新数据库中对应记录
**And** 初始 YAML 预配置 12 个 Tier 1 源：Techmeme(discovery), TLDR AI(discovery), The Rundown AI(discovery), Ben's Bites(discovery), HN(discovery), The Decoder(content), TechCrunch AI(content), Ars Technica AI(content), The Verge(content), OpenAI Blog(trigger), Anthropic News(trigger), DeepMind Blog(trigger)
**And** 每个源配置包含正确的 feed URL 和 refresh_interval（discovery: 30min, content: 60min, trigger: 30min）

### Story 1.5: RSS 统一抓取器

As a Tristan，
I want 系统通过 RSS 抓取消息源内容并统一格式存入数据库，
So that 覆盖约 70% 的 Tier 1 源内容自动入库。

**Acceptance Criteria:**

**Given** feeds_config.yaml 中配置了 RSS 类型的源且源已同步到数据库
**When** 执行 RSS 抓取命令
**Then** 每个启用的 RSS 源的 feed 被解析，条目以统一格式存入 `raw_contents` 表（title, url, content_text, author, published_at, raw_metadata）
**And** 新条目状态设为 `fetched`，同时写入 ContentEvent（from_status=null, to_status=fetched）
**And** 已存在的 URL 不重复插入（URL 唯一性检查）
**And** 来源渠道（source_id）、原始 URL 和消息源类型完整记录
**And** 单个源抓取失败时：记录 loguru 错误日志、Source.fail_count += 1，继续抓取其他源
**And** 单个源抓取成功时：Source.success_count += 1、Source.last_success_at 更新
**And** 使用 httpx 发起 HTTP 请求
**And** 至少 1 个 RSS 源可成功抓取返回数据

### Story 1.6: HN API 抓取器

As a Tristan，
I want 系统通过 Hacker News Algolia API 抓取 AI 相关热门内容，
So that HN 社区的高分 AI 讨论纳入候选池。

**Acceptance Criteria:**

**Given** feeds_config.yaml 中配置了 HN 源且已同步到数据库
**When** 执行 HN 抓取命令
**Then** 使用 HN Algolia API 搜索 AI 相关热门帖子（按 points 排序）
**And** 结果以统一格式存入 `raw_contents` 表，raw_metadata 含 points 和 num_comments
**And** 新条目状态设为 `fetched`，同时写入 ContentEvent
**And** 已存在的 URL 不重复插入
**And** 抓取失败时记录日志并更新 Source.fail_count，不影响其他抓取器

### Story 1.7: 跨源去重

As a Tristan，
I want 系统自动对抓取的内容进行跨源去重，
So that 同一事件被多个源报道时候选池中不会重复出现。

**Acceptance Criteria:**

**Given** `raw_contents` 表中有来自多个源的内容，部分内容报道同一事件
**When** 执行去重命令
**Then** 通过 URL 精确匹配识别完全重复的条目
**And** 通过标题相似度检测（阈值可配置）识别内容高度重复的条目
**And** 重复条目的 status 更新为 `deduplicated`，保留最早抓取的一条作为主条目
**And** 同一事件被 3 个源报道时，去重后候选池中仅保留 1 条主条目
**And** 状态变更写入 ContentEvent 表（from_status=fetched, to_status=deduplicated）
**And** 去重结果通过 loguru 记录摘要日志（去重前数量、去重后数量、移除数量）

---

## Epic 2: 智能选题与内容分流

Tristan 每天早上可以看到系统自动评分排名的 Top 5 AI 候选话题，并确认选题，知道"今天该发什么"。

### Story 2.1: Topic 数据模型与话题聚类

As a Tristan，
I want 系统将去重后的内容按话题自动聚类，识别同一事件的多源报道，
So that 我看到的是"话题"而不是一堆零散的文章链接。

**Acceptance Criteria:**

**Given** `raw_contents` 表中有去重后（status=fetched，非 deduplicated）的内容
**When** 执行聚类命令
**Then** `topics` 表被创建（本 Story 含 Alembic 迁移：id, consensus_score, source_count, heat_signals(JSON), classification, summary_zh, status(枚举: scored/classified/selected/processing/completed), created_at, updated_at）
**And** `topic_raw_content` 中间表被创建（topic_id, raw_content_id）
**And** 通过 LLM 调用（call_type=cluster）将语义相近的内容归入同一话题
**And** 同一事件的 3+ 源报道被归入同一 Topic，关联记录写入中间表
**And** 聚类后 raw_content.status 更新为 `clustered`，写入 ContentEvent
**And** Topic.source_count 记录该话题被多少个独立源报道

### Story 2.2: 多源共识评分与排名

As a Tristan，
I want 系统基于多源交叉覆盖度和热度信号对话题进行共识评分和排名，
So that 我能快速看到今天最重要的 Top 5 AI 话题。

**Acceptance Criteria:**

**Given** `topics` 表中有聚类后的话题（含关联的 raw_contents）
**When** 执行评分命令
**Then** 每个话题的 consensus_score 基于以下信号加权计算：源覆盖数量（3+ 源高权重）、Techmeme 头条位置、HN points、Newsletter 选入次数
**And** heat_signals(JSON) 记录各项信号的具体数值
**And** 被 3+ 源提及的话题评分显著高于仅 1 源提及的话题
**And** Topic.status 更新为 `scored`，写入 ContentEvent
**And** 输出按 consensus_score 降序排列的 Top 5 候选话题

### Story 2.3: 中文摘要生成

As a Tristan，
I want 系统为每个候选话题生成约 200 字的中文摘要，
So that 我选题时不需要读英文原文就能判断话题价值。

**Acceptance Criteria:**

**Given** `topics` 表中有评分后的话题
**When** 执行摘要生成命令
**Then** 通过 LLM 调用（call_type=summarize）为每个话题生成中文摘要
**And** 摘要存入 Topic.summary_zh 字段，长度约 200 字
**And** 摘要覆盖话题核心内容、涉及的公司/产品、影响分析
**And** LLM 调用自动记录到 llm_usages 表

### Story 2.4: 热/温自动分类与分流

As a Tristan，
I want 系统基于共识评分自动将话题分为热内容和温内容，
So that 当天必发的热点和高价值留存的深度内容自动分开。

**Acceptance Criteria:**

**Given** `topics` 表中有评分并生成摘要的话题
**When** 执行分类命令
**Then** 高共识评分 + 时效性强的话题自动标记为 `hot`（Topic.classification = hot）
**And** 深度长文、评分中等的话题标记为 `warm`（Topic.classification = warm）
**And** 分类阈值可在 settings 中配置
**And** Topic.status 更新为 `classified`，写入 ContentEvent
**And** 热内容池和温内容池可分别独立查询

### Story 2.5: 候选话题列表浏览与分类覆盖

As a Tristan，
I want 浏览候选话题列表（含共识评分、中文摘要、推荐翻译源），并可以修改系统的热/温分类，
So that 我能快速决定今天发什么并纠正分类错误。

**Acceptance Criteria:**

**Given** 话题已评分、生成摘要并完成热/温分类
**When** 执行查看候选列表命令
**Then** 列表按 consensus_score 降序排列
**And** 每条显示：排名、标题、共识评分、source_count、中文摘要（截断）、分类(hot/warm)、推荐翻译源（source_count 最多的原始源）
**And** Tristan 可以将 hot 改为 warm 或反之，修改后持久化到数据库
**And** 分类覆盖写入 ContentEvent（metadata 记录 manual_override=true）

---

## Epic 3: AI 内容加工管道

Tristan 选定话题后，一键触发 AI 翻译润色，得到高质量中文成品，控制 AI 浓度 <20%。

### Story 3.1: Material 数据模型与多步骤翻译润色

As a Tristan，
I want 对选定话题的原始内容执行多步骤 AI 翻译润色，
So that 得到高质量中文译文作为公众号素材。

**Acceptance Criteria:**

**Given** 一个已选定的 Topic（status=selected）及其关联的最佳 RawContent
**When** 执行翻译命令
**Then** `materials` 表被创建（本 Story 含 Alembic 迁移：id, topic_id(FK→topics), platform(枚举: wechat/douyin), content_translated, seo_titles(JSON), images(JSON), ai_density_score, personal_comment, wave_number, status(枚举: draft/reviewed/approved/needs_polish/published), created_at, updated_at）
**And** 翻译通过多步骤 LLM 调用完成（call_type=translate）：第一步直译 → 第二步意译润色 → 第三步中文风格优化
**And** 每步 LLM 调用自动记录到 llm_usages 表
**And** 翻译成品存入 Material（platform=wechat, status=draft）
**And** 成品自动标注原文来源（作者/媒体名 + 原文链接）
**And** 翻译失败时 LLM fallback chain 自动切换 provider

### Story 3.2: 原文配图抓取

As a Tristan，
I want 系统从原文中抓取配图用于翻译后的内容，
So that 公众号文章有配图而不是纯文本。

**Acceptance Criteria:**

**Given** 一条 RawContent 对应的原始网页含有图片
**When** 执行配图抓取（在翻译流程中自动触发或单独执行）
**Then** 从原始 URL 页面提取主要图片 URL（过滤广告图、图标等小图）
**And** 图片下载到本地 `output/images/` 目录
**And** 图片 URL 列表存入 Material.images(JSON)
**And** 成品中包含至少 1 张来自原文的图片
**And** 图片抓取失败不阻塞翻译流程，记录日志后继续

### Story 3.3: SEO 标题生成

As a Tristan，
I want 系统为每篇翻译成品生成 2-3 个 SEO 优化标题候选，
So that 文章标题能在微信搜一搜中获得更好的排名。

**Acceptance Criteria:**

**Given** 一条已翻译的 Material（status=draft, content_translated 不为空）
**When** 执行 SEO 标题生成命令
**Then** 通过 LLM 调用（call_type=seo_title）生成 2-3 个候选标题
**And** 每个标题的前 10 个字包含核心关键词（AI 工具/大模型/ChatGPT/AI Agent 等）
**And** 候选标题存入 Material.seo_titles(JSON 数组)
**And** LLM 调用记录到 llm_usages 表

### Story 3.4: AI 文本浓度检测

As a Tristan，
I want 系统检测翻译成品的 AI 文本浓度并标记浓度过高的内容，
So that 发布的内容不被微信平台限流。

**Acceptance Criteria:**

**Given** 一条已翻译的 Material
**When** 执行浓度检测命令
**Then** 通过 LLM 调用（call_type=density_check）对成品文本进行 AI 浓度评估
**And** 浓度评分（0-100%）存入 Material.ai_density_score
**And** 浓度 <20% 的 Material 保持 draft 状态
**And** 浓度 ≥20% 的 Material status 更新为 `needs_polish`，写入 ContentEvent
**And** needs_polish 状态的内容在候选列表中标记为"需润色"
**And** LLM 调用记录到 llm_usages 表

### Story 3.5: AI 成本查询与汇总

As a Tristan，
I want 查询任意时间段的 AI 调用成本汇总，
So that 我能追踪 AI 加工的真实成本并在超出预算时及时感知。

**Acceptance Criteria:**

**Given** llm_usages 表中有 LLM 调用记录
**When** 执行成本查询命令（指定时间段）
**Then** 返回该时间段内的总 token 数（prompt + completion）、总成本、平均单次耗时
**And** 按 call_type 分类显示各环节的成本占比
**And** 按 provider 分类显示各 provider 的调用次数和成本
**And** 月度成本超过 200 元预警阈值时输出警告日志

---

## Epic 4: 内容审核、点评与管理

Tristan 可以审核成品、添加个人点评、管理温内容库，完成"人工把关"环节。

### Story 4.1: 选取发布内容

As a Tristan，
I want 从候选话题中选取当天要发布的 2-3 条内容，
So that 被选中的话题自动进入翻译加工队列。

**Acceptance Criteria:**

**Given** 候选话题列表已展示（Epic 2 完成）
**When** Tristan 指定要发布的话题编号（支持多选）
**Then** 选中的 Topic.status 更新为 `selected`，写入 ContentEvent
**And** 选取操作记录选取时间和操作者
**And** 已选取的话题在列表中标记为"已选取"状态
**And** 未选取的热话题保留在候选池中供后续选取

### Story 4.2: 成品审核与发布决策

As a Tristan，
I want 审核 AI 翻译润色后的成品并决定发布或驳回，
So that 只有质量达标的内容才能发布。

**Acceptance Criteria:**

**Given** Material 已完成翻译、SEO 标题生成和浓度检测（status=draft 或 needs_polish）
**When** Tristan 执行审核命令查看成品
**Then** 展示完整译文、AI 浓度评分、候选标题列表、配图、原文来源链接
**And** Tristan 选择"通过"时：从候选标题中选择一个作为最终标题，Material.status 更新为 `approved`
**And** Tristan 选择"驳回"时：输入驳回原因，Material.status 更新为 `draft`，可重新触发翻译
**And** 状态变更写入 ContentEvent（metadata 含审核意见）

### Story 4.3: 一句话个人点评

As a Tristan，
I want 为每篇通过审核的成品添加一句话个人点评，
So that 文章有个人观点差异化，不是纯翻译搬运。

**Acceptance Criteria:**

**Given** 一条已通过审核的 Material（status=approved）
**When** Tristan 输入个人点评文字
**Then** 点评内容存入 Material.personal_comment 字段
**And** 点评将出现在最终发布文章的指定位置（文末或文首）
**And** 点评可以修改和覆盖
**And** 点评为空时不阻塞发布流程（可选而非必须）

### Story 4.4: 温内容库管理

As a Tristan，
I want 将温内容存入内容库并在需要时取出发布，
So that 新闻淡日也有高质量内容可发。

**Acceptance Criteria:**

**Given** 话题被分类为 warm（Topic.classification=warm）
**When** 温内容自动存入内容库（classification 阶段已完成）
**Then** 温内容可按时间（created_at）、来源（source_type）、话题关键词检索
**And** Tristan 可以执行命令浏览温内容库列表
**And** Tristan 选取温内容后，该话题进入与热内容相同的翻译管道流程（Topic.status → selected → 触发翻译）
**And** 温内容取用后从温内容库移出（status 不再是 classified）

---

## Epic 5: 公众号发布与多波报道

Tristan 确认内容后，通过微信公众号 API 完成发布，支持定时窗口和重大事件多波报道——公众号管道端到端跑通。

### Story 5.1: Publication 数据模型与微信 API 草稿创建

As a Tristan，
I want 将审核通过的成品通过微信公众号 API 创建为图文草稿，
So that 我可以在公众号后台预览确认后发布。

**Acceptance Criteria:**

**Given** 一条已审核通过的 Material（status=approved，有最终标题和译文）
**When** 执行创建草稿命令
**Then** `publications` 表被创建（本 Story 含 Alembic 迁移：id, material_id(FK→materials), platform(枚举: wechat/douyin), published_at, publish_url, media_id, scheduled_at, status(枚举: pending/draft_created/publishing/published/failed), created_at, updated_at）
**And** 通过微信公众号 API 上传图片素材（Material.images 中的图片）
**And** 通过微信公众号 API 创建图文草稿（含标题、译文、配图、来源标注、个人点评）
**And** API 返回的 media_id 存入 Publication.media_id
**And** Publication.status 设为 `draft_created`，写入 ContentEvent
**And** 草稿在公众号后台可见
**And** API 调用失败时：Publication.status 设为 `failed`，记录错误日志，Material 保持 approved 状态不丢失

### Story 5.2: 微信公众号发布

As a Tristan，
I want 将草稿通过微信公众号 API 正式发布，
So that 内容在公众号主页可访问。

**Acceptance Criteria:**

**Given** 一条已创建草稿的 Publication（status=draft_created, media_id 不为空）
**When** 执行发布命令
**Then** 通过微信公众号 API 发布图文内容
**And** Publication.status 更新为 `published`，published_at 记录实际发布时间
**And** Publication.publish_url 记录文章 URL（如 API 返回）
**And** Material.status 更新为 `published`
**And** 状态变更写入 ContentEvent
**And** 发布后内容在公众号主页可访问
**And** API 失败时：Publication.status = failed，Material 保持 approved 状态，等待重试

### Story 5.3: 定时发布窗口

As a Tristan，
I want 设定发布窗口让内容在指定时间自动发布，
So that 内容在最佳推送时间（7:30-8:00、19:30）发出。

**Acceptance Criteria:**

**Given** 一条已创建草稿的 Publication
**When** Tristan 设定发布时间（如 7:30）
**Then** Publication.scheduled_at 记录计划发布时间
**And** Publication.status 设为 `pending`
**And** 到达计划时间时（±5 分钟内），系统自动执行发布
**And** 定时检查机制可通过本地 cron 或轮询脚本实现
**And** 定时发布失败时记录日志，Publication.status = failed

### Story 5.4: 发布状态查询

As a Tristan，
I want 查询任意内容的发布状态和发布时间，
So that 我能掌握所有内容的发布情况。

**Acceptance Criteria:**

**Given** publications 表中有发布记录
**When** 执行发布状态查询命令
**Then** 可查询任意内容的当前状态（pending/draft_created/publishing/published/failed）和精确发布时间
**And** 可按状态过滤列表（如查看所有 failed 的发布）
**And** 可查看完整状态变更历史（通过 ContentEvent 表）

### Story 5.5: 多波报道关联

As a Tristan，
I want 对重大 AI 发布事件生成多波次内容（速报→评测→综合分析），
So that 重大事件有深度递进的报道。

**Acceptance Criteria:**

**Given** 一个被标记为重大事件的 Topic
**When** 为同一 Topic 生成多次 Material
**Then** 每条 Material 通过 wave_number 字段标记波次（1=速报, 2=追加评测, 3=综合分析）
**And** 同一 Topic 可关联最多 3 条不同波次的 Material
**And** 后续波次的文章内容中引用前一波次的文章链接
**And** 各波次 Material 独立走审核→发布流程

---

## Epic 6: 播客与视频内容工厂（Post-MVP）

Tristan 可以将播客/YouTube 深度访谈拆解为多个独立话题，充实温内容库，保证新闻淡日有高质量内容。

### Story 6.1: 播客与视频文字稿获取

As a Tristan，
I want 获取播客和 YouTube 视频的完整文字稿，
So that 深度访谈内容可以进入翻译管道。

**Acceptance Criteria:**

**Given** 一个播客或 YouTube 视频的 URL
**When** 执行文字稿获取命令
**Then** YouTube 视频通过 transcript API 获取字幕文字稿
**And** 播客通过音频转文字服务获取文字稿
**And** 文字稿以 RawContent 形式存入数据库（source_type=deep）
**And** 文字稿内容完整，包含时间戳标记
**And** 获取失败时返回明确错误信息

### Story 6.2: 访谈拆解为独立话题

As a Tristan，
I want 将一期长访谈拆解为多个独立话题，
So that 一期 60 分钟访谈可以产出 3-5 篇独立文章。

**Acceptance Criteria:**

**Given** 一条播客/视频的完整文字稿（RawContent）
**When** 执行访谈拆解命令
**Then** 通过 LLM 将文字稿按话题分段，识别独立讨论主题
**And** 一期 60 分钟访谈被拆解为 ≥3 个独立话题
**And** 每个话题创建为独立的 Topic（classification=warm）
**And** 各话题可单独进入翻译管道（与普通 Topic 流程一致）
**And** 拆解结果记录原始文字稿来源和时间段标记

---

## Epic 7: 抖音视频管道（Phase 2）

Tristan 可以从温内容库选取内容，输入观点，自动生成并发布抖音视频。

### Story 7.1: 抖音翻译摘要生成

As a Tristan，
I want 对选定内容生成 200-500 字的翻译摘要用于抖音视频，
So that 视频脚本基于精炼的中文摘要而非全文翻译。

**Acceptance Criteria:**

**Given** 一个已选定的 Topic 用于抖音管道
**When** 执行抖音摘要生成命令
**Then** 通过 LLM 生成 200-500 字的中文翻译摘要
**And** 摘要覆盖原文核心观点
**And** 创建 Material（platform=douyin, status=draft）
**And** LLM 调用记录到 llm_usages 表

### Story 7.2: 观点输入与视频脚本生成

As a Tristan，
I want 为摘要输入个人观点角度并生成视频脚本，
So that 视频有个人观点而非纯翻译。

**Acceptance Criteria:**

**Given** 一条抖音 Material（含翻译摘要）
**When** Tristan 输入个人观点（如"这个工具解决的是XXX问题"）
**Then** 观点被保存到 Material.personal_comment
**And** 通过 LLM 基于摘要 + 观点生成 1-3 分钟视频脚本（按 250 字/分钟计算）
**And** 脚本存入 Material.content_translated 字段
**And** Tristan 可以审核并修改脚本，修改后覆盖原版本

### Story 7.3: TTS 语音合成

As a Tristan，
I want 将视频脚本转换为语音音频，
So that 视频有清晰的配音。

**Acceptance Criteria:**

**Given** 一条已审核的视频脚本
**When** 执行 TTS 合成命令
**Then** 调用 TTS 服务生成音频文件（mp3/wav）
**And** 音频文件存储在 `output/audio/` 目录
**And** 生成的音频可正常播放且语音清晰
**And** TTS 服务失败时返回明确错误信息

### Story 7.4: PPT 视频生成与合成

As a Tristan，
I want 生成 PPT 风格视频画面并与语音合成完整视频，
So that 得到可发布的抖音视频成品。

**Acceptance Criteria:**

**Given** 一条视频脚本和对应的 TTS 音频文件
**When** 执行视频生成命令
**Then** 生成 PPT 风格的视频画面（含标题文字和配图）
**And** 画面与语音节奏对应
**And** 音频和画面合成为完整视频文件（mp4）
**And** 输出视频可正常播放，音画同步
**And** 视频文件存储在 `output/video/` 目录

### Story 7.5: 视频预览与抖音发布

As a Tristan，
I want 预览视频成品并通过浏览器自动化发布到抖音，
So that 视频发布不需要手动操作抖音 App。

**Acceptance Criteria:**

**Given** 一条已生成的视频成品
**When** Tristan 执行预览命令
**Then** 视频可在本地播放预览，预览画面与最终发布版本一致
**And** Tristan 确认后执行抖音发布命令
**And** 通过 Playwright 浏览器自动化上传视频到抖音
**And** 发布后视频在抖音可搜索到
**And** Publication 记录创建（platform=douyin, status=published）
**And** 浏览器 session 数据存储在 data/browser_contexts/（.gitignore）

---

## Epic 8: 平台数据分析（Phase 2+）

Tristan 可以追踪内容表现数据，用数据驱动选题和运营策略优化。

### Story 8.1: 公众号文章数据获取

As a Tristan，
I want 从微信公众号后台获取已发布文章的阅读量、完读率、在看数、分享数，
So that 我能了解每篇文章的实际表现。

**Acceptance Criteria:**

**Given** 有已发布的公众号文章（Publication.status=published, platform=wechat）
**When** 执行数据拉取命令（发布 48 小时后）
**Then** 获取该文章的阅读量、完读率、在看数、分享数
**And** 数据存入数据库（需新建 article_metrics 表或扩展 publications 表）
**And** 各项指标数值可查询

### Story 8.2: 搜一搜关键词排名追踪

As a Tristan，
I want 追踪文章在微信搜一搜中的关键词排名，
So that 我能评估 SEO 标题策略的效果。

**Acceptance Criteria:**

**Given** 指定目标关键词（如"AI 工具"、"大模型"）
**When** 执行排名追踪命令
**Then** 返回该关键词下本账号文章的排名位置
**And** 排名历史数据可追溯

### Story 8.3: 周度/月度效果汇总

As a Tristan，
I want 生成内容效果汇总报告，
So that 我能看到整体趋势和 Top 内容。

**Acceptance Criteria:**

**Given** 积累了一段时间的文章数据
**When** 执行汇总报告命令（指定周度或月度）
**Then** 报告包含：各指标（阅读量、完读率、在看数、分享数）的本期均值和趋势
**And** Top 5 表现最好的文章排名
**And** 本期 vs 上期对比数据
**And** 报告输出为 Markdown 格式

---

## Epic 9: 多平台分发与运营移交（Phase 3+）

April 可以独立审核发布内容，系统支持多平台一键分发。

### Story 9.1: 非技术用户简化操作界面

As a April，
I want 通过简化界面浏览和操作待审核内容，
So that 我不需要懂命令行也能完成日常运营。

**Acceptance Criteria:**

**Given** 系统中有待审核的 Material
**When** April 打开操作界面（Web 界面或 Telegram Bot）
**Then** 可以看到待审核内容列表，无需命令行操作
**And** 每条内容展示标题、摘要、AI 浓度评分
**And** 界面简洁易懂，无技术术语

### Story 9.2: 运营审核与发布

As a April，
I want 审核成品并放行发布或标记驳回，
So that 我能完成每天的内容审核工作。

**Acceptance Criteria:**

**Given** April 在简化界面中查看一条待审核内容
**When** April 点击"放行"
**Then** 内容自动进入发布队列（Material.status → approved → 触发发布流程）
**And** April 点击"驳回"时可输入驳回原因
**And** 驳回的内容回到待修改状态（Material.status → draft）
**And** 审核操作记录在 ContentEvent 中

### Story 9.3: 多平台内容分发

As a Tristan，
I want 将公众号内容一键分发到头条、知乎、小红书，
So that 同一内容覆盖更多平台不需要重复操作。

**Acceptance Criteria:**

**Given** 一条已在公众号发布的 Material
**When** 执行多平台分发命令
**Then** 内容自动适配各平台格式要求
**And** 同一内容在 ≥2 个平台成功发布
**And** 每个平台创建独立的 Publication 记录

### Story 9.4: 播客音频分发

As a Tristan，
I want 将公众号内容转换为音频通过播客平台分发，
So that 内容覆盖到音频消费场景。

**Acceptance Criteria:**

**Given** 一条已发布的公众号文章
**When** 执行播客转换命令
**Then** 通过 TTS 将文章内容转换为音频文件
**And** 音频文件可在播客平台正常收听
**And** 音频元数据（标题、描述、封面）自动生成
**And** Publication 记录创建（platform=podcast）
