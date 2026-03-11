# Story 4.2: 话题选取与素材生成入口

Status: done

## Story

As a 运营人员，
I want 在候选列表中勾选话题并触发素材生成，
So that 选定的话题自动进入翻译加工流程。

## Acceptance Criteria

**AC-1: 批量操作栏显示**
**Given** 候选话题列表已展示，用户勾选了至少一个话题
**When** 查看表格上方区域
**Then** 筛选栏和表格之间出现批量操作栏，显示已选 N 个话题、"生成素材"按钮、"取消选择"按钮

**AC-2: 批量操作栏隐藏**
**Given** 候选话题列表已展示，未勾选任何话题
**When** 查看表格上方区域
**Then** 批量操作栏不显示（或隐藏）

**AC-3: 批量生成素材**
**Given** 用户勾选了一个或多个话题
**When** 点击批量操作栏中的"生成素材"按钮
**Then** 调用 `POST /api/v1/materials/generate`（body: `{ topic_ids: [...] }`），按钮显示加载态

**AC-4: 批量生成确认反馈**
**Given** 批量生成 API 调用成功返回
**When** 收到响应
**Then** 显示成功提示（"已触发 N 个话题的素材生成"），清空勾选状态，刷新话题列表数据

**AC-5: 批量生成失败反馈**
**Given** 批量生成 API 调用失败
**When** 收到错误响应
**Then** 显示错误提示（API 返回的错误信息），保留勾选状态不清空

**AC-6: 单条操作列——生成素材按钮**
**Given** 表格已展示话题数据
**When** 查看操作列
**Then** 每行显示"生成素材"按钮，点击直接触发该话题的素材生成（调用同一 API，topic_ids 只含当前话题 ID）

**AC-7: 单条生成反馈**
**Given** 单条话题点击"生成素材"按钮
**When** API 调用成功返回
**Then** 按钮变为加载态并在完成后恢复，显示成功提示，刷新话题列表

**AC-8: 状态更新**
**Given** 素材生成 API 成功触发后
**When** 话题列表刷新
**Then** 已触发生成的话题状态在列表中更新（后端状态变化通过刷新列表获取）

**AC-9: 已完成/处理中话题不可重复生成**
**Given** 话题状态为 processing 或 completed
**When** 查看该行的"生成素材"按钮
**Then** 按钮禁用，显示为灰色

**AC-10: Materials API 调用层**
**Given** 前端需要调用 Materials generate API
**When** 查看 `web/src/api/materials.ts`
**Then** 封装 `generateMaterials(topicIds: number[])` 函数，调用 `POST /api/v1/materials/generate`

**AC-11: Topics Store 扩展**
**Given** Topics Store 需要管理批量操作状态
**When** 查看 `web/src/stores/topics.ts`
**Then** 新增 `selectedRowKeys`（选中话题 ID 列表）、`generating`（生成中状态）、`generateMaterials()` action、`clearSelection()` action

**AC-12: TypeScript 类型定义**
**Given** 前端需要 Materials 相关类型
**When** 查看 `web/src/types/material.ts`
**Then** 定义 MaterialTaskResponse 类型，字段与后端 schema 对应（snake_case）

## Tasks / Subtasks

### Task 1: 创建 Material TypeScript 类型定义 [AC-12] [x]

1.1. 创建 `web/src/types/material.ts`：
  ```typescript
  export interface MaterialTaskResponse {
    task_id: string
    status: string // "started" | "already_running"
    topic_count: number | null
  }

  export interface GenerateMaterialRequest {
    topic_ids: number[]
  }
  ```
  - 字段名与后端 `src/schemas/material.py` 的 MaterialTaskResponse、GenerateMaterialRequest 完全对应（snake_case）
  - 后续 Story 4.3 会在此文件补充 MaterialDetail、MaterialListItem 等类型

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 创建 Materials API 调用函数 [AC-10] [x]

2.1. 创建 `web/src/api/materials.ts`：
  ```typescript
  import apiClient from './client'
  import type { MaterialTaskResponse, GenerateMaterialRequest } from '@/types/material'

  export async function generateMaterials(topicIds: number[]): Promise<MaterialTaskResponse> {
    const body: GenerateMaterialRequest = { topic_ids: topicIds }
    const response = await apiClient.post<MaterialTaskResponse>('/materials/generate', body)
    return response.data
  }
  ```
  - 遵循 `web/src/api/topics.ts` 的模式：import apiClient、返回 response.data
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）
  - 后续 Story 4.3 会在此文件补充 fetchMaterialDetail、updateMaterial 等函数

**验证：** TypeScript 编译无报错

### Task 3: 扩展 Topics Store 添加批量生成能力 [AC-11] [x]

3.1. 修改 `web/src/stores/topics.ts`：

**新增 import：**
```typescript
import { generateMaterials } from '@/api/materials'
```

**新增 state：**
```typescript
// Batch operation state
const selectedRowKeys = ref<number[]>([])
const generating = ref(false)
```

**新增 actions：**
```typescript
function setSelectedRowKeys(keys: number[]) {
  selectedRowKeys.value = keys
}

function clearSelection() {
  selectedRowKeys.value = []
}

async function triggerGenerateMaterials(topicIds: number[]): Promise<boolean> {
  generating.value = true
  try {
    const result = await generateMaterials(topicIds)
    if (result.status === 'already_running') {
      // Not an error, but inform the user
      return false
    }
    return true
  } catch (e: unknown) {
    // Error already handled by API interceptor (message.error)
    return false
  } finally {
    generating.value = false
  }
}
```

**修改 return：**
```typescript
return {
  // ... existing exports ...
  selectedRowKeys,
  generating,
  setSelectedRowKeys,
  clearSelection,
  triggerGenerateMaterials,
}
```

**关键设计要点：**
- `selectedRowKeys` 从 TopicsView.vue 移入 store 统一管理
- `generating` 追踪批量生成是否正在进行
- `triggerGenerateMaterials` 返回 boolean 表示是否成功触发（用于调用方决定后续操作）
- 不在 store 中调用 `message.success/error`（由组件层控制 UI 反馈）

**验证：** TypeScript 编译无报错

### Task 4: 修改 TopicsView 页面——添加批量操作栏和操作列 [AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9] [x]

4.1. 修改 `web/src/views/TopicsView.vue`，所有改动基于现有代码：

**4.1.1. 修改 script 部分：**

移除组件内的 `selectedRowKeys`（改用 store 的）：
```typescript
// Before (remove these lines):
const selectedRowKeys = ref<number[]>([])
const rowSelection = computed(() => ({
  selectedRowKeys: selectedRowKeys.value,
  onChange: (keys: number[]) => {
    selectedRowKeys.value = keys
  },
}))

// After:
const rowSelection = computed(() => ({
  selectedRowKeys: topicsStore.selectedRowKeys,
  onChange: (keys: number[]) => {
    topicsStore.setSelectedRowKeys(keys)
  },
}))
```

新增 import：
```typescript
import { message } from 'ant-design-vue'
```

新增操作列到 columns 定义（数组末尾追加）：
```typescript
{ title: '操作', key: 'action', width: 120, fixed: 'right' as const },
```

新增单条生成加载态追踪：
```typescript
// Track per-row generating state
const rowGenerating = ref<Record<number, boolean>>({})
```

新增批量生成处理函数：
```typescript
async function handleBatchGenerate() {
  const topicIds = [...topicsStore.selectedRowKeys]
  if (topicIds.length === 0) return

  const success = await topicsStore.triggerGenerateMaterials(topicIds)
  if (success) {
    message.success(`已触发 ${topicIds.length} 个话题的素材生成`)
    topicsStore.clearSelection()
    topicsStore.loadTopics()
  }
}
```

新增单条生成处理函数：
```typescript
async function handleSingleGenerate(topicId: number) {
  rowGenerating.value[topicId] = true
  try {
    const success = await topicsStore.triggerGenerateMaterials([topicId])
    if (success) {
      message.success('已触发素材生成')
      topicsStore.loadTopics()
    }
  } finally {
    rowGenerating.value[topicId] = false
  }
}
```

新增辅助函数判断是否可生成：
```typescript
function canGenerate(status: string): boolean {
  return status !== 'processing' && status !== 'completed'
}
```

**4.1.2. 修改 template 部分：**

在筛选栏 `</a-card>` 和 `<a-table>` 之间插入批量操作栏：
```vue
<!-- Batch action bar -->
<div
  v-if="topicsStore.selectedRowKeys.length > 0"
  style="margin-bottom: 16px; padding: 8px 16px; background: #f0f5ff; border-radius: 4px; display: flex; align-items: center; gap: 16px"
>
  <span>已选择 {{ topicsStore.selectedRowKeys.length }} 个话题</span>
  <a-button
    type="primary"
    size="small"
    :loading="topicsStore.generating"
    @click="handleBatchGenerate"
  >
    生成素材
  </a-button>
  <a-button size="small" @click="topicsStore.clearSelection()">
    取消选择
  </a-button>
</div>
```

在表格的 `#bodyCell` slot 中追加操作列渲染：
```vue
<!-- Action column -->
<template v-else-if="column.key === 'action'">
  <a-button
    type="link"
    size="small"
    :disabled="!canGenerate(record.status)"
    :loading="rowGenerating[record.id] || false"
    @click="handleSingleGenerate(record.id)"
  >
    生成素材
  </a-button>
</template>
```

**4.1.3. 关键设计要点：**
- 批量操作栏使用 `v-if` 控制显隐，只在有选中话题时显示
- 批量操作栏背景使用 `#f0f5ff`（Ant Design 的 blue-1 色，表示信息性区域）
- `rowSelection.onChange` 直接更新 store 的 `selectedRowKeys`
- 单条生成按钮对 processing/completed 状态禁用（`canGenerate` 函数）
- 单条生成使用 `rowGenerating` 追踪每行独立的加载态，不影响其他行
- 成功后调用 `topicsStore.loadTopics()` 刷新列表获取最新状态
- 失败时 API 拦截器已自动弹出错误消息，组件层不重复处理

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 5: 端到端验证 [ ]

5.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

5.2. 浏览器访问 `http://localhost:5173/topics`，验证：
  - 表格新增"操作"列，每行显示"生成素材"按钮
  - 未勾选话题时，批量操作栏不显示
  - 勾选一个或多个话题后，筛选栏下方出现批量操作栏（"已选择 N 个话题" + "生成素材" + "取消选择"）
  - 点击"取消选择"后勾选清空，批量操作栏消失
  - 点击批量"生成素材"按钮，按钮显示加载态，成功后弹出"已触发 N 个话题的素材生成"，勾选清空，列表刷新
  - 点击单条"生成素材"按钮，该行按钮显示加载态，成功后弹出"已触发素材生成"，列表刷新
  - processing/completed 状态的话题行"生成素材"按钮为禁用态
  - API 调用失败时弹出错误信息，勾选状态保留

5.3. 验证构建：
  - `cd web && npm run build` 通过

5.4. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 4.1 提供的 Materials API（`POST /api/v1/materials/generate`）
2. **前端 API 层隔离：** 通过 `web/src/api/materials.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useTopicsStore` 已有的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，不自定义 CSS 主题
6. **代码注释使用英文**
7. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`

### 已有后端 API 接口（Story 4.1 已实现）

| 端点 | 方法 | 说明 | 请求体 | 响应类型 |
|------|------|------|--------|---------|
| `/api/v1/materials/generate` | POST | 批量触发素材生成 | `{ topic_ids: [int] }` | `{ task_id, status, topic_count }` |

**响应字段说明：**
- `task_id` (string) — 后台任务 ID
- `status` (string) — "started" 或 "already_running"
- `topic_count` (int | null) — 触发的话题数量

**错误响应：**
- 400: `topic_ids` 为空
- 已有生成任务运行中时返回 `status: "already_running"`（不是错误，HTTP 200）

### 现有 TopicsView.vue 代码状态（Story 3.2 已实现）

**已有功能（不修改）：**
- 筛选栏（分类/状态/时间/排序）
- 表格（勾选框/标题/评分/分类/来源数/状态/创建时间列）
- 行展开详情面板
- 分页
- 所有辅助函数（classificationColor、statusColor、statusLabel、formatTime）

**已预留的代码（本 Story 接手）：**
- `selectedRowKeys` ref — 已在组件内定义，本 Story 迁移到 store
- `rowSelection` computed — 已在组件内定义，本 Story 修改为使用 store 数据

**本 Story 新增：**
- 操作列（"生成素材"按钮）
- 批量操作栏（选中后出现）
- `handleBatchGenerate`、`handleSingleGenerate`、`canGenerate` 函数
- `rowGenerating` ref（单条加载态追踪）

### 前端代码模式参照（已建立的模式）

**API 调用层模式：** `web/src/api/topics.ts`
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/topics.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T>(initialValue)` 定义状态
- action 函数返回结果供组件层使用
- 不在 store 中调用 `message.success/error`

**TypeScript 类型模式：** `web/src/types/topic.ts`
- export interface，字段名 snake_case
- 日期时间字段用 `string | null`

**页面组件模式：** `web/src/views/TopicsView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- 使用 `ant-design-vue` 的 `message` 进行用户反馈

**组件库使用：** Ant Design Vue 4.x
- Table（rowSelection、expandedRowRender、bodyCell slot）
- Button（type="primary"、type="link"、loading、disabled）
- Tag（color）
- message.success / message.error

### 状态流转说明

话题在后端的状态变化（由 `translate_topic_to_material` 函数控制）：
- `selected` → `processing`（翻译开始时）
- `processing` → 不变（翻译完成后话题状态不再变化，Material 状态为 draft）

前端通过刷新列表获取最新状态，不做客户端状态模拟。

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Table, Button, Tag, message）
- axios（通过 apiClient 封装）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证：批量操作栏显隐、批量生成、单条生成、禁用状态、成功/失败反馈、列表刷新

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── material.ts                  # 新增：Material TypeScript 类型（MaterialTaskResponse、GenerateMaterialRequest）
├── api/
│   └── materials.ts                 # 新增：Materials API 调用函数（generateMaterials）
├── stores/
│   └── topics.ts                    # 修改：新增 selectedRowKeys、generating、triggerGenerateMaterials、clearSelection
├── views/
│   └── TopicsView.vue               # 修改：新增批量操作栏、操作列、生成函数
```

不修改后端文件。不修改其他前端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 4 > Story 4.2
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 2（候选浏览与素材生成）、批量操作支持
- Story 3.2：`_bmad-output/implementation-artifacts/3-2-candidate-topics-list-page.md` — TopicsView 现有实现、rowSelection 预留
- Story 4.1：`_bmad-output/implementation-artifacts/4-1-material-service-and-api.md` — POST /api/v1/materials/generate API 定义、MaterialTaskResponse schema
- 现有代码参考：
  - `web/src/views/TopicsView.vue` — 现有候选话题页面（本 Story 在此基础上修改）
  - `web/src/stores/topics.ts` — 现有 Topics Store（本 Story 扩展）
  - `web/src/api/topics.ts` — API 调用模式参照
  - `web/src/api/client.ts` — axios 实例 + 错误拦截模式
  - `web/src/types/topic.ts` — TypeScript 类型模式参照
  - `src/api/routers/materials.py` — 后端 Materials Router（POST /generate 端点实现）
  - `src/schemas/material.py` — 后端 Pydantic schema（GenerateMaterialRequest、MaterialTaskResponse）
