---
stepsCompleted: [1, 2, 3, 4, 5, 6, 7, 8]
lastStep: 8
status: 'complete'
completedAt: '2026-03-12'
inputDocuments:
  - '_bmad-output/planning-artifacts/prd.md'
  - '_bmad-output/planning-artifacts/prd-v1-cli.md'
  - '_bmad-output/planning-artifacts/architecture.md'
  - '_bmad-output/planning-artifacts/ux-design-specification.md'
  - '_bmad-output/project-context.md'
  - 'docs/使用手册.md'
workflowType: 'architecture'
project_name: 'ai-post'
user_name: 'Tristan'
date: '2026-03-12'
---

# Architecture Decision Document — Web Frontend

_This document builds collaboratively through step-by-step discovery. Sections are appended as we work through each architectural decision together._

## Project Context Analysis

### Requirements Overview

**功能需求分析（27 FR）：**

| 类别 | FR 数量 | 架构含义 |
|------|---------|---------|
| 管道执行与控制（FR1-5） | 5 | 需要将 CLI 的 make 命令封装为 API 端点；需要任务执行状态追踪和进度反馈机制 |
| 候选浏览与选题（FR6-9） | 4 | 数据查询 API（筛选/排序/分页）；话题详情聚合查询 |
| 素材生成与编辑（FR10-15） | 6 | LLM 调用任务的异步触发和结果轮询；素材 CRUD API；内容编辑保存 |
| 历史数据与追踪（FR16-19） | 4 | 跨表关联查询（话题→原始内容→来源→处理事件）；全链路追踪 |
| 消息源监控（FR20-21） | 2 | 只读查询，复杂度低 |
| 成本报告（FR22-24） | 3 | 聚合统计查询（按时间/环节/提供商分组） |
| 系统配置（FR25-27） | 3 | 运行时配置读写 API；敏感信息（API Key）的安全处理 |

**非功能需求（架构驱动型）：**

| NFR 类别 | 关键约束 | 架构影响 |
|---------|---------|---------|
| CLI 兼容性 | Web 和 CLI 共用同一数据库和业务逻辑层 | 必须提取 service 层，CLI 和 Web 都调用 service 而非各自直连 DB |
| 后端处理性能 | LLM 批量调用需并行处理（用户已反馈串行太慢） | 需要异步任务执行框架；影响 CLI 和 Web 两个入口 |
| 安全 | 本地/内网运行，低优先级 | 不做认证鉴权，但 API Key 配置接口需脱敏处理 |

**UX 架构含义：**

| UX 决策 | 架构影响 |
|---------|---------|
| 8 个页面，CMS 式侧边栏导航 | 前端路由 8 个一级页面，结构简单 |
| 表格+行展开+详情页模式 | 需要列表查询 API（分页/筛选/排序）+ 详情查询 API |
| 管道步骤流视图（进度反馈） | 需要任务状态轮询 API（MVP 不要求 WebSocket） |
| 素材内联编辑 | 需要 PATCH API 支持部分字段更新 |
| 桌面浏览器专用，成熟组件库 | 前端复杂度可控，组件库覆盖绝大部分场景 |
| 渐进式信息展示 | 前端分层加载（列表→展开→详情），减少单次 API 数据量 |

### Scale & Complexity

- **主要领域：** Web Frontend + API 层（在已有 CLI 管道之上）
- **复杂度：** 中等 — 前端本身是标准 CMS 后台，复杂度在于后端 service 层提取和异步任务管理
- **预估架构组件：** ~6 个（前端 SPA、API 路由层、Service 层、异步任务管理、现有 DB 层、现有 LLM 层）

### Technical Constraints & Dependencies

**现有系统约束：**

| 约束 | 来源 | 影响 |
|------|------|------|
| Python 3.12 + SQLAlchemy 2.0 + SQLite | 已有技术栈 | 后端 API 框架必须 Python 生态 |
| 19 个 make 命令 = 19 个业务操作 | 使用手册 | API 端点数量的基准线 |
| 各模块直连 DB，无 service 层 | 现有代码结构 | 需要重构提取 service 层，或 API 层直接调用现有函数 |
| LLM 调用同步串行 | 现有实现 | 并行化改造同时惠及 CLI 和 Web |
| pydantic-settings 管理配置 | project-context 规则 | 运行时配置修改需要额外存储机制（DB 或独立配置文件） |

**已确认的技术选型：**

| 组件 | 选择 | 理由 |
|------|------|------|
| 后端框架 | FastAPI | 原生 async + OpenAPI 自动生成 + Pydantic 集成，直接 import 现有 Python 模块 |
| LLM 框架 | 不引入（保持自研抽象层） | 5 个固定调用点，无 chain/agent/RAG 需求，LangChain 依赖代价不成比例 |

**待架构决策：**

| 组件 | 候选 | 决策点 |
|------|------|--------|
| 前端框架 | React / Vue | 需考虑组件库生态匹配 |
| 组件库 | Ant Design / Arco Design / shadcn/ui | UX 要求 CMS 式企业后台组件 |
| 异步任务 | asyncio 进程内 / Celery / ARQ | MVP 复杂度与可靠性权衡 |

### Cross-Cutting Concerns

1. **Service 层提取** — 贯穿所有 FR。现有代码是"模块函数 + CLI 入口"结构，Web 需要调用同样的业务逻辑。选择：提取独立 service 层 vs API 层直接调用现有模块函数
2. **异步任务管理** — 贯穿 FR1-5（管道执行）和 FR10-13（素材生成）。LLM 调用耗时长（秒级到分钟级），Web 需要非阻塞执行 + 进度查询
3. **API 设计一致性** — 27 个 FR 对应的 API 端点需要统一的请求/响应格式、错误处理、分页约定
4. **运行时配置管理** — FR25-27 要求在 Web 上修改模型配置和 API Key。现有 pydantic-settings 从 .env 加载，是启动时读取，不支持运行时修改。需要配置持久化机制
5. **数据一致性** — Web 和 CLI 双入口并行操作同一 DB，SQLite 单写者锁可能导致冲突

### Architecture Deviations from PRD

| 偏差点 | PRD 描述 | 架构建议 | 理由 |
|--------|---------|---------|------|
| Service 层 | PRD 说"共用同一套业务逻辑层" | 现有代码没有 service 层，需要新建或以最小改动适配 | 这是架构核心决策，影响改造范围 |
| 配置管理 | FR25-27 要求 Web 上修改配置 | .env 是静态文件，运行时修改需要额外存储机制（DB 或独立配置文件） | pydantic-settings 不支持运行时写回 |
| LLM 并行 | NFR 要求并行处理 | 这是对现有 CLI 管道的改造，不仅仅是 Web 层需求 | 影响范围超出 Web 架构 |

## Starter Template Evaluation

### Primary Technology Domain

全栈 Web 应用（Python FastAPI 后端 + Vue 3 前端 SPA），在已有 CLI 管道之上新增 Web 层。

### Starter Options Considered

| 选项 | 评估 | 结论 |
|------|------|------|
| vue-vben-admin | 功能丰富的 Vue 3 Admin 模板，但过于重型，内置大量不需要的功能（权限/多语言/主题切换等） | 不适用 — 过度复杂 |
| Ant Design Pro Vue | Ant Design Vue 官方中后台模板，但绑定特定架构模式 | 不适用 — 模板约束过多 |
| create-vue 手动初始化 | Vue 官方脚手架，最小化起步，按需添加 | **推荐** |

### Selected Approach: create-vue 手动初始化

**理由：**
- 8 个页面的标准 CMS 后台，不需要重型 Admin 模板的权限/主题/国际化等功能
- 手动初始化可以完全控制项目结构，避免模板带来的冗余代码
- Ant Design Vue 作为组件库引入即可，不需要绑定模板的架构约束

**初始化命令：**

```bash
npm create vue@latest ai-post-web -- --typescript --router --pinia
cd ai-post-web
npm install ant-design-vue@4 @ant-design/icons-vue axios
```

**完整前端技术栈：**

| 组件 | 选择 | 理由 |
|------|------|------|
| 框架 | Vue 3 (Composition API) | 模板语法直观，CMS 后台中文生态强 |
| 组件库 | Ant Design Vue 4.x | CMS 后台最佳匹配，Table/Steps/Form/Tag 等直接覆盖 UX 需求 |
| 构建工具 | Vite | Vue 官方推荐，开发体验快 |
| 路由 | Vue Router | 标准选择，8 个一级路由 |
| 状态管理 | Pinia | Vue 3 官方推荐，轻量直观 |
| HTTP 客户端 | axios | 前端标准，拦截器/错误处理方便 |
| TypeScript | 是 | 类型安全，配合后端 OpenAPI 自动生成类型 |

**完整后端技术栈：**

| 组件 | 选择 | 理由 |
|------|------|------|
| Web 框架 | FastAPI | 原生 async + OpenAPI + Pydantic，直接 import 现有模块 |
| ASGI 服务器 | uvicorn | FastAPI 标准搭配 |
| 现有依赖 | SQLAlchemy 2.0 / Alembic / pydantic-settings / loguru / httpx | 全部保留复用 |

**Note:** 前端项目放在 `web/` 目录下，与现有 `src/` 平行。后端 API 代码放在 `src/api/` 下，复用现有 Python 模块。

## Core Architectural Decisions

### Decision 1: Service 层策略

**决策：完整 service 层提取**

新建 `src/services/` 目录，将现有模块的业务逻辑封装为 service 函数。CLI（`__main__.py`）和 Web（`src/api/routers/`）都调用 service 层，不再直接操作 DB。

**理由：**
- CLI 和 Web 共用同一套业务函数，单点维护
- 边界清晰：router 处理 HTTP，service 处理业务，model 处理数据
- 现有模块函数签名已比较干净，提取工作量可控

**调用链路：**

```
CLI (__main__.py) ──→ services/ ──→ pipeline/ / platforms/ / sources/ ──→ db/
Web (api/routers/) ──→ services/ ──→ pipeline/ / platforms/ / sources/ ──→ db/
```

### Decision 2: 异步任务管理

**决策：FastAPI BackgroundTasks + 轻量内存状态 + DB 状态轮询**

**机制：**
- 管道步骤和素材生成通过 FastAPI BackgroundTasks 在后台执行
- 简单内存 dict 记录当前执行中的步骤（`{"pipeline_dedup": "running"}`）
- 前端轮询 DB 中实体状态字段获取处理进度（topics.status、materials.status 等）
- 进程重启后内存状态丢失，单用户场景重新触发即可

**理由：**
- 零外部依赖（不需要 Redis/Celery）
- 管道步骤已在 DB 中维护状态字段，天然支持进度查询
- 单用户低并发，不需要分布式任务队列
- 挂了就重跑，不需要任务持久化

**前端轮询策略：**
- 触发任务后，前端每 2-3 秒轮询 `/api/v1/pipeline/status` 获取各步骤执行状态
- 步骤完成后轮询对应数据接口获取结果统计

### Decision 3: API 设计约定

**决策：RESTful API，统一约定**

| 约定 | 规范 |
|------|------|
| URL 格式 | `/api/v1/{resource}` |
| 列表分页 | `?page=1&page_size=20` → 响应 `{ data: [], total, page, page_size }` |
| 筛选 | Query params：`?classification=hot&status=scored` |
| 排序 | `?sort_by=consensus_score&sort_order=desc` |
| 单条响应 | `{ data: {} }` |
| 错误响应 | `{ detail: string, code?: string }`（FastAPI HTTPException 默认格式） |
| 部分更新 | `PATCH /api/v1/{resource}/{id}` |
| 任务触发 | `POST /api/v1/pipeline/{step}/run` → 返回 `{ task_id, status: "started" }` |

**API 端点清单（基于 FR 映射）：**

| 模块 | 端点 | 方法 | 对应 FR |
|------|------|------|---------|
| 管道 | `/api/v1/pipeline/status` | GET | FR3 |
| 管道 | `/api/v1/pipeline/{step}/run` | POST | FR1-2, FR5 |
| 管道 | `/api/v1/pipeline/{step}/logs` | GET | FR4 |
| 话题 | `/api/v1/topics` | GET | FR6-7, FR16-17 |
| 话题 | `/api/v1/topics/{id}` | GET | FR8, FR18-19 |
| 话题 | `/api/v1/topics/{id}/trace` | GET | FR18 |
| 素材 | `/api/v1/materials` | GET | FR14, FR16 |
| 素材 | `/api/v1/materials/{id}` | GET/PATCH | FR14-15 |
| 素材 | `/api/v1/materials/generate` | POST | FR10 |
| 素材 | `/api/v1/materials/{id}/seo-titles` | POST | FR11 |
| 素材 | `/api/v1/materials/{id}/extract-images` | POST | FR12 |
| 素材 | `/api/v1/materials/{id}/density-check` | POST | FR13 |
| 消息源 | `/api/v1/sources` | GET | FR20-21 |
| 成本 | `/api/v1/costs/report` | GET | FR22-24 |
| 配置 | `/api/v1/settings` | GET/PUT | FR25-27 |

### Decision 4: 运行时配置管理

**决策：DB 配置表 + .env 引导分层**

**分层策略：**

| 层级 | 存储 | 内容 | 修改方式 |
|------|------|------|---------|
| 引导层 | `.env` | DATABASE_URL、API Key 等启动必需项 | 手动编辑文件 |
| 运行时层 | DB `settings` 表 | 默认模型、模型价格、fallback chain 顺序、阈值参数等 | Web API 修改 |

**加载优先级：** DB 运行时配置 > .env 默认值

**Settings 表结构：**

```
settings
├── key (VARCHAR, PK)     # e.g. "llm.default_model", "llm.pricing.minimax"
├── value (TEXT, JSON)     # JSON 编码的值
├── category (VARCHAR)     # 分组：llm / scoring / classify / ...
├── updated_at (DATETIME)
└── description (VARCHAR)  # 配置说明
```

**安全处理：** API Key 在 GET 响应中脱敏（`sk-****abcd`），PUT 时接受完整值写入

### Decision 5: 项目结构

```
ai-post/
├── src/
│   ├── api/                    # 新增：FastAPI 应用
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI app 入口 + 静态文件 serve
│   │   ├── deps.py             # 依赖注入（DB session）
│   │   ├── tasks.py            # 后台任务状态管理（内存 dict）
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── pipeline.py     # 管道执行 API
│   │       ├── topics.py       # 候选话题 API
│   │       ├── materials.py    # 素材 API
│   │       ├── sources.py      # 消息源 API
│   │       ├── costs.py        # 成本报告 API
│   │       └── settings.py     # 系统配置 API
│   │
│   ├── services/               # 新增：业务逻辑层
│   │   ├── __init__.py
│   │   ├── pipeline_service.py # 管道执行编排
│   │   ├── topic_service.py    # 话题查询/追踪
│   │   ├── material_service.py # 素材生成/编辑
│   │   ├── source_service.py   # 消息源状态
│   │   ├── cost_service.py     # 成本聚合
│   │   └── settings_service.py # 配置管理
│   │
│   ├── config/                 # 现有
│   ├── db/                     # 现有（新增 settings model）
│   ├── llm/                    # 现有
│   ├── pipeline/               # 现有
│   ├── platforms/              # 现有
│   ├── schemas/                # 现有（扩展 API request/response schemas）
│   └── sources/                # 现有
│
├── web/                        # 新增：Vue 前端
│   ├── src/
│   │   ├── api/                # axios 封装 + API 调用函数
│   │   ├── views/              # 8 个页面组件
│   │   ├── components/         # 可复用组件（管道步骤流等）
│   │   ├── stores/             # Pinia stores
│   │   ├── router/             # Vue Router
│   │   └── types/              # TypeScript 类型
│   ├── package.json
│   └── vite.config.ts          # 开发时代理到 FastAPI
│
├── Makefile                    # 扩展：make dev-api / make dev-web / make dev
└── ...

```

**关键边界：**
- `src/api/routers/` → 只做 HTTP 处理，调用 `src/services/`
- `src/services/` → 业务逻辑编排，调用 `src/pipeline/`、`src/platforms/` 等现有模块
- `web/` → 独立 npm 项目，开发时 Vite 代理到 FastAPI（localhost:8000）
- 生产环境 FastAPI serve `web/dist/` 静态文件，单进程部署

### Decision Impact Analysis

**实现优先序列：**

1. `src/services/` — 从现有模块提取 service 函数（CLI 改为调用 service）
2. `src/api/` — FastAPI 应用 + 路由 + 后台任务
3. `src/db/models/setting.py` — 新增 settings 表 + Alembic 迁移
4. `web/` — Vue 前端初始化 + 页面逐个开发

**跨组件依赖：**

```
web/ ──HTTP──→ src/api/routers/ ──→ src/services/ ──→ src/pipeline/
                                                   ──→ src/platforms/
                                                   ──→ src/sources/
                                                   ──→ src/llm/
                                                   ──→ src/db/
CLI (__main__.py) ──→ src/services/ ──→ (同上)
```

## Implementation Patterns & Consistency Rules

### Naming Patterns

**API JSON 字段命名：全链路 snake_case**

内部工具不遵循公共 API 的 camelCase 惯例，一致性优先。Python 后端自然输出 snake_case，前端 TypeScript 类型定义也用 snake_case，避免任何转换层。

**Vue 前端命名：**

| 元素 | 规则 | 示例 |
|------|------|------|
| 组件文件 | PascalCase.vue | `TopicList.vue`、`PipelineControl.vue` |
| 页面文件 | PascalCase + View 后缀 | `DashboardView.vue`、`TopicsView.vue` |
| TypeScript 类型 | PascalCase | `Topic`、`Material`、`PipelineStatus` |
| 变量/函数 | camelCase（JS 规范） | `const topicList`、`function fetchTopics()` |
| API 响应字段 | snake_case（与后端一致） | `topic.consensus_score`、`material.ai_density_score` |
| Pinia store | camelCase，use 前缀 | `useTopicStore`、`usePipelineStore` |
| CSS class | kebab-case（Ant Design Vue 默认） | `.topic-list`、`.pipeline-step` |

**API 端点命名：**

| 规则 | 示例 |
|------|------|
| 资源名复数、kebab-case | `/api/v1/topics`、`/api/v1/raw-contents` |
| 动作用 POST + 动词 | `POST /api/v1/pipeline/dedup/run` |
| 嵌套资源用路径 | `/api/v1/topics/{id}/trace` |

**Service 层命名：**

| 元素 | 规则 | 示例 |
|------|------|------|
| 文件名 | `{domain}_service.py` | `topic_service.py`、`pipeline_service.py` |
| 函数名 | `{动词}_{名词}` | `list_topics()`、`run_pipeline_step()`、`get_cost_report()` |
| 返回类型 | Pydantic schema 或 dict | 不返回 SQLAlchemy model 对象到 router 层 |

### Structure Patterns

**前端目录约定：**

```
web/src/
├── api/                    # API 调用层
│   ├── client.ts           # axios 实例配置（baseURL、错误拦截）
│   ├── pipeline.ts         # 管道相关 API 函数
│   ├── topics.ts           # 话题相关 API 函数
│   ├── materials.ts        # 素材相关 API 函数
│   └── ...                 # 按后端 router 模块对应
├── views/                  # 页面组件（对应路由）
│   ├── DashboardView.vue
│   ├── PipelineView.vue
│   ├── TopicsView.vue
│   ├── MaterialDetailView.vue
│   ├── HistoryView.vue
│   ├── SourcesView.vue
│   ├── CostsView.vue
│   └── SettingsView.vue
├── components/             # 可复用组件
│   ├── PipelineSteps.vue   # 管道步骤流组件
│   ├── TopicExpandRow.vue  # 话题展开行
│   └── ...
├── stores/                 # Pinia stores
│   ├── pipeline.ts
│   ├── topics.ts
│   └── ...
├── router/
│   └── index.ts
└── types/                  # TypeScript 类型
    ├── topic.ts
    ├── material.ts
    └── ...
```

**规则：**
- `api/` 下每个文件对应后端一个 router 模块，函数名与后端 service 函数对应
- `views/` 下每个文件对应一个路由页面，命名 `XxxView.vue`
- `components/` 只放被 2+ 个页面复用的组件，页面内私有组件放页面文件里
- `types/` 下类型定义与后端 Pydantic schema 字段名一致（snake_case）

### Format Patterns

**API 响应格式：**

```typescript
// 列表响应
{
  data: Topic[],
  total: number,
  page: number,
  page_size: number
}

// 单条响应
{
  data: Topic
}

// 任务触发响应
{
  task_id: string,
  status: "started" | "already_running"
}

// 错误响应（FastAPI 默认）
{
  detail: string
}
```

**日期时间格式：**

| 场景 | 格式 |
|------|------|
| API 传输 | ISO 8601 字符串 `"2026-03-12T06:30:00Z"` |
| 前端展示 | 北京时间，格式 `YYYY-MM-DD HH:mm` |

### Process Patterns

**前端加载状态（统一模式）：**

```typescript
// 每个 Pinia store 统一模式
const loading = ref(false)
const error = ref<string | null>(null)

async function fetchData() {
  loading.value = true
  error.value = null
  try {
    // API call
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
```

**管道任务轮询模式：**

```typescript
// 触发任务后启动轮询
async function runStep(step: string) {
  await api.pipeline.runStep(step)
  const interval = setInterval(async () => {
    const status = await api.pipeline.getStatus()
    if (status[step] !== 'running') {
      clearInterval(interval)
      await refreshData()
    }
  }, 3000)  // 每 3 秒轮询
}
```

**错误处理分层：**

| 层级 | 处理方式 |
|------|---------|
| axios 拦截器 | 统一处理 HTTP 错误（500 → 通用错误提示） |
| API 函数 | 抛出业务错误（让调用方决定如何处理） |
| 页面组件 | 捕获错误，展示用户友好的错误信息 + 重试按钮 |

**后端错误处理：**

| 层级 | 处理方式 |
|------|---------|
| Router | 捕获 service 异常，转为 HTTPException |
| Service | 抛出业务异常（自定义异常类） |
| 现有模块 | 保持现有 loguru + raise 模式不变 |

### Enforcement Guidelines

**AI Agent 必须遵循（Web 层新增规则）：**

1. API JSON 字段用 snake_case，禁止 camelCase
2. Vue 组件文件用 PascalCase，页面文件加 View 后缀
3. API 调用函数放 `web/src/api/` 下，不在组件中直接调用 axios
4. Pinia store 每个文件对应一个领域，命名 `use{Domain}Store`
5. 后端 router 不含业务逻辑，只做参数解析和调用 service
6. Service 函数不返回 SQLAlchemy model 对象，转为 dict 或 Pydantic schema
7. 前端轮询间隔统一 3 秒，不在组件中硬编码不同间隔
8. TypeScript 类型定义与后端 Pydantic schema 字段名一致

## Project Structure & Boundaries

### Complete Project Directory Structure

```
ai-post/
├── pyproject.toml              # 现有 + 新增 fastapi/uvicorn 依赖
├── uv.lock
├── Makefile                    # 现有 + 新增 dev-api / dev-web / dev
├── alembic.ini                 # 现有
├── .env.example                # 现有（扩展 Web 相关配置）
├── .env                        # 现有（.gitignore）
├── .gitignore                  # 现有（扩展 web/node_modules、web/dist）
│
├── src/
│   ├── __init__.py
│   │
│   ├── api/                        # 新增：FastAPI 应用
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI app 入口、CORS、静态文件 serve
│   │   ├── deps.py                 # 依赖注入：get_db_session
│   │   ├── tasks.py                # 后台任务状态管理（内存 dict）
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── pipeline.py         # POST /{step}/run, GET /status, GET /{step}/logs
│   │       ├── topics.py           # GET /topics, GET /topics/{id}, GET /topics/{id}/trace
│   │       ├── materials.py        # GET/PATCH /materials/{id}, POST /generate...
│   │       ├── sources.py          # GET /sources
│   │       ├── costs.py            # GET /costs/report
│   │       └── settings.py         # GET/PUT /settings
│   │
│   ├── services/                   # 新增：业务逻辑层
│   │   ├── __init__.py
│   │   ├── pipeline_service.py     # run_step(), get_pipeline_status(), get_step_logs()
│   │   ├── topic_service.py        # list_topics(), get_topic_detail(), get_topic_trace()
│   │   ├── material_service.py     # generate_material(), update_material(), run_seo_titles()...
│   │   ├── source_service.py       # list_sources()
│   │   ├── cost_service.py         # get_cost_report()
│   │   └── settings_service.py     # get_settings(), update_settings()
│   │
│   ├── config/                     # 现有
│   │   ├── __init__.py
│   │   └── settings.py             # 扩展：支持从 DB settings 表读取运行时配置
│   │
│   ├── db/                         # 现有
│   │   ├── __init__.py
│   │   ├── session.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── source.py
│   │   │   ├── raw_content.py
│   │   │   ├── topic.py
│   │   │   ├── material.py
│   │   │   ├── publication.py
│   │   │   ├── llm_usage.py
│   │   │   ├── content_event.py
│   │   │   ├── base.py
│   │   │   └── setting.py          # 新增：运行时配置表
│   │   └── migrations/
│   │       ├── env.py
│   │       └── versions/
│   │
│   ├── schemas/                    # 现有（扩展 API schemas）
│   │   ├── __init__.py
│   │   ├── source.py
│   │   ├── topic.py                # 新增：TopicList, TopicDetail, TopicTrace
│   │   ├── material.py             # 新增：MaterialDetail, MaterialUpdate
│   │   ├── pipeline.py             # 新增：PipelineStatus, StepResult
│   │   ├── cost.py                 # 新增：CostReport
│   │   └── setting.py              # 新增：SettingItem, SettingUpdate
│   │
│   ├── llm/                        # 现有（不改）
│   ├── pipeline/                   # 现有（不改）
│   ├── platforms/                  # 现有（不改）
│   └── sources/                    # 现有（不改）
│
├── web/                            # 新增：Vue 前端
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts              # 开发代理：/api → localhost:8000
│   ├── index.html
│   └── src/
│       ├── App.vue                 # 根组件：侧边栏布局
│       ├── main.ts                 # 入口：Ant Design Vue 注册
│       ├── api/
│       │   ├── client.ts           # axios 实例 + 错误拦截
│       │   ├── pipeline.ts
│       │   ├── topics.ts
│       │   ├── materials.ts
│       │   ├── sources.ts
│       │   ├── costs.ts
│       │   └── settings.ts
│       ├── views/
│       │   ├── DashboardView.vue
│       │   ├── PipelineView.vue
│       │   ├── TopicsView.vue
│       │   ├── MaterialDetailView.vue
│       │   ├── HistoryView.vue
│       │   ├── SourcesView.vue
│       │   ├── CostsView.vue
│       │   └── SettingsView.vue
│       ├── components/
│       │   ├── AppLayout.vue
│       │   ├── PipelineSteps.vue
│       │   ├── TopicExpandRow.vue
│       │   └── StatusTag.vue
│       ├── stores/
│       │   ├── pipeline.ts
│       │   ├── topics.ts
│       │   ├── materials.ts
│       │   └── settings.ts
│       ├── router/
│       │   └── index.ts
│       └── types/
│           ├── topic.ts
│           ├── material.ts
│           ├── pipeline.ts
│           └── common.ts
│
├── data/                           # 现有（.gitignore）
│   └── ai-post.db
│
├── output/                         # 现有（.gitignore）
│
└── tests/                          # 现有（扩展 API 测试）
    ├── __init__.py
    ├── conftest.py                 # 扩展：FastAPI TestClient fixture
    ├── fixtures/
    ├── test_api_pipeline.py        # 新增
    ├── test_api_topics.py          # 新增
    ├── test_services.py            # 新增
    └── test_*.py                   # 现有测试不动
```

### Architectural Boundaries

**API 层边界：**
- `src/api/routers/` 只做 HTTP 参数解析、调用 service、返回响应
- 不直接 import `src/pipeline/`、`src/platforms/`、`src/sources/` 等模块
- 不直接操作 SQLAlchemy session（通过 deps.py 注入，传给 service）

**Service 层边界：**
- `src/services/` 封装业务逻辑编排，调用现有模块的核心函数
- 接收 DB session 作为参数，不自行创建 session
- 返回 Pydantic schema 或 dict，不暴露 SQLAlchemy model 对象

**现有模块边界（不变）：**
- `src/pipeline/`、`src/platforms/`、`src/sources/` 保持现有结构
- CLI `__main__.py` 入口改为调用 service 层（渐进式迁移）
- `src/llm/` 和 `src/db/` 作为底层被所有层共用

**前端边界：**
- `web/` 是独立 npm 项目，通过 HTTP API 与后端通信
- 不直接访问 Python 代码或数据库
- 所有数据获取通过 `web/src/api/` 层

### Requirements to Structure Mapping

| FR 类别 | 后端模块 | 前端页面 |
|---------|---------|---------|
| FR1-5 管道执行与控制 | `api/routers/pipeline.py` → `services/pipeline_service.py` → 现有 pipeline/ + sources/ | `PipelineView.vue` |
| FR6-9 候选浏览与选题 | `api/routers/topics.py` → `services/topic_service.py` | `TopicsView.vue` |
| FR10-15 素材生成与编辑 | `api/routers/materials.py` → `services/material_service.py` → 现有 platforms/wechat/ | `MaterialDetailView.vue` |
| FR16-19 历史数据与追踪 | `api/routers/topics.py` (trace) → `services/topic_service.py` | `HistoryView.vue` |
| FR20-21 消息源监控 | `api/routers/sources.py` → `services/source_service.py` | `SourcesView.vue` |
| FR22-24 成本报告 | `api/routers/costs.py` → `services/cost_service.py` → 现有 llm/cost_reporter.py | `CostsView.vue` |
| FR25-27 系统配置 | `api/routers/settings.py` → `services/settings_service.py` → db/models/setting.py | `SettingsView.vue` |
| Dashboard | `api/routers/pipeline.py` (status) + `topics.py` (统计) | `DashboardView.vue` |

### Data Flow

```
浏览器 (Vue SPA)
    ↕ HTTP (axios → FastAPI)
src/api/routers/
    ↓ 调用
src/services/
    ↓ 调用（业务逻辑编排）
src/pipeline/     ←→ src/db/ (SQLAlchemy)
src/platforms/    ←→ src/llm/ (LLM 抽象层)
src/sources/
    ↓ 读写
data/ai-post.db (SQLite)
    ↑ 同时被
CLI (__main__.py) → src/services/ → (同上)
```

### Development Workflow

**Makefile 新增命令：**

```makefile
dev-api:                    # 启动 FastAPI 开发服务器
	uv run uvicorn src.api.main:app --reload --port 8000

dev-web:                    # 启动 Vue 开发服务器
	cd web && npm run dev

dev:                        # 同时启动前后端
	@echo "Terminal 1: make dev-api"
	@echo "Terminal 2: make dev-web"
```

**开发模式：** Vite dev server (port 5173) 代理 `/api` 到 FastAPI (port 8000)

**生产模式：** `npm run build` 生成 `web/dist/`，FastAPI 的 `main.py` serve 静态文件，单进程单端口部署

## Architecture Validation Results

### Coherence Validation ✅

**决策兼容性：** 无冲突。FastAPI + SQLAlchemy 2.0 + Pydantic 是成熟组合，原生集成。Vue 3 + Ant Design Vue 4.x + Vite 是标准 Vue 生态。前后端通过 REST API 松耦合，技术栈无相互约束。

**模式一致性：** 无矛盾。全链路 snake_case 消除了前后端命名转换问题。Service 层作为统一业务入口，与 router/CLI 双入口设计对齐。后台任务用 BackgroundTasks 与"轻量、挂了重跑"原则一致。

**结构对齐：** 良好。`src/api/routers/` → `src/services/` → 现有模块的三层调用链清晰。前端 `web/src/api/` 文件与后端 router 模块一一对应。8 个 View 页面与 8 个导航菜单项对应。

### Requirements Coverage

**FR 覆盖：**

| FR 范围 | 状态 | 说明 |
|---------|------|------|
| FR1-5 管道执行与控制 | ✅ | pipeline router + BackgroundTasks + 状态轮询 |
| FR6-9 候选浏览与选题 | ✅ | topics router + 分页/筛选/排序 API |
| FR10-15 素材生成与编辑 | ✅ | materials router + PATCH 编辑 + LLM 后台任务 |
| FR16-19 历史数据与追踪 | ✅ | topics trace API + 跨表关联查询 |
| FR20-21 消息源监控 | ✅ | sources router 只读查询 |
| FR22-24 成本报告 | ✅ | costs router + 聚合查询 |
| FR25-27 系统配置 | ✅ | settings router + DB 配置表 + API Key 脱敏 |

**NFR 覆盖：**

| NFR | 状态 | 说明 |
|-----|------|------|
| CLI 兼容性 | ✅ | Service 层共用，双入口操作同一 DB |
| 后端处理性能 | ⚠️ 部分 | BackgroundTasks 解决非阻塞执行；LLM 并行化具体方案属 Phase 2 |
| 安全 | ✅ | 无认证（本地运行）、API Key 脱敏 |

### Gap Analysis

**无 Critical Gap。**

**Important Gaps（不阻塞 MVP）：**

1. **LLM 并行化细节** — 架构已预留（FastAPI async + service 层），但 asyncio.gather 的并发数限制、错误隔离策略未详细设计。建议 Phase 2 展开
2. **SQLite WAL 模式** — Web + CLI 双入口并发写入可能触发 SQLite 锁冲突。建议在 `src/db/session.py` 启用 WAL 模式（`PRAGMA journal_mode=WAL`）
3. **CLI __main__.py 迁移策略** — 现有 CLI 入口渐进式改为调用 service 层。Web 开发某个 service 时同步迁移对应的 CLI 入口

### Completeness Checklist

- [x] 项目上下文分析 + PRD 偏差记录
- [x] 技术栈选型（FastAPI + Vue 3 + Ant Design Vue）
- [x] 核心架构决策（Service 层、异步任务、API 设计、配置管理）
- [x] 实现模式与一致性规则（命名、结构、格式、流程）
- [x] 完整目录树 + 架构边界 + FR 映射 + 数据流
- [x] 验证通过

### Readiness Assessment

**Status: READY FOR IMPLEMENTATION**
**Confidence: HIGH**

**实现优先序列：**

1. `src/services/` — 从现有模块提取 service 函数
2. `src/db/models/setting.py` + Alembic 迁移
3. `src/api/` — FastAPI 应用 + 路由
4. `web/` — Vue 前端初始化 + 逐页开发（Dashboard → 管道控制台 → 候选话题 → 素材详情 → 其余页面）
