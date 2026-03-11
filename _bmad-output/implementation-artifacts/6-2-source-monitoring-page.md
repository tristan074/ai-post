# Story 6.2: 消息源监控页面

Status: done

## Story

As a 运营人员，
I want 查看所有消息源的状态、最近抓取时间和成功率，
So that 及时发现抓取异常的源并排查问题。

## Acceptance Criteria

**AC-1: 表格展示**
**Given** Source API 已就绪（Story 6.1 完成）
**When** 运营人员访问消息源页面 `/sources`
**Then** 页面展示 Ant Design Table 表格，列包含：源名称、类型（discovery/content/trigger 等标签）、URL、状态（启用/禁用标签）、最近抓取时间、成功率（百分比 + 进度条）、成功次数、失败次数

**AC-2: 只读表格**
**Given** 表格已展示消息源数据
**When** 查看表格交互
**Then** 表格为只读，不支持编辑操作（消息源通过代码管理），无操作列、无行选择

**AC-3: 成功率低警告**
**Given** 表格已展示消息源数据
**When** 某源的成功率低于 80%
**Then** 该行高亮警告色（使用 Ant Design Table 的 rowClassName），成功率列显示警告色文字

**AC-4: 最近抓取时间警告**
**Given** 表格已展示消息源数据
**When** 某源的 last_success_at 超过 24 小时前或为 null
**Then** 最近抓取时间列显示警告标识（橙色文字或警告图标）

**AC-5: 类型标签彩色 Tag**
**Given** 表格已展示消息源数据
**When** 查看类型列
**Then** 使用 Ant Design Tag 组件，不同 source_type 对应不同颜色

**AC-6: 状态标签**
**Given** 表格已展示消息源数据
**When** 查看状态列
**Then** enabled=true 显示绿色"启用"Tag，enabled=false 显示灰色"禁用"Tag

**AC-7: 成功率进度条**
**Given** 表格已展示消息源数据
**When** 查看成功率列
**Then** 显示百分比数值 + Ant Design Progress 迷你进度条，success_rate 为 null 时显示"无数据"

**AC-8: TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/source.ts`
**Then** 定义 SourceListItem、SourceListResponse 类型，字段名与后端 snake_case 一致

**AC-9: Pinia Store 管理**
**Given** 前端需要管理消息源列表数据
**When** 查看 `web/src/stores/sources.ts`
**Then** 定义 `useSourcesStore`，包含 loading/error 状态管理、消息源列表数据、loadSources action

**AC-10: 前端 API 调用层**
**Given** 前端需要调用 Sources API
**When** 查看 `web/src/api/sources.ts`
**Then** 封装 `fetchSources()` 函数

**AC-11: 页面加载初始化**
**Given** 运营人员首次进入消息源页面
**When** 页面 mounted
**Then** 自动调用 `GET /api/v1/sources` 获取数据

## Tasks / Subtasks

### Task 1: 创建 Source TypeScript 类型定义 [AC-8] [x]

1.1. 创建 `web/src/types/source.ts`：
  ```typescript
  export interface SourceListItem {
    id: number
    name: string
    source_type: string  // "discovery" | "content" | "trigger" | "community" | "deep"
    url: string
    enabled: boolean
    success_count: number
    fail_count: number
    last_success_at: string | null
    success_rate: float | null  // 0.0 ~ 1.0, null if no attempts
  }

  export interface SourceListResponse {
    data: SourceListItem[]
  }
  ```
  - 字段名与后端 `src/schemas/source.py` 的 SourceListItem 完全对应（snake_case）
  - success_rate 为 number | null（后端返回 float | None）

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 创建 Sources API 调用函数 [AC-10] [x]

2.1. 创建 `web/src/api/sources.ts`：
  ```typescript
  import apiClient from './client'
  import type { SourceListResponse } from '@/types/source'

  export async function fetchSources(): Promise<SourceListResponse> {
    const response = await apiClient.get<SourceListResponse>('/sources')
    return response.data
  }
  ```
  - 遵循 `web/src/api/dashboard.ts` 的模式：import apiClient、返回 response.data
  - 无参数（消息源列表无筛选/分页）
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Pinia Sources Store [AC-9, AC-11] [x]

3.1. 创建 `web/src/stores/sources.ts`：
  ```typescript
  import { ref } from 'vue'
  import { defineStore } from 'pinia'
  import type { SourceListItem } from '@/types/source'
  import { fetchSources } from '@/api/sources'

  export const useSourcesStore = defineStore('sources', () => {
    const sources = ref<SourceListItem[]>([])
    const loading = ref(false)
    const error = ref<string | null>(null)

    async function loadSources() {
      loading.value = true
      error.value = null
      try {
        const response = await fetchSources()
        sources.value = response.data
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to load sources'
      } finally {
        loading.value = false
      }
    }

    return { sources, loading, error, loadSources }
  })
  ```

**关键设计要点：**
- 遵循 `useDashboardStore` 的 loading/error 模式
- 无筛选/分页逻辑（消息源数量有限，一次性加载全部）
- `catch (e: unknown)` + `e instanceof Error` 模式

**验证：** TypeScript 编译无报错

### Task 4: 实现 SourcesView 页面 [AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-11] [x]

4.1. 替换 `web/src/views/SourcesView.vue` 占位内容为完整实现：

**页面结构：**
- 页面标题"消息源"
- 错误提示（a-alert）
- 主体表格（a-table，只读）

**表格列定义：**
```typescript
const columns = [
  { title: '源名称', dataIndex: 'name', width: 160 },
  { title: '类型', dataIndex: 'source_type', width: 100 },
  { title: 'URL', dataIndex: 'url', ellipsis: true },
  { title: '状态', dataIndex: 'enabled', width: 80 },
  { title: '最近抓取', dataIndex: 'last_success_at', width: 160 },
  { title: '成功率', dataIndex: 'success_rate', width: 160 },
  { title: '成功次数', dataIndex: 'success_count', width: 90 },
  { title: '失败次数', dataIndex: 'fail_count', width: 90 },
]
```

**列渲染实现（通过 #bodyCell slot）：**

- **source_type 列：** 使用 Tag 组件，颜色映射：
  - discovery → blue
  - content → green
  - trigger → orange
  - community → purple
  - deep → cyan

- **enabled 列：** enabled=true 显示绿色"启用"Tag，false 显示灰色"禁用"Tag

- **last_success_at 列：**
  - 有值且在 24 小时内：正常显示格式化时间
  - 有值但超过 24 小时：橙色文字 + WarningOutlined 图标
  - null：橙色文字显示"从未成功"

- **success_rate 列：**
  - success_rate 不为 null：显示百分比文字 + a-progress（type="line"，size="small"，showInfo=false）
  - success_rate < 0.8：进度条 strokeColor 用警告色（#EA580C），文字橙色
  - success_rate >= 0.8：进度条默认色
  - success_rate 为 null：显示灰色"无数据"

**行样式（rowClassName）：**
```typescript
function rowClassName(record: SourceListItem): string {
  if (record.success_rate !== null && record.success_rate < 0.8) {
    return 'row-warning'
  }
  return ''
}
```

**样式定义：**
```css
<style scoped>
:deep(.row-warning) {
  background-color: #FFF7ED !important;
}
:deep(.row-warning:hover > td) {
  background-color: #FFEDD5 !important;
}
</style>
```

**页面完整 script：**
```typescript
<script setup lang="ts">
import { onMounted } from 'vue'
import { WarningOutlined } from '@ant-design/icons-vue'
import { useSourcesStore } from '@/stores/sources'
import type { SourceListItem } from '@/types/source'

const sourcesStore = useSourcesStore()

// Table columns definition
const columns = [
  { title: '源名称', dataIndex: 'name', width: 160 },
  { title: '类型', dataIndex: 'source_type', width: 100 },
  { title: 'URL', dataIndex: 'url', ellipsis: true },
  { title: '状态', dataIndex: 'enabled', width: 80 },
  { title: '最近抓取', dataIndex: 'last_success_at', width: 160 },
  { title: '成功率', dataIndex: 'success_rate', width: 160 },
  { title: '成功次数', dataIndex: 'success_count', width: 90 },
  { title: '失败次数', dataIndex: 'fail_count', width: 90 },
]

// Source type tag color mapping
function sourceTypeColor(sourceType: string): string {
  const map: Record<string, string> = {
    discovery: 'blue',
    content: 'green',
    trigger: 'orange',
    community: 'purple',
    deep: 'cyan',
  }
  return map[sourceType] || 'default'
}

// Check if last_success_at is stale (> 24h or null)
function isStale(lastSuccessAt: string | null): boolean {
  if (!lastSuccessAt) return true
  const now = Date.now()
  const last = new Date(lastSuccessAt).getTime()
  return now - last > 24 * 60 * 60 * 1000
}

// Format datetime for display
function formatTime(isoString: string): string {
  return new Date(isoString).toLocaleString('zh-CN')
}

// Format success rate as percentage string
function formatRate(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`
}

// Row class for warning highlight
function rowClassName(record: SourceListItem): string {
  if (record.success_rate !== null && record.success_rate < 0.8) {
    return 'row-warning'
  }
  return ''
}

onMounted(() => {
  sourcesStore.loadSources()
})
</script>
```

**页面完整模板：**
```vue
<template>
  <div>
    <a-typography-title :level="3">消息源</a-typography-title>

    <!-- Error alert -->
    <a-alert
      v-if="sourcesStore.error"
      type="error"
      :message="sourcesStore.error"
      show-icon
      style="margin-bottom: 16px"
    >
      <template #action>
        <a-button size="small" @click="sourcesStore.loadSources()">重试</a-button>
      </template>
    </a-alert>

    <!-- Main table -->
    <a-table
      :columns="columns"
      :data-source="sourcesStore.sources"
      :loading="sourcesStore.loading"
      :pagination="false"
      :row-class-name="rowClassName"
      row-key="id"
      size="small"
    >
      <template #bodyCell="{ column, record }">
        <!-- Source type column -->
        <template v-if="column.dataIndex === 'source_type'">
          <a-tag :color="sourceTypeColor(record.source_type)">
            {{ record.source_type }}
          </a-tag>
        </template>

        <!-- URL column -->
        <template v-else-if="column.dataIndex === 'url'">
          <a :href="record.url" target="_blank" rel="noopener noreferrer">
            {{ record.url }}
          </a>
        </template>

        <!-- Enabled column -->
        <template v-else-if="column.dataIndex === 'enabled'">
          <a-tag :color="record.enabled ? 'success' : 'default'">
            {{ record.enabled ? '启用' : '禁用' }}
          </a-tag>
        </template>

        <!-- Last success at column -->
        <template v-else-if="column.dataIndex === 'last_success_at'">
          <template v-if="record.last_success_at">
            <span :style="{ color: isStale(record.last_success_at) ? '#EA580C' : undefined }">
              <WarningOutlined v-if="isStale(record.last_success_at)" style="margin-right: 4px" />
              {{ formatTime(record.last_success_at) }}
            </span>
          </template>
          <span v-else style="color: #EA580C">
            <WarningOutlined style="margin-right: 4px" />
            从未成功
          </span>
        </template>

        <!-- Success rate column -->
        <template v-else-if="column.dataIndex === 'success_rate'">
          <template v-if="record.success_rate !== null">
            <div style="display: flex; align-items: center; gap: 8px">
              <span
                :style="{ color: record.success_rate < 0.8 ? '#EA580C' : undefined, minWidth: '48px' }"
              >
                {{ formatRate(record.success_rate) }}
              </span>
              <a-progress
                :percent="record.success_rate * 100"
                :show-info="false"
                size="small"
                :stroke-color="record.success_rate < 0.8 ? '#EA580C' : undefined"
                style="flex: 1; margin: 0"
              />
            </div>
          </template>
          <a-typography-text v-else type="secondary">无数据</a-typography-text>
        </template>
      </template>
    </a-table>
  </div>
</template>
```

**关键设计要点：**
- `pagination: false`，消息源数量有限，不分页
- 只读表格，无 rowSelection、无操作列
- rowClassName 条件高亮低成功率行
- URL 列可点击打开新标签页
- 使用 WarningOutlined 图标标识异常状态

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 5: 端到端验证 [x]

5.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

5.2. 浏览器访问 `http://localhost:5173/sources`，验证：
  - 页面显示"消息源"标题
  - 表格显示消息源数据（或空数据时显示空状态）
  - 类型列显示彩色 Tag
  - 状态列显示启用/禁用 Tag
  - 成功率列显示百分比 + 进度条
  - 成功率低于 80% 的行显示警告底色
  - 成功率低于 80% 的进度条显示橙色
  - 最近抓取时间超过 24 小时的显示橙色 + 警告图标
  - 无编辑操作（只读）
  - URL 可点击打开新标签页

5.3. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

5.4. 验证前端构建：
  - `cd web && npm run build` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 6.1 提供的 Sources API
2. **前端 API 层隔离：** 通过 `web/src/api/sources.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useDashboardStore` 的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，仅用 rowClassName + scoped style 实现行高亮
6. **代码注释使用英文**
7. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`
8. **只读表格：** 消息源通过代码/配置管理，Web 端只展示，无编辑、无行选择

### 已有后端 API 接口（Story 6.1 已实现）

| 端点 | 方法 | 说明 | 响应类型 |
|------|------|------|---------|
| `/api/v1/sources` | GET | 消息源列表（无分页，返回全部） | `SourceListResponse { data: [...] }` |

**SourceListItem 字段（后端 `src/schemas/source.py`）：**
- `id` (int) — 主键
- `name` (string) — 消息源名称
- `source_type` (string) — 源类型：discovery / content / trigger / community / deep
- `url` (string) — 消息源 URL
- `enabled` (boolean) — 是否启用
- `success_count` (int) — 成功抓取次数
- `fail_count` (int) — 失败抓取次数
- `last_success_at` (datetime | null) — 最近成功抓取时间
- `success_rate` (float | null) — 成功率，0.0~1.0，总数为 0 时返回 null

### 前端代码模式参照（已建立的模式）

**API 调用层模式：** `web/src/api/dashboard.ts`
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/dashboard.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T[]>([])` 数据、`ref(false)` loading、`ref<string | null>(null)` error
- `catch (e: unknown)` + `e instanceof Error ? e.message : 'fallback'`
- 返回所有 ref 和 function

**TypeScript 类型模式：** `web/src/types/dashboard.ts`
- export interface，字段名 snake_case
- 日期时间字段用 `string | null`

**页面组件模式：** `web/src/views/DashboardView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `a-spin :spinning` 或直接 table loading
- `a-alert v-if error` 错误展示 + 重试按钮

**表格列渲染模式：** `web/src/views/TopicsView.vue`
- 列定义为 const 数组
- 通过 `#bodyCell` slot 统一渲染
- Tag 组件用于分类/状态标签

**组件库使用：** Ant Design Vue 4.x
- Table, Tag, Progress, Button, Spin, Alert, Typography
- ConfigProvider 已启用 `compactAlgorithm` 紧凑模式 + `colorPrimary: '#0D9488'` Teal 主色

### 源类型标签颜色映射

| source_type | Tag color | 说明 |
|-------------|-----------|------|
| discovery | blue | 发现型源 |
| content | green | 内容型源 |
| trigger | orange | 触发型源 |
| community | purple | 社区型源 |
| deep | cyan | 深度型源 |

### 警告阈值

| 指标 | 阈值 | 表现 |
|------|------|------|
| 成功率 | < 80% (0.8) | 行高亮警告底色 + 成功率文字橙色 + 进度条橙色 |
| 最近抓取时间 | > 24 小时前或 null | 橙色文字 + WarningOutlined 图标 |

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Table, Tag, Progress, Button, Alert, Typography）
- @ant-design/icons-vue（WarningOutlined）
- axios（通过 apiClient 封装）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证各列渲染、警告高亮、Tag 颜色、进度条展示

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── source.ts                    # 新增：Source TypeScript 类型
├── api/
│   └── sources.ts                   # 新增：Sources API 调用函数
├── stores/
│   └── sources.ts                   # 新增：useSourcesStore（列表数据管理）
├── views/
│   └── SourcesView.vue              # 修改：从占位页面替换为完整实现
```

不修改后端文件。不修改其他前端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 6 > Story 6.2
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 3（消息源页面只读列表）
- Story 6.1：`_bmad-output/implementation-artifacts/6-1-source-service-and-api.md` — Sources API 接口定义、schema 定义
- Story 3.2：`_bmad-output/implementation-artifacts/3-2-candidate-topics-list-page.md` — 前端表格页面模式参照（TypeScript 类型、API 层、Pinia store、Table 列渲染）
- 现有代码参考：
  - `src/api/routers/sources.py` — 后端 Sources API 实现
  - `src/schemas/source.py` — 后端 Pydantic schema 定义（SourceListItem 类型对照）
  - `src/services/source_service.py` — 后端 Source Service（list_sources 返回结构）
  - `src/db/models/source.py` — Source ORM 模型（SourceType 枚举值参照）
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/api/dashboard.ts` — API 调用函数模式
  - `web/src/stores/dashboard.ts` — Pinia store 模式
  - `web/src/types/dashboard.ts` — TypeScript 类型模式
  - `web/src/views/DashboardView.vue` — 页面组件模式
  - `web/src/views/TopicsView.vue` — 表格页面模式参照（列渲染、Tag、rowClassName）
  - `web/src/router/index.ts` — 路由已有 `/sources` 路由指向 SourcesView
