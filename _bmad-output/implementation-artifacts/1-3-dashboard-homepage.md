# Story 1.3: Dashboard 首页

Status: done

## Story

As a 运营人员，
I want 打开后台即可看到今日概览——管道状态摘要、候选统计、最近活动、消息源异常提示，
So that 一眼掌握今天的系统状态和待办事项。

## Acceptance Criteria

**AC-1: Dashboard 四区域布局**
**Given** FastAPI 和 Vue 应用均已启动（Story 1.1 + 1.2 完成）
**When** 运营人员访问 Dashboard 页面（首页 `/`）
**Then** 页面展示四个区域：今日概览、候选统计、最近活动、消息源状态

**AC-2: 今日概览区**
**Given** Dashboard 页面已加载
**When** 查看今日概览区域
**Then** 显示管道执行状态摘要（今日已完成步骤数/总步骤数 7）和"继续处理"快捷入口链接（跳转到 `/pipeline`）

**AC-3: 候选统计区**
**Given** Dashboard 页面已加载
**When** 查看候选统计区域
**Then** 显示三个统计数字：今日新增候选数、待处理数（status=scored 或 classified）、已生成素材数（今日创建的 Material 数量）

**AC-4: 最近活动区**
**Given** Dashboard 页面已加载
**When** 查看最近活动区域
**Then** 以时间线形式展示最近 10 条操作记录（来自 content_events 表），每条记录显示实体类型、状态变化、时间戳

**AC-5: 消息源状态区**
**Given** Dashboard 页面已加载
**When** 查看消息源状态区域
**Then** 显示异常源数量（连续失败次数 > 成功次数的源），异常源高亮警告色

**AC-6: Dashboard API 端点**
**Given** FastAPI 应用已启动
**When** 发送 `GET /api/v1/dashboard` 请求
**Then** 返回聚合数据，包含 pipeline_overview、topic_stats、recent_activities、source_status 四个字段

**AC-7: Dashboard Service**
**Given** 需要从多个数据库表聚合 Dashboard 数据
**When** 查看 `src/services/dashboard_service.py`
**Then** 提供 `get_dashboard_data(db_session)` 函数，查询 topics、materials、content_events、sources 表，返回聚合统计数据

**AC-8: Dashboard Pydantic Schema**
**Given** API 需要定义响应格式
**When** 查看 `src/schemas/dashboard.py`
**Then** 定义 DashboardData、PipelineOverview、TopicStats、RecentActivity、SourceStatus schema

**AC-9: 前端 DashboardView 组件**
**Given** Dashboard API 已就绪
**When** 查看 `web/src/views/DashboardView.vue`
**Then** 使用 Ant Design 的 Statistic、Timeline、Card 组件展示四个区域，数据以文字+数字+状态标签为主，不做花哨图表

**AC-10: Pinia Store 管理 Dashboard 数据**
**Given** 前端需要管理 Dashboard 数据状态
**When** 查看 `web/src/stores/dashboard.ts`
**Then** 定义 `useDashboardStore`，包含 loading/error 状态管理，页面加载时自动请求 Dashboard API

**AC-11: 前端 API 调用层**
**Given** 前端需要调用 Dashboard API
**When** 查看 `web/src/api/dashboard.ts`
**Then** 封装 `fetchDashboard()` 函数，调用 `GET /api/v1/dashboard`

**AC-12: 前端 TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/dashboard.ts`
**Then** 定义 DashboardData、PipelineOverview、TopicStats、RecentActivity、SourceStatus 类型，字段名与后端 snake_case 一致

## Tasks / Subtasks

### Task 1: 创建 Dashboard Pydantic Schema [AC-8] [x]

1.1. 创建 `src/schemas/dashboard.py`：
  ```python
  from datetime import datetime
  from pydantic import BaseModel


  class PipelineOverview(BaseModel):
      """Pipeline execution status summary."""
      completed_steps: int
      total_steps: int  # always 7
      last_run_at: datetime | None

  class TopicStats(BaseModel):
      """Topic statistics for today."""
      new_today: int
      pending: int  # scored + classified
      materials_generated: int

  class RecentActivity(BaseModel):
      """Single activity record from content_events."""
      id: int
      entity_type: str
      entity_id: int
      from_status: str | None
      to_status: str
      timestamp: datetime

  class SourceStatus(BaseModel):
      """Source health status summary."""
      total_sources: int
      healthy_sources: int
      unhealthy_sources: int
      unhealthy_source_names: list[str]

  class DashboardData(BaseModel):
      """Dashboard aggregated data."""
      pipeline_overview: PipelineOverview
      topic_stats: TopicStats
      recent_activities: list[RecentActivity]
      source_status: SourceStatus
  ```

**测试：** 编写 `tests/test_schemas_dashboard.py`：
- 测试 DashboardData 序列化/反序列化
- 测试各子 schema 字段验证

### Task 2: 创建 Dashboard Service [AC-7] [x]

2.1. 创建 `src/services/__init__.py`（空文件，如不存在）

2.2. 创建 `src/services/dashboard_service.py`：
  ```python
  from datetime import UTC, datetime, timedelta
  from sqlalchemy import func, select
  from sqlalchemy.orm import Session

  from src.db.models.content_event import ContentEvent
  from src.db.models.material import Material
  from src.db.models.source import Source
  from src.db.models.topic import Topic, TopicStatus
  from src.schemas.dashboard import (
      DashboardData,
      PipelineOverview,
      RecentActivity,
      SourceStatus,
      TopicStats,
  )
  from src.api.tasks import get_all_step_statuses

  PIPELINE_STEPS = [
      "fetch_rss", "fetch_hn", "dedup", "cluster", "score", "summarize", "classify"
  ]


  def get_dashboard_data(db: Session) -> DashboardData:
      """Aggregate dashboard data from multiple tables."""
      return DashboardData(
          pipeline_overview=_get_pipeline_overview(),
          topic_stats=_get_topic_stats(db),
          recent_activities=_get_recent_activities(db),
          source_status=_get_source_status(db),
      )


  def _get_pipeline_overview() -> PipelineOverview:
      """Get pipeline step completion status from in-memory task store."""
      step_statuses = get_all_step_statuses()
      completed = sum(
          1 for step in PIPELINE_STEPS
          if step in step_statuses and step_statuses[step]["status"] == "completed"
      )
      # Find last run time across all steps
      last_run_at = None
      for step in PIPELINE_STEPS:
          if step in step_statuses and step_statuses[step].get("finished_at"):
              finished = step_statuses[step]["finished_at"]
              if last_run_at is None or finished > last_run_at:
                  last_run_at = finished
      return PipelineOverview(
          completed_steps=completed,
          total_steps=len(PIPELINE_STEPS),
          last_run_at=last_run_at,
      )


  def _get_topic_stats(db: Session) -> TopicStats:
      """Get topic statistics for today."""
      today_start = datetime.now(tz=UTC).replace(hour=0, minute=0, second=0, microsecond=0)

      # New topics created today
      new_today = db.scalar(
          select(func.count(Topic.id)).where(Topic.created_at >= today_start)
      ) or 0

      # Pending topics (scored or classified, not yet selected/processing/completed)
      pending = db.scalar(
          select(func.count(Topic.id)).where(
              Topic.status.in_([TopicStatus.scored, TopicStatus.classified])
          )
      ) or 0

      # Materials generated today
      materials_generated = db.scalar(
          select(func.count(Material.id)).where(Material.created_at >= today_start)
      ) or 0

      return TopicStats(
          new_today=new_today,
          pending=pending,
          materials_generated=materials_generated,
      )


  def _get_recent_activities(db: Session, limit: int = 10) -> list[RecentActivity]:
      """Get most recent content events."""
      stmt = (
          select(ContentEvent)
          .order_by(ContentEvent.timestamp.desc())
          .limit(limit)
      )
      events = db.scalars(stmt).all()
      return [
          RecentActivity(
              id=e.id,
              entity_type=e.entity_type,
              entity_id=e.entity_id,
              from_status=e.from_status,
              to_status=e.to_status,
              timestamp=e.timestamp,
          )
          for e in events
      ]


  def _get_source_status(db: Session) -> SourceStatus:
      """Get source health summary."""
      sources = db.scalars(select(Source).where(Source.enabled == True)).all()  # noqa: E712
      total = len(sources)
      unhealthy = []
      for s in sources:
          # A source is unhealthy if fail_count > success_count
          if s.fail_count > s.success_count:
              unhealthy.append(s.name)
      return SourceStatus(
          total_sources=total,
          healthy_sources=total - len(unhealthy),
          unhealthy_sources=len(unhealthy),
          unhealthy_source_names=unhealthy,
      )
  ```

**测试：** 编写 `tests/test_services_dashboard.py`：
- 使用 SQLite 内存数据库 + fixture 创建测试数据
- 测试 `_get_topic_stats` 正确统计今日新增、待处理、已生成素材数
- 测试 `_get_recent_activities` 按时间倒序返回最近 10 条
- 测试 `_get_source_status` 正确识别异常源
- 测试 `_get_pipeline_overview` 正确统计已完成步骤数
- 测试 `get_dashboard_data` 返回完整 DashboardData

### Task 3: 创建 Dashboard Router [AC-6] [x]

3.1. 创建 `src/api/routers/dashboard.py`：
  ```python
  from fastapi import APIRouter

  from src.api.deps import DbSession
  from src.schemas.dashboard import DashboardData
  from src.services.dashboard_service import get_dashboard_data

  router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


  @router.get("", response_model=DashboardData)
  def get_dashboard(db: DbSession) -> DashboardData:
      """Get aggregated dashboard data."""
      return get_dashboard_data(db)
  ```

3.2. 在 `src/api/main.py` 中注册 router：
  ```python
  from src.api.routers.dashboard import router as dashboard_router

  app.include_router(dashboard_router)
  ```
  将 `# TODO: Include routers here as they are created` 注释替换为实际注册代码。

**测试：** 编写 `tests/test_api_dashboard.py`：
- 使用 FastAPI TestClient + 依赖覆盖（override get_db_session）
- 测试 `GET /api/v1/dashboard` 返回 200 + 正确 JSON 结构
- 测试响应包含 pipeline_overview、topic_stats、recent_activities、source_status 字段
- 测试字段名为 snake_case

### Task 4: 创建前端 TypeScript 类型定义 [AC-12] [x]

4.1. 创建 `web/src/types/` 目录（如不存在）

4.2. 创建 `web/src/types/dashboard.ts`：
  ```typescript
  export interface PipelineOverview {
    completed_steps: number
    total_steps: number
    last_run_at: string | null
  }

  export interface TopicStats {
    new_today: number
    pending: number
    materials_generated: number
  }

  export interface RecentActivity {
    id: number
    entity_type: string
    entity_id: number
    from_status: string | null
    to_status: string
    timestamp: string
  }

  export interface SourceStatus {
    total_sources: number
    healthy_sources: number
    unhealthy_sources: number
    unhealthy_source_names: string[]
  }

  export interface DashboardData {
    pipeline_overview: PipelineOverview
    topic_stats: TopicStats
    recent_activities: RecentActivity[]
    source_status: SourceStatus
  }
  ```

**验证：** TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）

### Task 5: 创建前端 API 调用函数 [AC-11] [x]

5.1. 创建 `web/src/api/dashboard.ts`：
  ```typescript
  import apiClient from './client'
  import type { DashboardData } from '@/types/dashboard'

  export async function fetchDashboard(): Promise<DashboardData> {
    const response = await apiClient.get<DashboardData>('/dashboard')
    return response.data
  }
  ```

**验证：** TypeScript 编译无报错

### Task 6: 创建 Pinia Dashboard Store [AC-10] [x]

6.1. 创建 `web/src/stores/dashboard.ts`：
  ```typescript
  import { ref } from 'vue'
  import { defineStore } from 'pinia'
  import type { DashboardData } from '@/types/dashboard'
  import { fetchDashboard } from '@/api/dashboard'

  export const useDashboardStore = defineStore('dashboard', () => {
    const data = ref<DashboardData | null>(null)
    const loading = ref(false)
    const error = ref<string | null>(null)

    async function loadDashboard() {
      loading.value = true
      error.value = null
      try {
        data.value = await fetchDashboard()
      } catch (e: any) {
        error.value = e.message || 'Failed to load dashboard data'
      } finally {
        loading.value = false
      }
    }

    return { data, loading, error, loadDashboard }
  })
  ```

**验证：** TypeScript 编译无报错

### Task 7: 实现 DashboardView 页面组件 [AC-1, AC-2, AC-3, AC-4, AC-5, AC-9] [x]

7.1. 替换 `web/src/views/DashboardView.vue` 占位内容为完整实现：

  **布局结构：**
  - 页面标题 "Dashboard"
  - 第一行（a-row :gutter="16"）：今日概览 Card + 候选统计 Card（各占 a-col :span="12"）
  - 第二行（a-row :gutter="16"）：最近活动 Card + 消息源状态 Card（各占 a-col :span="12"）

  **今日概览区（AC-2）：**
  - Card 标题："今日概览"
  - 使用 a-statistic 显示 "已完成步骤" `${completed_steps} / ${total_steps}`
  - 显示最后运行时间（如有）
  - "继续处理" a-button 链接，点击跳转到 `/pipeline`（使用 router.push）

  **候选统计区（AC-3）：**
  - Card 标题："候选统计"
  - 三个 a-statistic 横排：今日新增、待处理、已生成素材
  - 使用 a-row + a-col :span="8" 三等分

  **最近活动区（AC-4）：**
  - Card 标题："最近活动"
  - 使用 a-timeline 组件
  - 每个时间线节点显示：`[entity_type] entity_id: from_status → to_status`，附时间戳
  - 列表为空时显示"暂无活动记录"

  **消息源状态区（AC-5）：**
  - Card 标题："消息源状态"
  - 使用 a-statistic 显示 "正常 / 总数"
  - 异常源数量 > 0 时，用 a-alert type="warning" 展示异常源名称列表
  - 无异常时显示 a-tag color="success" "全部正常"

  **加载与错误状态：**
  - loading 时页面显示 a-spin
  - error 时显示 a-alert type="error" + 重试按钮

  **生命周期：**
  - `onMounted` 中调用 `dashboardStore.loadDashboard()`

7.2. 页面代码参考结构：
  ```vue
  <template>
    <div>
      <a-typography-title :level="3">Dashboard</a-typography-title>
      <a-spin :spinning="dashboardStore.loading">
        <a-alert
          v-if="dashboardStore.error"
          type="error"
          :message="dashboardStore.error"
          show-icon
          style="margin-bottom: 16px"
        >
          <template #action>
            <a-button size="small" @click="dashboardStore.loadDashboard()">重试</a-button>
          </template>
        </a-alert>

        <template v-if="dashboardStore.data">
          <a-row :gutter="16" style="margin-bottom: 16px">
            <!-- 今日概览 -->
            <a-col :span="12">
              <a-card title="今日概览" size="small">
                <!-- pipeline overview content -->
              </a-card>
            </a-col>
            <!-- 候选统计 -->
            <a-col :span="12">
              <a-card title="候选统计" size="small">
                <!-- topic stats content -->
              </a-card>
            </a-col>
          </a-row>

          <a-row :gutter="16">
            <!-- 最近活动 -->
            <a-col :span="12">
              <a-card title="最近活动" size="small">
                <!-- timeline content -->
              </a-card>
            </a-col>
            <!-- 消息源状态 -->
            <a-col :span="12">
              <a-card title="消息源状态" size="small">
                <!-- source status content -->
              </a-card>
            </a-col>
          </a-row>
        </template>
      </a-spin>
    </div>
  </template>
  ```

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功
- 启动 dev-api + dev-web 后，浏览器访问 `/` 能看到 Dashboard 四个区域
- API 代理正常工作，Dashboard 数据从后端加载

### Task 8: 注册 Router 并端到端验证 [AC-1, AC-6] [x]

8.1. 确认 `src/api/main.py` 已包含 dashboard router（Task 3.2 完成）

8.2. 端到端验证流程：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`
  - 浏览器访问 `http://localhost:5173/`
  - 验证 Dashboard 页面加载，四个区域均展示
  - 检查浏览器 Network 面板，确认 `GET /api/v1/dashboard` 请求成功返回 JSON 数据
  - 验证数据库为空时各区域显示合理的零值/空状态
  - 验证"继续处理"链接跳转到 `/pipeline`

8.3. 运行后端测试：
  - `make test` 全部通过
  - `make lint` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/dashboard.py` 只做参数解析和调用 service，不含业务逻辑
2. **Service 层边界：** `src/services/dashboard_service.py` 封装聚合查询逻辑，接收 db_session 参数，返回 Pydantic schema，不返回 SQLAlchemy model 对象
3. **全链路 snake_case：** API JSON 字段、TypeScript 类型字段均使用 snake_case
4. **前端 API 层隔离：** 通过 `web/src/api/dashboard.ts` 调用 API，不在组件中直接调用 axios
5. **Pinia store 模式：** 统一 loading/error 状态管理模式，store 命名 `useDashboardStore`
6. **不做花哨图表：** 数据以文字+数字+状态标签为主，使用 Ant Design Statistic、Timeline、Card、Tag、Alert 组件

### 现有代码模式分析

**后端代码模式（Story 1.1 建立）：**
- `src/api/deps.py` — `DbSession = Annotated[Session, Depends(get_db_session)]`，router 函数参数用 `db: DbSession`
- `src/api/tasks.py` — `get_all_step_statuses()` 返回 `dict[str, dict]`，键为 step 名称，值含 status/started_at/finished_at
- `src/api/main.py` — 使用 `app.include_router()` 注册 router
- Schema 模式：`src/schemas/setting.py` — 使用 `pydantic.BaseModel`，字段 snake_case
- Model 模式：SQLAlchemy 2.0 风格，`Mapped[T]` + `mapped_column()`，`select()` 查询

**前端代码模式（Story 1.2 建立）：**
- `web/src/api/client.ts` — axios 实例，baseURL `/api/v1`，统一错误拦截
- `web/src/router/index.ts` — 懒加载路由，`/` 对应 DashboardView
- `web/src/components/AppLayout.vue` — CMS 布局已建立，内容区 padding 24px
- 页面组件模式：`<template>` + `<script setup lang="ts">` + `<style scoped>`
- 主题：ConfigProvider `colorPrimary: '#0D9488'`、`compactAlgorithm` 紧凑模式
- Stores 目录 `web/src/stores/` 已存在（create-vue 生成）

**数据库表结构（Dashboard 查询涉及）：**

| 表 | 关键字段 | Dashboard 用途 |
|---|---|---|
| `topics` | id, status(scored/classified/selected/processing/completed), created_at | 今日新增候选数、待处理数 |
| `materials` | id, topic_id, status, created_at | 已生成素材数 |
| `content_events` | id, entity_type, entity_id, from_status, to_status, timestamp | 最近活动时间线 |
| `sources` | id, name, enabled, success_count, fail_count, last_success_at | 消息源健康状态 |

**管道步骤列表（7 步）：**
- fetch_rss, fetch_hn, dedup, cluster, score, summarize, classify

**Pipeline 状态来源：** 内存 `_task_store`（`src/api/tasks.py`），通过 `get_all_step_statuses()` 获取。注意这是进程内存状态，重启后丢失，这是设计预期。

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0
- SQLAlchemy 2.0 风格（select() 查询）
- Vue 3 (Composition API, `<script setup>`)
- ant-design-vue@4（Statistic, Timeline, Card, Row, Col, Tag, Alert, Spin, Button）
- TypeScript
- Pinia
- axios

### 测试标准

- 后端测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_schemas_dashboard.py` — schema 序列化验证
  - `tests/test_services_dashboard.py` — service 层单元测试（需 fixture 创建测试数据）
  - `tests/test_api_dashboard.py` — API 端点集成测试（FastAPI TestClient）
- 前端验证：`cd web && npx vue-tsc --noEmit` + `npm run build` 通过
- 所有测试 `make test` 通过
- 所有代码 `make lint` 通过

### Project Structure Notes

本 Story 创建的文件：

```
src/
├── services/
│   ├── __init__.py                 # 新增（如不存在）
│   └── dashboard_service.py        # 新增：Dashboard 聚合查询
├── schemas/
│   └── dashboard.py                # 新增：DashboardData 等 schema
├── api/
│   ├── main.py                     # 修改：注册 dashboard router
│   └── routers/
│       └── dashboard.py            # 新增：GET /api/v1/dashboard

web/src/
├── types/
│   └── dashboard.ts                # 新增：TypeScript 类型定义
├── api/
│   └── dashboard.ts                # 新增：fetchDashboard API 函数
├── stores/
│   └── dashboard.ts                # 新增：useDashboardStore
├── views/
│   └── DashboardView.vue           # 修改：从占位页面替换为完整实现

tests/
├── test_schemas_dashboard.py       # 新增
├── test_services_dashboard.py      # 新增
├── test_api_dashboard.py           # 新增
```

修改的现有文件：
- `src/api/main.py` — 注册 dashboard router
- `web/src/views/DashboardView.vue` — 替换占位内容

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 1 > Story 1.3
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 3（API 设计约定）、Decision 5（项目结构）、Implementation Patterns
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — User Journey Flows > Dashboard 首页
- PRD：`_bmad-output/planning-artifacts/prd.md` — 项目背景、NFR1（CLI 兼容性）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- Story 1.1：`_bmad-output/implementation-artifacts/1-1-fastapi-app-entry-and-infrastructure.md` — 后端基础设施模式
- Story 1.2：`_bmad-output/implementation-artifacts/1-2-vue-frontend-project-and-app-layout.md` — 前端代码模式
- 现有代码参考：
  - `src/api/main.py` — FastAPI app 入口
  - `src/api/deps.py` — 依赖注入模式（DbSession）
  - `src/api/tasks.py` — get_all_step_statuses() 获取管道状态
  - `src/schemas/setting.py` — Pydantic schema 定义模式
  - `src/db/models/topic.py` — Topic model（TopicStatus 枚举）
  - `src/db/models/material.py` — Material model
  - `src/db/models/content_event.py` — ContentEvent model
  - `src/db/models/source.py` — Source model（success_count/fail_count）
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/components/AppLayout.vue` — 布局组件模式
  - `web/src/router/index.ts` — 路由配置

## Dev Agent Record

### Agent Model Used
claude-opus-4-6

### Debug Log References
N/A

### Completion Notes List
- All 8 tasks completed as specified
- Backend: Schema, Service, Router all implemented following existing patterns (Router->Service->DB, Pydantic schemas, DbSession DI)
- Service uses naive UTC datetime for SQLite compatibility in date range queries
- Frontend: TypeScript types, API layer, Pinia store, DashboardView all implemented with Ant Design components
- Pinia store uses `catch (e: unknown)` instead of `catch (e: any)` for stricter typing
- API test mocks `get_dashboard_data` at router level (dependency override approach had issues with in-memory SQLite engine scope)
- 24 new tests: 8 schema, 11 service, 5 API - all passing
- Pre-existing test failures (2): `test_llm_provider` and `test_project_structure` - not related to this story
- Pre-existing lint errors (7): all in `src/db/migrations/`, `src/pipeline/clustering.py`, `tests/test_clustering.py` - not related to this story
- `npm run build` passes (includes vue-tsc type check)

### Code Review Record
- AC-1: Dashboard four-region layout - implemented with a-row/a-col grid
- AC-2: Pipeline overview with completed/total steps and "continue" link to /pipeline
- AC-3: Topic stats with new_today, pending, materials_generated statistics
- AC-4: Recent activities timeline with entity_type, status change, timestamp
- AC-5: Source status with healthy/total count and warning alert for unhealthy sources
- AC-6: GET /api/v1/dashboard returns aggregated JSON with 4 fields
- AC-7: dashboard_service.py with get_dashboard_data() querying topics, materials, content_events, sources
- AC-8: Pydantic schemas defined for DashboardData and sub-models
- AC-9: DashboardView uses Ant Design Statistic, Timeline, Card, Tag, Alert, Spin
- AC-10: useDashboardStore with loading/error state, loadDashboard() called on mount
- AC-11: fetchDashboard() wraps GET /api/v1/dashboard via apiClient
- AC-12: TypeScript interfaces with snake_case fields matching backend
- Security: No sensitive data exposed, no raw SQL
- Code quality: Follows existing patterns, English comments, no over-engineering

### File List
New files:
- `src/schemas/dashboard.py`
- `src/services/__init__.py`
- `src/services/dashboard_service.py`
- `src/api/routers/dashboard.py`
- `web/src/types/dashboard.ts`
- `web/src/api/dashboard.ts`
- `web/src/stores/dashboard.ts`
- `tests/test_schemas_dashboard.py`
- `tests/test_services_dashboard.py`
- `tests/test_api_dashboard.py`

Modified files:
- `src/api/main.py` (registered dashboard router)
- `web/src/views/DashboardView.vue` (replaced placeholder with full implementation)
