---
project_name: 'ai-post'
user_name: 'Tristan'
date: '2026-02-28'
sections_completed: ['technology_stack', 'python_rules', 'framework_rules', 'testing_rules', 'code_quality', 'dev_workflow', 'critical_rules']
status: 'complete'
rule_count: 42
optimized_for_llm: true
---

# Project Context for AI Agents

_This file contains critical rules and patterns that AI agents must follow when implementing code in this project. Focus on unobvious details that agents might otherwise miss._

---

## Project Overview

**项目:** ai-post — 海外优质 AI 领域内容自动化二创并发布到中文平台
**核心方案文档:** `_bmad-output/brainstorming/brainstorming-session-2026-02-26.md`
**赛道调研报告:** `docs/海外内容搬运赛道调研报告.md`

**双管道架构:**
- **微信公众号管道** — 翻译为主，轻加工，AI 自动化程度高
- **抖音管道** — 观点为主，重加工，human in the loop 介入多

**MVP 目标:** 第一周跑通微信公众号管道

---

## Technology Stack & Versions

- **Python** >=3.12, <3.13 (uv 管理依赖和虚拟环境)
- **SQLite** — 本地文件数据库（data/ai-post.db），MVP 阶段不依赖 Docker
- **Docker** — MVP 阶段不使用，后续按需引入（如切换 PostgreSQL 或部署 TTS 服务时）

### AI Services
- **MiniMax 2.5** (国内版) — 主力尝试：翻译、改写、脚本生成
- **OpenAI API** — 备选：MiniMax 不满足时切换
- **Claude API** (Anthropic SDK) — 备选
- **MiniMax Audio 国际版** — TTS 语音合成
- **PPT/视频生成** — 待定（可能字节系工具）
- **自研轻量抽象层** — 统一 LLM 调用接口，不用 LangChain

### Data Layer
- **SQLAlchemy 2.0** — ORM（连接 SQLite，后续可切换 PostgreSQL 只改连接字符串）
- **Alembic** — 数据库迁移（必须开启 `render_as_batch=True` 以支持 SQLite）

### Publishing
- **微信公众号官方 API** — 图文发布
- **Playwright** — 浏览器自动化（抖音等平台发布）
- **social-auto-upload** (开源参考) — 多平台自动上传

### Development
- **Claude Code / Cursor** — 开发环境
- **pydantic-settings** — 环境变量和配置管理
- **uv** — 包管理和虚拟环境
- **ruff** — 代码格式化和 lint
- **loguru** — 日志
- **pytest** — 测试（后续加入）

## Critical Implementation Rules

### Python Rules

- 函数签名必须有参数和返回值 type hints，内部变量不强制
- 统一用 **httpx** 做 HTTP 请求，**禁止使用 requests 库**（httpx 同时支持同步和异步）
- MVP 阶段不强制 async，用 `httpx.Client` 同步模式。后续优化时统一切换 async
- 字符串格式化统一用 f-string
- import 顺序：stdlib → third-party → local，由 ruff 自动排序
- 异常处理：捕获具体异常类型，禁止裸 except。MVP 阶段 try/except + loguru 记录 + raise
- 每个 tool 同时支持函数调用和 CLI 调用（函数入口 + argparse CLI 入口）
- **Pydantic models** 用于 API 输入输出和配置验证；**SQLAlchemy models** 用于数据库。两者不混用
- 配置通过 pydantic-settings 从 .env 加载，禁止直接使用 `os.getenv()`
- 新建文件必须放在 src/ 下对应模块目录中，不在项目根目录创建 Python 文件

### Framework-Specific Rules

#### LLM 抽象层
- 定义统一接口类（如 LLMProvider），所有模型调用通过接口
- 每个 provider（MiniMax、OpenAI、Claude）为独立实现文件
- 调用方不直接 import 具体 provider，通过配置切换
- 每次调用自动记录 token 用量、cost、duration 到数据库（内置于抽象层）

#### SQLAlchemy + SQLite
- 使用 SQLAlchemy 2.0 风格（select() 而非 query()）
- Model 定义放在 src/db/models/ 目录，按领域拆分文件，通过 __init__.py 统一导出
- Session 使用 context manager 模式（with Session() as session:），不手动 commit/rollback
- 迁移用 Alembic，必须开启 `render_as_batch=True`（SQLite 不支持部分 ALTER TABLE）
- SQLite 数据库文件路径：data/ai-post.db
- **切换 PostgreSQL 的触发条件：** 多管道并发写入冲突 / 多设备同时访问 / 数据量超出 SQLite 性能

#### Pydantic Schemas
- API 输入输出和配置验证的 schema 放在 src/schemas/ 目录
- 与 src/db/models/ 平行但严格分开

#### Playwright
- 浏览器自动化脚本放在 src/publishers/ 下，每个平台一个文件
- 登录态通过持久化 browser context 保持，存储在 data/browser_contexts/（已加 .gitignore）
- publisher 核心逻辑（内容格式化、参数准备）与浏览器操作分离，核心逻辑可独立测试

### Testing Rules

- 测试框架用 pytest
- MVP 阶段 tests/ 目录平铺，后续测试多了再按模块整理
- 测试文件命名 test_*.py，测试函数命名 test_动词_场景
- LLM 抽象层必须有测试，其他模块 MVP 阶段不强制
- LLM 调用在测试中用 mock provider 替换，不调用真实 API
- 测试数据库用 SQLite 内存模式（sqlite:///:memory:），与生产同引擎
- tests/fixtures/ 存放样本数据文件（如抓取返回的 JSON），开发和测试共用

### Code Quality & Style Rules

- ruff 负责格式化和 lint，通过 `make lint` 执行（封装 ruff check --fix && ruff format）
- 命名规范：文件名 snake_case，类名 PascalCase，函数/变量 snake_case，常量 UPPER_SNAKE_CASE
- tool 主函数必须有 docstring（Claude Code 调度时需要读取），其他内部函数不强制
- 只在逻辑不直观时加注释，不写废话注释
- 单个文件建议不超过 300 行，超过则考虑按职责拆分
- 不为了抽象而抽象，除非内联影响可读性

### Development Workflow Rules

- 使用 git，commit message 用中文，格式：类型(范围): 描述
- commit 类型：feat / fix / refactor / chore / docs
- 按功能点 commit，粒度粗一点（如"抓取 HackerNews 并存入数据库"为一个 commit）
- Makefile 作为开发命令入口：make setup / make lint / make test / make db-migrate / make db-reset
- make setup 一键初始化：uv sync → 从 .env.example 创建 .env → 运行 migration
- make db-reset：删除 data/ai-post.db → 重跑 migration
- .env 文件不提交 git，提供 .env.example 作为模板
- uv.lock 必须提交 git，保证环境可复现
- data/ 和 output/ 目录加入 .gitignore

### Critical Don't-Miss Rules

#### 禁止事项
- 禁止安装 requests 库，统一用 httpx
- 禁止使用 os.getenv()，统一用 pydantic-settings
- 禁止在代码中硬编码 API key、密码、token 等敏感信息
- 禁止直接 print 调试，用 loguru 的 logger
- 禁止在日志中输出完整 API key 或用户敏感数据，必要时脱敏处理

#### 架构红线
- 两条管道的加工和发布逻辑独立，消息源抓取模块（src/sources/）可以共享
- 每个 tool 必须可以脱离 Claude Code 独立运行
- 不做过早抽象——先跑通再优化，先硬编码再提取通用逻辑
- 数据库 schema 变更必须通过 Alembic migration，禁止手动执行 SQL DDL

#### 安全规则
- .env 和 data/browser_contexts/ 绝不提交 git
- 数据库连接字符串从环境变量读取
- Playwright 的 cookie/session 数据视为敏感信息

---

## Usage Guidelines

**For AI Agents:**
- Read this file before implementing any code
- Follow ALL rules exactly as documented
- When in doubt, prefer the more restrictive option
- Refer to core docs for business context: `_bmad-output/brainstorming/brainstorming-session-2026-02-26.md`

**For Humans:**
- Keep this file lean and focused on agent needs
- Update when technology stack changes
- Remove rules that become obvious over time

Last Updated: 2026-02-28
