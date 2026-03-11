---
stepsCompleted: ['step-01-validate-prerequisites', 'step-02-design-epics', 'step-03-create-stories', 'step-04-final-validation']
inputDocuments:
  - '_bmad-output/planning-artifacts/prd.md'
  - '_bmad-output/planning-artifacts/architecture-web.md'
  - '_bmad-output/planning-artifacts/ux-design-specification.md'
status: 'complete'
completedAt: '2026-03-12'
---

# ai-post Web Frontend - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for ai-post Web Frontend, decomposing the requirements from the PRD, UX Design, and Architecture requirements into implementable stories.

## Requirements Inventory

### Functional Requirements

**管道执行与控制（5 个）**
- FR1: 运营人员可以在 Web 界面触发内容获取操作（RSS 抓取、HN 抓取）
- FR2: 运营人员可以在 Web 界面逐步触发处理管道的各个步骤（去重、聚类、评分、摘要、分类）
- FR3: 运营人员可以查看每个管道步骤的执行结果统计（处理条数、跳过条数、失败条数、新增数量）
- FR4: 运营人员可以查看管道步骤执行的详细日志信息
- FR5: 运营人员可以对失败的管道步骤点击重新执行

**候选浏览与选题（4 个）**
- FR6: 运营人员可以查看处理完成的候选话题列表
- FR7: 运营人员可以按评分、分类（hot/warm）筛选和排序候选话题
- FR8: 运营人员可以查看话题详情，包括聚合的消息源、原文标题、中文摘要
- FR9: 运营人员可以选取话题进入素材生成流程

**素材生成与编辑（6 个）**
- FR10: 运营人员可以对选定话题触发微信素材生成（翻译改写）
- FR11: 运营人员可以对素材触发 SEO 标题生成
- FR12: 运营人员可以对素材触发配图提取
- FR13: 运营人员可以对素材触发 AI 浓度检测
- FR14: 运营人员可以预览生成的素材内容（翻译文本、候选标题、配图、浓度评分）
- FR15: 运营人员可以手动编辑素材内容（翻译文本、标题），修改后保存

**历史数据与追踪（4 个）**
- FR16: 运营人员可以按时间范围筛选历史话题和素材记录
- FR17: 运营人员可以按处理状态筛选历史记录
- FR18: 运营人员可以查看话题的完整处理链路（抓取来源→去重→聚类→评分信号明细→分类结果）
- FR19: 运营人员可以查看单条原始内容被哪些源抓到以及去重/聚类的归属情况

**消息源监控（2 个）**
- FR20: 运营人员可以查看所有消息源的列表及其基本信息（名称、类型、URL、状态）
- FR21: 运营人员可以查看每个消息源的最近抓取时间和历史成功率

**成本报告（3 个）**
- FR22: 运营人员可以查看指定时间段内的 LLM 调用总成本、总调用次数、总 token 用量
- FR23: 运营人员可以按环节（聚类、摘要、翻译等）分组查看成本明细
- FR24: 运营人员可以按提供商分组查看成本明细

**系统配置（3 个）**
- FR25: 运营人员可以查看和切换当前使用的默认 LLM 模型
- FR26: 运营人员可以查看和修改各模型的价格参数
- FR27: 运营人员可以查看和更新 API 密钥配置

### NonFunctional Requirements

- NFR1: Web 和 CLI 共用同一套数据库和业务逻辑层，任一入口操作的数据对另一入口立即可见
- NFR2: Web 端不引入与 CLI 冲突的数据状态或锁机制
- NFR3: 现有 CLI 命令（make xxx）功能不受 Web 端引入影响
- NFR4: LLM 批量调用需支持并行/异步处理（Phase 2，架构预留）
- NFR5: 本地/内网运行，安全措施低优先级

### Additional Requirements

**架构决策驱动：**

- Service 层提取：新建 src/services/，将现有模块业务逻辑封装为 service 函数，CLI 和 Web 都调用 service 层
- 异步任务管理：FastAPI BackgroundTasks + 轻量内存状态 + DB 状态轮询
- API 设计约定：RESTful 统一约定（/api/v1/{resource}，统一分页/筛选/排序/错误响应格式）
- 运行时配置管理：DB settings 表 + .env 引导分层，API Key GET 响应脱敏
- Starter Template：create-vue 手动初始化（Vue 3 + TypeScript + Router + Pinia + Ant Design Vue 4.x）
- SQLite WAL 模式：双入口并发写入需启用
- 全链路 snake_case 命名约定（API JSON 字段、TypeScript 类型字段）
- 开发工作流：Vite dev server 代理 /api 到 FastAPI (port 8000)，生产 FastAPI serve web/dist/ 静态文件
- 项目结构：前端 web/ 独立 npm 项目，后端 src/api/ + src/services/ 新增层
- 后端 router 不含业务逻辑，只做参数解析和调用 service
- Service 函数不返回 SQLAlchemy model 对象，转为 dict 或 Pydantic schema
- 前端轮询间隔统一 3 秒

**UX 设计驱动：**

- 桌面浏览器专用，不考虑移动端适配
- CMS 式左侧固定侧边栏导航，8 个一级页面（Dashboard、管道控制台、候选话题、素材管理、历史记录、消息源、成本报告、系统配置）
- 三级信息模式：表格列表 → 行展开 → 详情页
- 渐进式信息展示（默认关键统计，按需展开详细数据和日志）
- 管道步骤流视图（Steps/Timeline 组件变体，展示管道执行状态）
- 内联编辑模式（翻译文本、标题直接在预览界面中编辑）
- 批量操作支持（勾选多话题批量触发素材生成）
- Teal + Neutral Gray 色系，偏紧凑布局密度，8px 间距基准
- Ant Design Vue 组件库默认样式，不做视觉定制
- 不做仪表盘首页花哨图表，以文字+数字+状态标签为主
- 不用模态弹窗展示详情，用页面内展开或独立页面

### FR Coverage Map

| FR | Epic | 说明 |
|----|------|------|
| FR1 | Epic 2 | 触发内容获取（RSS/HN） |
| FR2 | Epic 2 | 触发管道各步骤 |
| FR3 | Epic 2 | 查看执行结果统计 |
| FR4 | Epic 2 | 查看详细日志 |
| FR5 | Epic 2 | 失败步骤重试 |
| FR6 | Epic 3 | 查看候选话题列表 |
| FR7 | Epic 3 | 筛选和排序 |
| FR8 | Epic 3 | 话题详情 |
| FR9 | Epic 4 | 选取话题（从候选列表触发素材生成） |
| FR10 | Epic 4 | 触发翻译改写 |
| FR11 | Epic 4 | SEO 标题生成 |
| FR12 | Epic 4 | 配图提取 |
| FR13 | Epic 4 | AI 浓度检测 |
| FR14 | Epic 4 | 素材预览 |
| FR15 | Epic 4 | 手动编辑保存 |
| FR16 | Epic 5 | 按时间筛选历史 |
| FR17 | Epic 5 | 按状态筛选历史 |
| FR18 | Epic 5 | 完整处理链路 |
| FR19 | Epic 5 | 原始内容归属追溯 |
| FR20 | Epic 6 | 消息源列表 |
| FR21 | Epic 6 | 消息源抓取时间和成功率 |
| FR22 | Epic 6 | LLM 成本汇总 |
| FR23 | Epic 6 | 按环节分组成本 |
| FR24 | Epic 6 | 按提供商分组成本 |
| FR25 | Epic 7 | 切换默认模型 |
| FR26 | Epic 7 | 修改价格参数 |
| FR27 | Epic 7 | 更新 API 密钥 |

## Epic List

### Epic 1: 应用骨架与 Dashboard
用户可以打开 Web 后台，看到侧边栏导航和 Dashboard 首页，了解今日概览状态。搭建 FastAPI 应用入口 + Vue 项目初始化 + Ant Design Vue + 侧边栏布局 + 路由 + Dashboard 页面 + DB settings 表 + SQLite WAL 模式 + Makefile 扩展。
**FRs covered:** 无直接 FR（全部 FR 的基础设施）
**NFR covered:** NFR1, NFR2, NFR3

### Epic 2: 管道控制台
运营人员可以在 Web 界面触发管道各步骤、查看执行结果统计和日志、重试失败步骤。包含 Pipeline service 提取、API 端点、BackgroundTasks 后台执行、管道控制台页面（步骤流视图、执行按钮、结果统计、日志展开、重试按钮）。
**FRs covered:** FR1, FR2, FR3, FR4, FR5

### Epic 3: 候选话题浏览
运营人员可以浏览候选话题列表，按评分/分类筛选排序，展开查看详情。包含 Topic service 提取、API 端点、候选话题列表页（表格、筛选栏、行展开）。
**FRs covered:** FR6, FR7, FR8

### Epic 4: 选题、素材生成、预览与编辑
运营人员可以从候选列表选取话题触发素材生成（翻译/标题/配图/浓度检测），预览结果，手动编辑并保存。包含话题选取入口、Material service 提取、API 端点、素材详情页（内容编辑区、元信息侧边栏、各步骤触发按钮）。
**FRs covered:** FR9, FR10, FR11, FR12, FR13, FR14, FR15

### Epic 5: 历史数据回溯与调试
运营人员可以按时间/状态筛选历史记录，查看话题完整处理链路，追溯原始内容来源和归属。包含 Topic trace service、API 端点、历史记录页、话题全链路时间线。
**FRs covered:** FR16, FR17, FR18, FR19

### Epic 6: 消息源监控与成本报告
运营人员可以查看消息源状态和成功率，查看 LLM 成本汇总和按维度分组明细。包含 Source + Cost service 提取、API 端点、消息源页面（只读表格）、成本报告页面（时间范围、汇总卡片、分组表格）。
**FRs covered:** FR20, FR21, FR22, FR23, FR24

### Epic 7: 系统配置
运营人员可以在 Web 上管理 LLM 模型选择、价格参数和 API 密钥。包含 Settings service、API 端点（GET 脱敏/PUT 写入）、系统配置页面（分区表单）。
**FRs covered:** FR25, FR26, FR27

---

## Epic 1: 应用骨架与 Dashboard

用户可以打开 Web 后台，看到侧边栏导航和 Dashboard 首页，了解今日概览状态。

### Story 1.1: FastAPI 应用入口与基础设施

As a 开发者（Tristan），
I want 搭建 FastAPI 应用入口，包含依赖注入、后台任务状态管理骨架、DB settings 表和 SQLite WAL 模式，
So that 后续所有 API 端点有统一的应用框架和运行基础。

**Acceptance Criteria:**

**Given** 现有项目已有 pyproject.toml 和 src/ 目录结构
**When** 执行 `make dev-api`
**Then** FastAPI 应用在 localhost:8000 启动成功，访问 /docs 可看到 OpenAPI 文档页
**And** `src/api/main.py` 创建 FastAPI app 实例，配置 CORS（允许 localhost:5173）
**And** `src/api/deps.py` 提供 `get_db_session` 依赖注入函数
**And** `src/api/tasks.py` 提供后台任务状态管理骨架（内存 dict + get/set 函数）
**And** `src/db/models/setting.py` 创建 settings 表（key VARCHAR PK, value TEXT JSON, category VARCHAR, updated_at DATETIME, description VARCHAR），含 Alembic 迁移
**And** `src/db/session.py` 启用 SQLite WAL 模式（`PRAGMA journal_mode=WAL`）
**And** `src/schemas/setting.py` 定义 SettingItem、SettingUpdate Pydantic schema
**And** `pyproject.toml` 新增 fastapi、uvicorn 依赖
**And** `Makefile` 新增 `dev-api` 命令：`uv run uvicorn src.api.main:app --reload --port 8000`
**And** `.gitignore` 扩展 web/node_modules、web/dist
**And** 现有 CLI 命令（make fetch 等）功能不受影响

### Story 1.2: Vue 前端项目与应用布局

As a 开发者（Tristan），
I want 初始化 Vue 前端项目并搭建带侧边栏导航的应用骨架，
So that 所有前端页面有统一的布局和路由框架。

**Acceptance Criteria:**

**Given** Story 1.1 完成，FastAPI 应用可启动
**When** 执行 `make dev-web`
**Then** Vue 开发服务器在 localhost:5173 启动成功，浏览器打开可看到应用界面
**And** `web/` 目录通过 create-vue 初始化（Vue 3 + TypeScript + Router + Pinia）
**And** `web/package.json` 包含 ant-design-vue@4、@ant-design/icons-vue、axios 依赖
**And** `web/src/main.ts` 全局注册 Ant Design Vue
**And** `web/src/components/AppLayout.vue` 实现 CMS 式布局：左侧固定侧边栏（200-240px）+ 右侧内容区
**And** 侧边栏包含 8 个导航菜单项：Dashboard、管道控制台、候选话题、素材管理、历史记录、消息源、成本报告、系统配置，使用 Ant Design Menu 组件
**And** 主色调使用 Teal 600（#0D9488），页面背景 Gray 50（#F9FAFB）
**And** `web/src/router/index.ts` 配置 8 个一级路由，每个路由对应一个占位页面组件（显示页面名称）
**And** `web/src/api/client.ts` 创建 axios 实例（baseURL: /api/v1，统一错误拦截）
**And** `web/vite.config.ts` 配置开发代理：`/api` → `http://localhost:8000`
**And** `Makefile` 新增 `dev-web` 命令：`cd web && npm run dev`
**And** 布局偏紧凑，间距基准 8px

### Story 1.3: Dashboard 首页

As a 运营人员，
I want 打开后台即可看到今日概览——管道状态摘要、候选统计、最近活动、消息源异常提示，
So that 一眼掌握今天的系统状态和待办事项。

**Acceptance Criteria:**

**Given** FastAPI 和 Vue 应用均已启动（Story 1.1 + 1.2 完成）
**When** 运营人员访问 Dashboard 页面（首页）
**Then** 页面展示四个区域：今日概览、候选统计、最近活动、消息源状态
**And** 今日概览区显示管道执行状态摘要（已完成步骤数/总步骤数）和"继续处理"快捷入口链接
**And** 候选统计区显示今日新增候选数、待处理数、已生成素材数
**And** 最近活动区以时间线形式展示最近 5-10 条操作记录
**And** 消息源状态区显示异常源数量（连续失败的源高亮警告）
**And** `src/api/routers/dashboard.py` 提供 `GET /api/v1/dashboard` 端点，聚合上述数据
**And** `src/services/dashboard_service.py` 从现有数据库表查询统计数据
**And** `web/src/views/DashboardView.vue` 使用 Ant Design 的 Statistic、Timeline、Card 组件展示
**And** 数据以文字+数字+状态标签为主，不做花哨图表
**And** 数据通过 Pinia store 管理，页面加载时自动请求

---

## Epic 2: 管道控制台

运营人员可以在 Web 界面触发管道各步骤、查看执行结果统计和日志、重试失败步骤。

### Story 2.1: Pipeline Service 提取与管道执行 API

As a 开发者（Tristan），
I want 将现有管道操作封装为 service 层并提供 API 端点，
So that Web 和 CLI 共用同一套管道执行逻辑。

**Acceptance Criteria:**

**Given** 现有 CLI 通过 `__main__.py` 调用 `src/pipeline/` 和 `src/sources/` 中的函数执行管道步骤
**When** 创建 `src/services/pipeline_service.py`
**Then** 提供以下 service 函数：`run_step(step_name, db_session)` 执行指定管道步骤、`get_pipeline_status(db_session)` 返回各步骤最近执行状态、`get_step_logs(step_name, db_session)` 返回指定步骤的执行日志
**And** `run_step()` 支持的步骤名：fetch_rss, fetch_hn, dedup, cluster, score, summarize, classify
**And** service 函数内部调用现有 `src/pipeline/` 和 `src/sources/` 模块的核心函数
**And** service 函数接收 db_session 参数，不自行创建 session
**And** service 函数返回 dict 或 Pydantic schema，不返回 SQLAlchemy model
**And** `src/schemas/pipeline.py` 定义 PipelineStatus、StepResult schema
**And** `src/api/routers/pipeline.py` 提供：`POST /api/v1/pipeline/{step}/run` 触发步骤执行（通过 BackgroundTasks 后台运行）、`GET /api/v1/pipeline/status` 返回各步骤状态、`GET /api/v1/pipeline/{step}/logs` 返回步骤日志
**And** 触发执行返回 `{ task_id, status: "started" }`，如已在运行返回 `{ task_id, status: "already_running" }`
**And** `src/api/tasks.py` 管理执行状态（内存 dict 记录 running/completed/failed）
**And** 现有 CLI 入口可改为调用 pipeline_service（渐进式迁移，本 Story 至少迁移一个步骤验证通路）

### Story 2.2: 管道控制台页面

As a 运营人员，
I want 在管道控制台页面看到所有步骤的状态，点击按钮触发执行，查看结果统计和日志，
So that 无需终端即可完成每日内容获取和处理全流程。

**Acceptance Criteria:**

**Given** Pipeline API 已就绪（Story 2.1 完成）
**When** 运营人员访问管道控制台页面
**Then** 页面展示步骤流视图，按顺序排列：内容获取（RSS）→ 内容获取（HN）→ 去重 → 聚类 → 评分 → 摘要 → 分类
**And** 每个步骤卡片显示当前状态（未执行/执行中/成功/失败），使用 Ant Design Steps 或自定义步骤组件
**And** 未执行状态显示灰色 + "执行"按钮；执行中显示蓝色 + 加载动画；成功显示绿色 + 结果统计摘要；失败显示红色 + "重试"按钮
**And** 点击"执行"按钮后调用 `POST /api/v1/pipeline/{step}/run`，按钮变为加载态
**And** 触发后前端每 3 秒轮询 `GET /api/v1/pipeline/status` 获取状态更新
**And** 步骤完成后自动停止轮询，更新步骤卡片显示结果统计（处理 X 条、跳过 Y 条、失败 Z 条）
**And** 点击步骤卡片可展开/折叠查看详细日志（调用 `GET /api/v1/pipeline/{step}/logs`）
**And** 失败步骤显示错误原因摘要 + "重试"按钮（重试调用同一 run API）
**And** 全部步骤完成后页面底部提示"今日处理完成"并附"前往候选列表"链接
**And** `web/src/stores/pipeline.ts` 管理管道状态和轮询逻辑
**And** `web/src/views/PipelineView.vue` 实现页面，`web/src/components/PipelineSteps.vue` 实现步骤流组件

---

## Epic 3: 候选话题浏览

运营人员可以浏览候选话题列表，按评分/分类筛选排序，展开查看详情。

### Story 3.1: Topic Service 与话题列表 API

As a 开发者（Tristan），
I want 将话题查询逻辑封装为 service 层并提供列表和详情 API，
So that 前端可以获取筛选、排序、分页的话题数据。

**Acceptance Criteria:**

**Given** 现有数据库中有 topics、topic_raw_content、raw_contents、sources 表
**When** 创建 `src/services/topic_service.py`
**Then** 提供以下 service 函数：`list_topics(db_session, page, page_size, classification, status, sort_by, sort_order, date_from, date_to)` 返回分页话题列表、`get_topic_detail(db_session, topic_id)` 返回话题详情（含聚合来源、评分信号、摘要）
**And** `list_topics` 返回格式：`{ data: [...], total, page, page_size }`
**And** 每条话题包含：id, 标题（summary_zh 截断）, consensus_score, classification, source_count, status, created_at
**And** `get_topic_detail` 返回：话题基本信息 + 关联的 raw_contents 列表（含 source 名称、原文标题、URL）+ heat_signals 评分信号明细
**And** `src/schemas/topic.py` 定义 TopicListItem、TopicDetail Pydantic schema
**And** `src/api/routers/topics.py` 提供：`GET /api/v1/topics`（列表，支持 query params 筛选/排序/分页）、`GET /api/v1/topics/{id}`（详情）
**And** 筛选参数：classification=hot|warm、status、date_from、date_to
**And** 排序参数：sort_by=consensus_score|created_at、sort_order=desc|asc
**And** 默认排序：consensus_score desc

### Story 3.2: 候选话题列表页

As a 运营人员，
I want 在候选话题页浏览按评分排序的话题列表，按分类和状态筛选，展开查看详情，
So that 快速判断今天的候选质量并做出选题决策。

**Acceptance Criteria:**

**Given** Topic API 已就绪（Story 3.1 完成），数据库中有处理完成的话题数据
**When** 运营人员访问候选话题页面
**Then** 页面顶部显示筛选栏：分类筛选（全部/hot/warm）、状态筛选、时间范围选择、排序切换（评分/时间）
**And** 主体为 Ant Design Table 表格，列包含：勾选框、话题标题、评分（数值）、分类（hot/warm 彩色标签）、来源数、状态标签、操作按钮
**And** 表格按 consensus_score 降序排列（默认），支持翻页
**And** 点击表格行可展开详情面板，显示：聚合来源列表（源名称、原文标题、URL）、评分信号明细（各维度得分）、中文摘要全文
**And** 行展开使用 Ant Design Table expandedRowRender
**And** 状态标签使用彩色 Tag 组件：待处理/已生成/已发布 分别对应不同颜色
**And** `web/src/views/TopicsView.vue` 实现页面
**And** `web/src/components/TopicExpandRow.vue` 实现展开行内容
**And** `web/src/stores/topics.ts` 管理话题数据、筛选条件、分页状态
**And** `web/src/api/topics.ts` 封装话题 API 调用函数

---

## Epic 4: 选题、素材生成、预览与编辑

运营人员可以从候选列表选取话题触发素材生成（翻译/标题/配图/浓度检测），预览结果，手动编辑并保存。

### Story 4.1: Material Service 与素材 API

As a 开发者（Tristan），
I want 将素材生成和编辑逻辑封装为 service 层并提供 API 端点，
So that 前端可以触发各步骤生成、获取素材详情、编辑保存素材。

**Acceptance Criteria:**

**Given** 现有 `src/platforms/wechat/` 中有翻译、标题生成、配图、浓度检测等函数
**When** 创建 `src/services/material_service.py`
**Then** 提供以下 service 函数：`generate_material(db_session, topic_id)` 触发翻译改写、`run_seo_titles(db_session, material_id)` 触发 SEO 标题生成、`run_extract_images(db_session, material_id)` 触发配图提取、`run_density_check(db_session, material_id)` 触发浓度检测、`get_material_detail(db_session, material_id)` 返回素材详情、`update_material(db_session, material_id, updates)` 部分更新素材字段、`list_materials(db_session, page, page_size, status, date_from, date_to)` 返回素材列表
**And** `src/schemas/material.py` 定义 MaterialDetail、MaterialUpdate、MaterialListItem schema
**And** `src/api/routers/materials.py` 提供：`POST /api/v1/materials/generate`（批量触发，body: topic_ids）、`GET /api/v1/materials/{id}`（详情）、`PATCH /api/v1/materials/{id}`（部分更新）、`POST /api/v1/materials/{id}/seo-titles`（触发标题生成）、`POST /api/v1/materials/{id}/extract-images`（触发配图）、`POST /api/v1/materials/{id}/density-check`（触发浓度检测）、`GET /api/v1/materials`（列表）
**And** generate、seo-titles、extract-images、density-check 均通过 BackgroundTasks 后台执行
**And** MaterialDetail 包含：id, topic_id, content_translated, seo_titles(JSON 数组), images(JSON 数组), ai_density_score, status, created_at, updated_at，以及关联的 topic 基本信息
**And** PATCH 支持部分字段更新：content_translated、seo_titles（选择最终标题）

### Story 4.2: 话题选取与素材生成入口

As a 运营人员，
I want 在候选列表中勾选话题并触发素材生成，
So that 选定的话题自动进入翻译加工流程。

**Acceptance Criteria:**

**Given** 候选话题列表已展示（Epic 3 完成），Material API 已就绪（Story 4.1 完成）
**When** 运营人员勾选一个或多个话题，点击"生成素材"按钮
**Then** 调用素材生成 API（`POST /api/v1/materials/generate`，body 包含 topic_ids 数组）
**And** 按钮仅在勾选了至少一个话题时可点击（否则禁用）
**And** 触发后显示确认提示（已触发 N 个话题的素材生成）
**And** 话题状态在列表中更新为"生成中"
**And** 单条话题操作列也有"生成素材"按钮，点击直接触发该话题的素材生成
**And** 批量操作栏在勾选话题后出现在表格上方

### Story 4.3: 素材详情页——预览与生成

As a 运营人员，
I want 在素材详情页查看生成结果，逐步触发翻译/标题/配图/浓度检测，预览完整素材，
So that 掌握每步生成结果并决定是否需要调整。

**Acceptance Criteria:**

**Given** Material API 已就绪（Story 4.1 完成），话题选取入口已就绪（Story 4.2 完成），数据库中有素材数据
**When** 运营人员从候选列表点击"查看详情"或素材生成完成后进入素材详情页
**Then** 页面采用左右布局：左侧内容区、右侧元信息侧边栏
**And** 左侧内容区展示：翻译文本（大文本块）、候选标题列表（可选择）、配图预览（缩略图）
**And** 左侧底部有操作按钮行：触发翻译、触发标题生成、触发配图提取、触发浓度检测，每个按钮旁显示该步骤状态
**And** 右侧侧边栏展示：话题来源信息（源名称、原文标题、URL）、评分信号明细、AI 浓度评分（数值+色彩指示）、处理状态时间线
**And** 触发按钮点击后通过 BackgroundTasks 执行，按钮变为加载态，每 3 秒轮询直到完成
**And** 步骤完成后页面自动刷新对应区域的内容
**And** `web/src/views/MaterialDetailView.vue` 实现页面
**And** `web/src/stores/materials.ts` 管理素材数据和轮询逻辑
**And** `web/src/api/materials.ts` 封装素材 API 调用函数
**And** 路由：`/materials/:id`

### Story 4.4: 素材内联编辑与保存

As a 运营人员，
I want 在素材详情页直接编辑翻译文本和标题并保存，
So that 对生成结果不满意时可以手动调整。

**Acceptance Criteria:**

**Given** 素材详情页已展示（Story 4.3 完成），素材有翻译文本和候选标题
**When** 运营人员点击翻译文本区域
**Then** 文本区域变为可编辑状态（Ant Design Textarea），可直接修改翻译内容
**And** 候选标题列表中每个标题旁有"编辑"按钮，点击后标题变为可编辑输入框
**And** 页面底部出现"保存修改"按钮（仅在有修改时显示）和"取消"按钮
**And** 点击"保存修改"调用 `PATCH /api/v1/materials/{id}`，提交修改的字段
**And** 保存成功后显示成功提示，页面数据刷新
**And** 保存失败时显示错误信息，修改内容不丢失
**And** 未保存时离开页面弹出确认提示（防止误丢修改）

---

## Epic 5: 历史数据回溯与调试

运营人员可以按时间/状态筛选历史记录，查看话题完整处理链路，追溯原始内容来源和归属。

### Story 5.1: Topic Trace Service 与全链路 API

As a 开发者（Tristan），
I want 提供话题全链路追踪和原始内容归属查询的 service 和 API，
So that 前端可以展示从抓取到分类的完整处理链路。

**Acceptance Criteria:**

**Given** 现有数据库中有 topics、raw_contents、content_events、sources、topic_raw_content 表
**When** 在 `src/services/topic_service.py` 中扩展
**Then** 新增 `get_topic_trace(db_session, topic_id)` 函数，返回话题的完整处理链路
**And** 链路包含：抓取阶段（哪些源在什么时间抓到、raw_content 列表）→ 去重阶段（是否有合并、合并了哪些）→ 聚类阶段（归属话题簇）→ 评分阶段（各信号明细数值）→ 分类阶段（结果）→ 素材生成阶段（如有）
**And** 每个阶段数据从 content_events 表和关联实体表聚合查询
**And** 新增 `get_raw_content_trace(db_session, raw_content_id)` 函数，返回单条原始内容被哪些源抓到及去重/聚类归属
**And** `src/api/routers/topics.py` 新增：`GET /api/v1/topics/{id}/trace`（全链路追踪）
**And** `src/schemas/topic.py` 新增 TopicTrace schema，包含各阶段数据结构

### Story 5.2: 历史记录页与全链路详情

As a 运营人员，
I want 在历史记录页按时间/状态筛选话题，点击查看完整处理链路，
So that 回溯分析话题为什么评分高/低、处理过程是否有异常。

**Acceptance Criteria:**

**Given** Topic trace API 已就绪（Story 5.1 完成）
**When** 运营人员访问历史记录页面
**Then** 页面顶部显示筛选栏：时间范围选择器（日期选择）、状态筛选（全部/scored/classified/selected/completed 等）
**And** 主体为表格列表，列包含：话题标题、评分、分类、状态、来源数、创建时间
**And** 表格支持分页，默认按创建时间降序
**And** 点击表格行展开快速预览（话题摘要、状态、来源数）
**And** 点击"查看链路"按钮进入话题全链路详情页
**And** 全链路详情页使用 Ant Design Timeline 组件展示处理链路时间线：抓取 → 去重 → 聚类 → 评分 → 分类 → 素材生成
**And** 每个时间线节点展示该阶段的详细数据（来源列表、合并情况、评分信号、分类结果）
**And** 可以点击原始内容条目查看其被哪些源抓到以及去重/聚类归属
**And** `web/src/views/HistoryView.vue` 实现历史列表页
**And** 全链路详情可复用 `MaterialDetailView.vue` 的路由或新建独立页面

---

## Epic 6: 消息源监控与成本报告

运营人员可以查看消息源状态和成功率，查看 LLM 成本汇总和按维度分组明细。

### Story 6.1: Source Service 与消息源 API

As a 开发者（Tristan），
I want 将消息源查询逻辑封装为 service 并提供 API，
So that 前端可以展示消息源状态和成功率。

**Acceptance Criteria:**

**Given** 现有数据库中有 sources 表（含 success_count、fail_count、last_success_at 等字段）
**When** 创建 `src/services/source_service.py`
**Then** 提供 `list_sources(db_session)` 函数，返回所有消息源列表
**And** 每条源包含：id, name, source_type, url, enabled, success_count, fail_count, last_success_at, 计算的成功率（success_count / (success_count + fail_count)）
**And** `src/api/routers/sources.py` 提供 `GET /api/v1/sources` 端点
**And** `src/schemas/source.py` 定义 SourceListItem schema（如需扩展现有 schema）

### Story 6.2: 消息源监控页面

As a 运营人员，
I want 查看所有消息源的状态、最近抓取时间和成功率，
So that 及时发现抓取异常的源并排查问题。

**Acceptance Criteria:**

**Given** Source API 已就绪（Story 6.1 完成）
**When** 运营人员访问消息源页面
**Then** 页面展示 Ant Design Table 表格，列包含：源名称、类型（discovery/content/trigger 等标签）、URL、状态（启用/禁用标签）、最近抓取时间、成功率（百分比 + 进度条）、成功次数、失败次数
**And** 表格为只读，不支持编辑操作（消息源通过代码管理）
**And** 成功率低于阈值（如 80%）的源行高亮警告色
**And** 最近抓取时间超过预期间隔的源显示警告标识
**And** `web/src/views/SourcesView.vue` 实现页面

### Story 6.3: Cost Service 与成本报告 API

As a 开发者（Tristan），
I want 将成本聚合查询封装为 service 并提供 API，
So that 前端可以展示 LLM 成本汇总和分组明细。

**Acceptance Criteria:**

**Given** 现有数据库中有 llm_usages 表（含 call_type, provider, model, prompt_tokens, completion_tokens, cost, created_at）
**When** 创建 `src/services/cost_service.py`
**Then** 提供 `get_cost_report(db_session, date_from, date_to, group_by)` 函数
**And** 返回指定时间段内的汇总数据：总成本、总调用次数、总 prompt_tokens、总 completion_tokens
**And** 当 group_by="call_type" 时，按环节（cluster/summarize/translate/seo_title/density_check）分组返回各环节的成本、调用次数、token 用量
**And** 当 group_by="provider" 时，按提供商分组返回各提供商的成本、调用次数、token 用量
**And** `src/api/routers/costs.py` 提供 `GET /api/v1/costs/report`（query params: date_from, date_to, group_by）
**And** `src/schemas/cost.py` 定义 CostReport、CostGroupItem schema

### Story 6.4: 成本报告页面

As a 运营人员，
I want 查看指定时间段的 LLM 成本汇总和按维度分组明细，
So that 了解 AI 加工的真实成本并优化成本结构。

**Acceptance Criteria:**

**Given** Cost API 已就绪（Story 6.3 完成）
**When** 运营人员访问成本报告页面
**Then** 页面顶部显示时间范围选择器（日期范围，默认本月）
**And** 选择器下方显示汇总卡片行：总成本（元）、总调用次数、总 token 用量，使用 Ant Design Statistic 组件
**And** 主体区域有两个分组视图切换（Tab 或 Radio）：按环节分组、按提供商分组
**And** 按环节分组表格列：环节名称（中文）、调用次数、token 用量、成本、成本占比
**And** 按提供商分组表格列：提供商名称、调用次数、token 用量、成本、成本占比
**And** 不做图表，纯数据表格展示
**And** `web/src/views/CostsView.vue` 实现页面

---

## Epic 7: 系统配置

运营人员可以在 Web 上管理 LLM 模型选择、价格参数和 API 密钥。

### Story 7.1: Settings Service 与配置 API

As a 开发者（Tristan），
I want 提供运行时配置读写的 service 和 API，
So that 前端可以查看和修改系统配置。

**Acceptance Criteria:**

**Given** Story 1.1 已创建 DB settings 表
**When** 创建 `src/services/settings_service.py`
**Then** 提供 `get_settings(db_session, category)` 函数，按 category 返回配置列表
**And** 提供 `update_settings(db_session, updates)` 函数，批量更新配置项
**And** 支持的 category：llm（默认模型、fallback chain）、pricing（各模型价格参数）、api_keys（API 密钥）
**And** `src/api/routers/settings.py` 提供：`GET /api/v1/settings`（query param: category，返回配置列表）、`PUT /api/v1/settings`（批量更新）
**And** GET 响应中 api_keys 类别的 value 做脱敏处理（如 `sk-****abcd`，仅显示前缀和末 4 位）
**And** PUT 接受完整值写入，空值不覆盖（跳过）
**And** 配置修改后更新 updated_at 时间戳
**And** 提供初始化脚本或迁移，预置默认配置项（default_model、pricing 表、api_key 占位）

### Story 7.2: 系统配置页面

As a 运营人员，
I want 在系统配置页查看和修改默认模型、价格参数、API 密钥，
So that 无需修改代码或 .env 文件即可调整系统配置。

**Acceptance Criteria:**

**Given** Settings API 已就绪（Story 7.1 完成）
**When** 运营人员访问系统配置页面
**Then** 页面分为三个区块（使用 Ant Design Card 或 Collapse）：默认模型配置、模型价格参数、API 密钥配置
**And** 默认模型区块：下拉选择框选择默认 LLM 模型，显示当前 fallback chain 顺序
**And** 价格参数区块：表格或表单形式展示各模型的输入/输出价格（每 1K tokens），支持编辑
**And** API 密钥区块：各提供商的 API Key 显示为脱敏值，点击"修改"可输入新值
**And** 页面底部"保存配置"按钮，调用 `PUT /api/v1/settings`
**And** 保存成功后显示成功提示，数据刷新
**And** 保存失败时显示错误信息
**And** `web/src/views/SettingsView.vue` 实现页面
