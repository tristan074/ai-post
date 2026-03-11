# Story 2.2: 管道控制台页面

Status: done

## Story

As a 运营人员，
I want 在管道控制台页面看到所有步骤的状态，点击按钮触发执行，查看结果统计和日志，
So that 无需终端即可完成每日内容获取和处理全流程。

## Acceptance Criteria

**AC-1: 步骤流视图展示**
**Given** Pipeline API 已就绪（Story 2.1 完成）
**When** 运营人员访问管道控制台页面 `/pipeline`
**Then** 页面展示步骤流视图，按顺序排列 7 个步骤卡片：内容获取（RSS）→ 内容获取（HN）→ 去重 → 聚类 → 评分 → 摘要 → 分类

**AC-2: 步骤卡片状态展示**
**Given** 管道控制台页面已加载
**When** 查看每个步骤卡片
**Then** 显示当前状态：未执行（idle）灰色 + "执行"按钮；执行中（running）蓝色 + 加载动画；成功（completed）绿色 + 结果统计摘要；失败（failed）红色 + "重试"按钮 + 错误原因摘要

**AC-3: 触发执行**
**Given** 步骤卡片显示"执行"按钮（idle 或 completed 状态）
**When** 点击"执行"按钮
**Then** 调用 `POST /api/v1/pipeline/{step}/run`，按钮立即变为加载态（disabled），页面启动 3 秒轮询

**AC-4: 轮询状态更新**
**Given** 步骤已触发执行
**When** 前端每 3 秒轮询 `GET /api/v1/pipeline/status`
**Then** 页面根据返回数据实时更新各步骤卡片状态，执行中步骤持续轮询

**AC-5: 轮询自动停止**
**Given** 步骤执行完成（status 变为 completed 或 failed）
**When** 轮询检测到没有任何步骤处于 running 状态
**Then** 自动停止轮询，更新步骤卡片显示最终结果

**AC-6: 结果统计展示**
**Given** 步骤执行成功
**When** 查看步骤卡片
**Then** 卡片显示结果统计摘要：处理 X 条、跳过 Y 条、失败 Z 条、新增 W 条（来自 StepResult），执行耗时

**AC-7: 日志展开/折叠**
**Given** 步骤卡片有执行结果（completed 或 failed）
**When** 点击步骤卡片展开区域
**Then** 展开显示详细信息（调用 `GET /api/v1/pipeline/{step}/logs`），包括 StepResult 中的 details、error_message 等

**AC-8: 失败步骤重试**
**Given** 步骤执行失败
**When** 点击"重试"按钮
**Then** 调用同一 `POST /api/v1/pipeline/{step}/run` API，行为与首次执行一致

**AC-9: 全部完成提示**
**Given** 所有 7 个步骤执行完成（status 均为 completed）
**When** 查看页面底部
**Then** 显示"今日处理完成"提示文字 + "前往候选列表"链接（跳转到 `/topics`）

**AC-10: Pinia Store 管理**
**Given** 前端需要管理管道状态和轮询逻辑
**When** 查看 `web/src/stores/pipeline.ts`
**Then** 定义 `usePipelineStore`，包含 loading/error 状态管理、步骤状态数据、轮询启停逻辑、runStep/fetchStatus 等 action

**AC-11: 前端 API 调用层**
**Given** 前端需要调用 Pipeline API
**When** 查看 `web/src/api/pipeline.ts`
**Then** 封装 `runStep(step)`、`fetchPipelineStatus()`、`fetchStepLogs(step)` 函数

**AC-12: TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/pipeline.ts`
**Then** 定义 StepResult、StepStatus、PipelineStatus、RunStepResponse 类型，字段名与后端 snake_case 一致

**AC-13: PipelineSteps 步骤流组件**
**Given** 步骤流视图需要独立可复用组件
**When** 查看 `web/src/components/PipelineSteps.vue`
**Then** 实现步骤流组件，接收步骤状态数据 props，渲染 7 个步骤卡片，支持展开/折叠、执行/重试操作的事件 emit

**AC-14: 页面加载初始化**
**Given** 运营人员首次进入管道控制台页面
**When** 页面 mounted
**Then** 自动调用 `GET /api/v1/pipeline/status` 获取各步骤当前状态，如有步骤处于 running 状态则自动启动轮询

## Tasks / Subtasks

### Task 1: 创建 Pipeline TypeScript 类型定义 [AC-12] [x]

1.1. 创建 `web/src/types/pipeline.ts`：
  ```typescript
  export interface StepResult {
    step_name: string
    status: string  // "completed" | "failed"
    processed: number
    skipped: number
    failed: number
    created: number
    error_message: string | null
    duration_seconds: number
    details: Record<string, unknown> | null
  }

  export interface StepStatus {
    step_name: string
    status: string  // "running" | "completed" | "failed" | "idle"
    task_id: string | null
    started_at: string | null
    finished_at: string | null
    result: StepResult | null
    error: string | null
  }

  export interface PipelineStatus {
    steps: StepStatus[]
  }

  export interface RunStepResponse {
    task_id: string
    status: string  // "started" | "already_running"
  }
  ```
  - 字段名与后端 `src/schemas/pipeline.py` 完全对应（snake_case）

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 创建 Pipeline API 调用函数 [AC-11] [x]

2.1. 创建 `web/src/api/pipeline.ts`：
  ```typescript
  import apiClient from './client'
  import type { PipelineStatus, RunStepResponse, StepStatus } from '@/types/pipeline'

  export async function fetchPipelineStatus(): Promise<PipelineStatus> {
    const response = await apiClient.get<PipelineStatus>('/pipeline/status')
    return response.data
  }

  export async function runStep(step: string): Promise<RunStepResponse> {
    const response = await apiClient.post<RunStepResponse>(`/pipeline/${step}/run`)
    return response.data
  }

  export async function fetchStepLogs(step: string): Promise<StepStatus> {
    const response = await apiClient.get<StepStatus>(`/pipeline/${step}/logs`)
    return response.data
  }
  ```
  - 遵循 `web/src/api/dashboard.ts` 的模式：import apiClient、返回 response.data
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Pinia Pipeline Store [AC-10, AC-4, AC-5, AC-14] [x]

3.1. 创建 `web/src/stores/pipeline.ts`：
  ```typescript
  import { ref, computed } from 'vue'
  import { defineStore } from 'pinia'
  import type { PipelineStatus, StepStatus, StepResult } from '@/types/pipeline'
  import { fetchPipelineStatus, runStep as apiRunStep, fetchStepLogs } from '@/api/pipeline'

  const POLL_INTERVAL = 3000  // 3 seconds

  export const usePipelineStore = defineStore('pipeline', () => {
    const pipelineStatus = ref<PipelineStatus | null>(null)
    const loading = ref(false)
    const error = ref<string | null>(null)
    const expandedLogs = ref<Record<string, StepStatus | null>>({})

    let pollTimer: ReturnType<typeof setInterval> | null = null

    // Computed: check if any step is running
    const hasRunningStep = computed(() => {
      if (!pipelineStatus.value) return false
      return pipelineStatus.value.steps.some(s => s.status === 'running')
    })

    // Computed: check if all steps are completed
    const allCompleted = computed(() => {
      if (!pipelineStatus.value) return false
      return pipelineStatus.value.steps.every(s => s.status === 'completed')
    })

    async function loadStatus() {
      loading.value = true
      error.value = null
      try {
        pipelineStatus.value = await fetchPipelineStatus()
        // Auto-start polling if any step is running
        if (hasRunningStep.value) {
          startPolling()
        }
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to load pipeline status'
      } finally {
        loading.value = false
      }
    }

    async function triggerStep(stepName: string) {
      error.value = null
      try {
        await apiRunStep(stepName)
        // Immediately refresh status and start polling
        await loadStatusSilent()
        startPolling()
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : `Failed to trigger step: ${stepName}`
      }
    }

    async function loadStatusSilent() {
      // Refresh without setting loading flag (for polling)
      try {
        pipelineStatus.value = await fetchPipelineStatus()
        // Stop polling if no step is running
        if (!hasRunningStep.value) {
          stopPolling()
        }
      } catch (e: unknown) {
        // Polling errors don't set error state to avoid flickering
        console.error('[Pipeline Poll Error]', e)
      }
    }

    async function loadStepLogs(stepName: string) {
      try {
        const logs = await fetchStepLogs(stepName)
        expandedLogs.value[stepName] = logs
      } catch (e: unknown) {
        console.error(`[Pipeline Logs Error] ${stepName}`, e)
        expandedLogs.value[stepName] = null
      }
    }

    function startPolling() {
      if (pollTimer) return  // Already polling
      pollTimer = setInterval(() => {
        loadStatusSilent()
      }, POLL_INTERVAL)
    }

    function stopPolling() {
      if (pollTimer) {
        clearInterval(pollTimer)
        pollTimer = null
      }
    }

    // Cleanup on store dispose
    function $dispose() {
      stopPolling()
    }

    return {
      pipelineStatus,
      loading,
      error,
      expandedLogs,
      hasRunningStep,
      allCompleted,
      loadStatus,
      triggerStep,
      loadStepLogs,
      startPolling,
      stopPolling,
    }
  })
  ```

**关键设计要点：**
- `loadStatus()` 初始加载时带 loading 状态，用于首次进入页面
- `loadStatusSilent()` 轮询时不设 loading（避免界面闪烁），轮询出错只 console.error 不弹提示
- `startPolling()` 幂等（已有 timer 不重复创建）
- `stopPolling()` 在没有 running 步骤时自动调用
- `triggerStep()` 触发后立即刷新状态并启动轮询
- `allCompleted` computed 用于页面底部"全部完成"提示
- `expandedLogs` 缓存已展开步骤的详细日志数据
- 遵循 `useDashboardStore` 的 loading/error 模式

**验证：** TypeScript 编译无报错

### Task 4: 创建 PipelineSteps 步骤流组件 [AC-1, AC-2, AC-6, AC-7, AC-13] [x]

4.1. 创建 `web/src/components/PipelineSteps.vue`：

**Props 定义：**
```typescript
interface Props {
  steps: StepStatus[]
  expandedLogs: Record<string, StepStatus | null>
}
```

**Events 定义：**
```typescript
interface Emits {
  (e: 'run', stepName: string): void
  (e: 'expand', stepName: string): void
}
```

**组件结构设计：**

步骤流视图使用垂直排列的步骤卡片列表，每个步骤卡片使用 Ant Design Card 组件。

**步骤显示名称映射表：**

| step_name | 显示名称 | 图标 |
|-----------|---------|------|
| fetch_rss | 内容获取（RSS） | CloudDownloadOutlined |
| fetch_hn | 内容获取（HN） | CloudDownloadOutlined |
| dedup | 去重 | DeleteOutlined |
| cluster | 聚类 | ClusterOutlined |
| score | 评分 | StarOutlined |
| summarize | 摘要 | FileTextOutlined |
| classify | 分类 | TagsOutlined |

**每个步骤卡片的渲染逻辑：**

- **卡片头部：** 步骤序号 + 步骤中文名称 + 状态标签（a-tag）
  - idle: `<a-tag>未执行</a-tag>`（默认色）
  - running: `<a-tag color="processing">执行中</a-tag>` + `<LoadingOutlined />`
  - completed: `<a-tag color="success">成功</a-tag>`
  - failed: `<a-tag color="error">失败</a-tag>`

- **卡片主体（completed 状态）：** 结果统计行
  - "处理 {processed} 条 · 跳过 {skipped} 条 · 失败 {failed} 条 · 新增 {created} 条"
  - "耗时 {duration_seconds}s"
  - 来自 `step.result` 字段

- **卡片主体（failed 状态）：** 错误摘要
  - 显示 `step.result?.error_message` 或 `step.error`
  - 红色文字

- **卡片主体（running 状态）：**
  - `<a-spin />` 加载动画 + "执行中..."文字

- **操作按钮区：**
  - idle 或 completed 状态：`<a-button type="primary" size="small">执行</a-button>`
  - running 状态：`<a-button disabled loading>执行中</a-button>`
  - failed 状态：`<a-button type="primary" danger size="small">重试</a-button>` + `<a-button size="small">执行</a-button>`

- **展开区域（completed 或 failed 状态）：**
  - 展开/收起按钮（"查看详情" / "收起"）
  - 点击时 emit `expand` 事件，store 调用 `loadStepLogs(stepName)` 获取数据
  - 展开后渲染 `expandedLogs[stepName]` 的详细信息：
    - completed: result.details 的键值对（JSON 格式），started_at、finished_at 时间信息
    - failed: 完整 error_message、started_at、finished_at

**步骤间连接线：**
- 使用 CSS 伪元素或 Ant Design 的 Steps 组件的竖线效果
- 或者简单地使用带左侧竖线的列表布局（border-left + padding-left）

4.2. 组件模板结构参考：
  ```vue
  <template>
    <div class="pipeline-steps">
      <div
        v-for="(step, index) in steps"
        :key="step.step_name"
        class="step-card"
      >
        <!-- Step indicator line -->
        <div class="step-indicator">
          <div class="step-dot" :class="stepDotClass(step)" />
          <div v-if="index < steps.length - 1" class="step-line" />
        </div>

        <!-- Step content -->
        <div class="step-content">
          <a-card size="small" :bordered="true">
            <!-- Header: name + status tag -->
            <template #title>
              <span>{{ index + 1 }}. {{ stepLabel(step.step_name) }}</span>
              <a-tag :color="statusTagColor(step.status)" style="margin-left: 8px">
                {{ statusTagText(step.status) }}
              </a-tag>
              <LoadingOutlined v-if="step.status === 'running'" style="margin-left: 4px" />
            </template>

            <!-- Action buttons in extra slot -->
            <template #extra>
              <a-button
                v-if="step.status === 'idle' || step.status === 'completed'"
                type="primary"
                size="small"
                @click="$emit('run', step.step_name)"
              >
                执行
              </a-button>
              <a-button
                v-else-if="step.status === 'running'"
                size="small"
                disabled
                loading
              >
                执行中
              </a-button>
              <a-space v-else-if="step.status === 'failed'">
                <a-button type="primary" danger size="small" @click="$emit('run', step.step_name)">
                  重试
                </a-button>
              </a-space>
            </template>

            <!-- Body: result stats or running indicator -->
            <div v-if="step.status === 'running'" style="text-align: center; padding: 8px 0">
              <a-spin />
              <div style="margin-top: 8px; color: #6B7280">执行中...</div>
            </div>

            <div v-else-if="step.status === 'completed' && step.result">
              <a-space :size="16">
                <a-typography-text>处理 {{ step.result.processed }} 条</a-typography-text>
                <a-typography-text type="secondary">跳过 {{ step.result.skipped }}</a-typography-text>
                <a-typography-text v-if="step.result.failed > 0" type="danger">失败 {{ step.result.failed }}</a-typography-text>
                <a-typography-text type="success">新增 {{ step.result.created }}</a-typography-text>
              </a-space>
              <div style="margin-top: 4px">
                <a-typography-text type="secondary" style="font-size: 12px">
                  耗时 {{ step.result.duration_seconds }}s
                </a-typography-text>
              </div>
            </div>

            <div v-else-if="step.status === 'failed'">
              <a-typography-text type="danger">
                {{ step.result?.error_message || step.error || '未知错误' }}
              </a-typography-text>
            </div>

            <div v-else>
              <a-typography-text type="secondary">等待执行</a-typography-text>
            </div>

            <!-- Expandable details -->
            <div v-if="step.status === 'completed' || step.status === 'failed'" style="margin-top: 8px">
              <a-button
                type="link"
                size="small"
                style="padding: 0"
                @click="toggleExpand(step.step_name)"
              >
                {{ isExpanded(step.step_name) ? '收起' : '查看详情' }}
              </a-button>
              <div v-if="isExpanded(step.step_name)" style="margin-top: 8px">
                <a-spin v-if="!expandedLogs[step.step_name]" size="small" />
                <div v-else>
                  <a-descriptions :column="2" size="small" bordered>
                    <a-descriptions-item label="开始时间">
                      {{ formatTime(expandedLogs[step.step_name]!.started_at) }}
                    </a-descriptions-item>
                    <a-descriptions-item label="结束时间">
                      {{ formatTime(expandedLogs[step.step_name]!.finished_at) }}
                    </a-descriptions-item>
                  </a-descriptions>
                  <div
                    v-if="expandedLogs[step.step_name]?.result?.details"
                    style="margin-top: 8px"
                  >
                    <a-typography-text strong style="font-size: 12px">详细数据：</a-typography-text>
                    <pre style="font-size: 12px; background: #f5f5f5; padding: 8px; border-radius: 4px; margin-top: 4px">{{ JSON.stringify(expandedLogs[step.step_name]!.result!.details, null, 2) }}</pre>
                  </div>
                  <div
                    v-if="expandedLogs[step.step_name]?.result?.error_message"
                    style="margin-top: 8px"
                  >
                    <a-alert
                      type="error"
                      :message="expandedLogs[step.step_name]!.result!.error_message"
                      size="small"
                    />
                  </div>
                </div>
              </div>
            </div>
          </a-card>
        </div>
      </div>
    </div>
  </template>
  ```

4.3. 组件 script 和 style：
  - `<script setup lang="ts">` 中定义 props、emits、辅助函数（stepLabel、statusTagColor、statusTagText、formatTime）
  - 使用内部 `expandedSet` ref 维护展开状态（`Set<string>`）
  - `toggleExpand(stepName)` 切换展开/收起，首次展开时 emit `expand` 触发日志加载
  - CSS 样式实现步骤流左侧竖线效果：
    ```css
    .pipeline-steps {
      max-width: 800px;
    }
    .step-card {
      display: flex;
      position: relative;
    }
    .step-indicator {
      display: flex;
      flex-direction: column;
      align-items: center;
      width: 24px;
      margin-right: 12px;
    }
    .step-dot {
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: #d9d9d9;
      margin-top: 14px;
      flex-shrink: 0;
    }
    .step-dot.running { background: #1890ff; }
    .step-dot.completed { background: #52c41a; }
    .step-dot.failed { background: #ff4d4f; }
    .step-line {
      width: 2px;
      flex: 1;
      background: #e5e7eb;
    }
    .step-content {
      flex: 1;
      margin-bottom: 8px;
    }
    ```

**验证：** TypeScript 编译无报错，组件 props/emits 类型正确

### Task 5: 实现 PipelineView 页面 [AC-1, AC-3, AC-8, AC-9, AC-14] [x]

5.1. 替换 `web/src/views/PipelineView.vue` 占位内容为完整实现：

  **页面结构：**
  - 页面标题 "管道控制台"
  - loading 状态：`<a-spin />`
  - error 状态：`<a-alert type="error" />` + 重试按钮
  - 主体：`<PipelineSteps />` 组件
  - 底部：全部完成提示（条件渲染）

  ```vue
  <template>
    <div>
      <a-typography-title :level="3">管道控制台</a-typography-title>
      <a-spin :spinning="pipelineStore.loading">
        <a-alert
          v-if="pipelineStore.error"
          type="error"
          :message="pipelineStore.error"
          show-icon
          style="margin-bottom: 16px"
        >
          <template #action>
            <a-button size="small" @click="pipelineStore.loadStatus()">重试</a-button>
          </template>
        </a-alert>

        <template v-if="pipelineStore.pipelineStatus">
          <PipelineSteps
            :steps="pipelineStore.pipelineStatus.steps"
            :expanded-logs="pipelineStore.expandedLogs"
            @run="handleRun"
            @expand="handleExpand"
          />

          <!-- All completed banner -->
          <a-alert
            v-if="pipelineStore.allCompleted"
            type="success"
            show-icon
            style="margin-top: 16px; max-width: 800px"
          >
            <template #message>
              今日处理完成
              <a-button
                type="link"
                size="small"
                @click="router.push('/topics')"
              >
                前往候选列表
              </a-button>
            </template>
          </a-alert>
        </template>
      </a-spin>
    </div>
  </template>

  <script setup lang="ts">
  import { onMounted, onUnmounted } from 'vue'
  import { useRouter } from 'vue-router'
  import { usePipelineStore } from '@/stores/pipeline'
  import PipelineSteps from '@/components/PipelineSteps.vue'

  const router = useRouter()
  const pipelineStore = usePipelineStore()

  function handleRun(stepName: string) {
    pipelineStore.triggerStep(stepName)
  }

  function handleExpand(stepName: string) {
    pipelineStore.loadStepLogs(stepName)
  }

  onMounted(() => {
    pipelineStore.loadStatus()
  })

  onUnmounted(() => {
    pipelineStore.stopPolling()
  })
  </script>
  ```

**关键设计要点：**
- `onMounted` 自动加载状态，store 内部会判断是否需要启动轮询
- `onUnmounted` 停止轮询（防止离开页面后继续轮询）
- PipelineSteps 组件通过 events 与页面解耦，页面负责调用 store 方法
- 全部完成提示使用 `pipelineStore.allCompleted` computed

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 6: 端到端验证

6.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

6.2. 浏览器访问 `http://localhost:5173/pipeline`，验证：
  - 页面显示"管道控制台"标题
  - 7 个步骤卡片按顺序展示，初始均为 idle 状态
  - 点击"执行"按钮后，步骤变为 running 状态（蓝色 + 加载动画）
  - 执行完成后自动更新为 completed/failed 状态
  - 成功步骤显示结果统计数字
  - 点击"查看详情"展开显示时间信息和详细数据
  - 失败步骤显示错误信息和"重试"按钮
  - 全部完成后底部显示"今日处理完成" + "前往候选列表"链接

6.3. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

6.4. 验证前端构建：
  - `cd web && npm run build` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 2.1 提供的 Pipeline API
2. **前端 API 层隔离：** 通过 `web/src/api/pipeline.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useDashboardStore` 的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **轮询间隔统一 3 秒：** 不在组件中硬编码不同间隔，统一在 store 中定义常量
6. **不做过度定制：** 使用 Ant Design Vue 默认样式，不自定义 CSS 主题
7. **代码注释使用英文**
8. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`

### 已有后端 API 接口（Story 2.1 已实现）

| 端点 | 方法 | 说明 | 响应类型 |
|------|------|------|---------|
| `/api/v1/pipeline/status` | GET | 获取 7 个步骤当前状态 | `PipelineStatus { steps: StepStatus[] }` |
| `/api/v1/pipeline/{step}/run` | POST | 触发步骤后台执行 | `RunStepResponse { task_id, status }` |
| `/api/v1/pipeline/{step}/logs` | GET | 获取步骤最近一次执行详情 | `StepStatus` |

**有效的 step 名称（7 个）：**
- `fetch_rss`, `fetch_hn`, `dedup`, `cluster`, `score`, `summarize`, `classify`

**StepStatus.status 可能值：**
- `idle` — 未执行过（初始状态、进程重启后）
- `running` — 正在后台执行
- `completed` — 执行成功
- `failed` — 执行失败

**RunStepResponse.status 可能值：**
- `started` — 成功触发
- `already_running` — 该步骤已在运行中，不重复触发

**StepResult 字段说明：**
- `processed` — 本步骤处理的总条目数
- `skipped` — 跳过的条目数（已处理过或不符合条件）
- `failed` — 处理失败的条目数
- `created` — 新创建/产出的条目数
- `duration_seconds` — 执行耗时（秒）
- `details` — 步骤特定的额外信息（如 score 步骤的 top5、classify 的 hot_count/warm_count）
- `error_message` — 失败时的错误描述

### 前端代码模式参照（Story 1.2 + 1.3 已建立）

**API 调用层模式：** `web/src/api/dashboard.ts`
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/dashboard.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T | null>(null)` 数据、`ref(false)` loading、`ref<string | null>(null)` error
- `catch (e: unknown)` + `e instanceof Error ? e.message : 'fallback'`
- 返回所有 ref 和 function

**TypeScript 类型模式：** `web/src/types/dashboard.ts`
- export interface，字段名 snake_case
- 日期时间字段用 `string | null`

**页面组件模式：** `web/src/views/DashboardView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `a-spin :spinning` 包裹内容
- `a-alert v-if error` 错误展示 + 重试按钮
- `template v-if data` 有数据时渲染

**组件库使用：** Ant Design Vue 4.x
- Card、Tag、Button、Spin、Alert、Space、Typography、Descriptions、Row、Col
- ConfigProvider 已启用 `compactAlgorithm` 紧凑模式 + `colorPrimary: '#0D9488'` Teal 主色

### 步骤流视图设计说明

步骤流视图不使用 Ant Design Steps 组件（Steps 组件更适合线性向导流程，不适合每步独立操作+展开详情的场景），而是使用自定义的垂直卡片列表布局：

- 左侧：步骤指示器（圆点 + 连接线），用颜色表示状态
- 右侧：Ant Design Card 组件，包含标题行（步骤名+状态标签）、内容区（统计/错误/加载）、操作按钮、展开详情区域
- 这种设计允许每个步骤卡片有丰富的内容空间，适合展示统计摘要和展开详情

### 轮询逻辑说明

**轮询状态机：**
```
页面进入 → loadStatus() → 有 running 步骤? → 是 → startPolling()
                                            → 否 → 不轮询

点击"执行" → triggerStep() → runStep API → loadStatusSilent() → startPolling()

轮询中 → loadStatusSilent() → 有 running 步骤? → 是 → 继续轮询
                                              → 否 → stopPolling()

页面离开 → onUnmounted() → stopPolling()
```

**轮询行为：**
- 只轮询 `/api/v1/pipeline/status`（获取所有步骤状态），不逐个轮询
- 轮询请求失败不中断轮询（console.error 后继续）
- 轮询请求失败不显示 error alert（避免界面闪烁）
- 轮询间隔 3 秒，使用 `setInterval`

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Card, Tag, Button, Spin, Alert, Space, Typography, Descriptions）
- @ant-design/icons-vue（LoadingOutlined, CloudDownloadOutlined, DeleteOutlined, StarOutlined, FileTextOutlined, TagsOutlined, CheckCircleOutlined, CloseCircleOutlined）
- axios（通过 apiClient 封装）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证各状态展示、按钮交互、轮询行为

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── pipeline.ts                # 新增：Pipeline TypeScript 类型
├── api/
│   └── pipeline.ts                # 新增：Pipeline API 调用函数
├── stores/
│   └── pipeline.ts                # 新增：usePipelineStore（状态 + 轮询）
├── components/
│   └── PipelineSteps.vue          # 新增：步骤流组件
├── views/
│   └── PipelineView.vue           # 修改：从占位页面替换为完整实现
```

不修改后端文件。不修改其他前端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 2 > Story 2.2
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 2（异步任务管理，前端轮询策略）、Decision 5（项目结构，前端目录）、Implementation Patterns（命名规范、轮询模式）
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 1（每日内容获取与处理）、管道控制台页面设计
- Story 2.1：`_bmad-output/implementation-artifacts/2-1-pipeline-service-and-api.md` — Pipeline API 接口定义、schema 定义
- Story 1.2：`_bmad-output/implementation-artifacts/1-2-vue-frontend-project-and-app-layout.md` — 前端代码模式（布局、路由、axios）
- Story 1.3：`_bmad-output/implementation-artifacts/1-3-dashboard-homepage.md` — 前端代码模式（Pinia store、API 层、TypeScript 类型、页面组件）
- 现有代码参考：
  - `src/api/routers/pipeline.py` — 后端 Pipeline API 实现
  - `src/schemas/pipeline.py` — 后端 Pydantic schema 定义（类型对照）
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/api/dashboard.ts` — API 调用函数模式
  - `web/src/stores/dashboard.ts` — Pinia store 模式
  - `web/src/types/dashboard.ts` — TypeScript 类型模式
  - `web/src/views/DashboardView.vue` — 页面组件模式
  - `web/src/router/index.ts` — 路由已有 `/pipeline` 路由指向 PipelineView

## Dev Agent Record

- **实现日期：** 2026-03-12
- **所有 AC 已满足：** AC-1 ~ AC-14 全部实现
- **构建验证：** `cd web && npm run build` 通过（含 vue-tsc 类型检查）
- **创建文件：**
  - `web/src/types/pipeline.ts` — TypeScript 类型定义，字段与后端 snake_case 一致
  - `web/src/api/pipeline.ts` — API 调用层（fetchPipelineStatus, runStep, fetchStepLogs）
  - `web/src/stores/pipeline.ts` — Pinia store（状态管理 + 3 秒轮询逻辑）
  - `web/src/components/PipelineSteps.vue` — 步骤流组件（垂直卡片列表 + 左侧状态指示器）
- **修改文件：**
  - `web/src/views/PipelineView.vue` — 从占位页面替换为完整实现
- **未修改后端文件**
- **备注：** 严格按照 spec 中的代码模板实现，遵循已有 dashboard 模式
