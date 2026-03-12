# Story 6.4: 成本报告页面

Status: done

## Story

As a 运营人员，
I want 查看指定时间段的 LLM 成本汇总和按维度分组明细，
So that 了解 AI 加工的真实成本并优化成本结构。

## Acceptance Criteria

**AC-1: 时间范围选择器**
**Given** 运营人员访问成本报告页面 `/costs`
**When** 查看页面顶部
**Then** 显示 Ant Design RangePicker 日期范围选择器，默认选中本月（月初至今天）

**AC-2: 汇总卡片行**
**Given** 页面加载完成（或用户更改时间范围后）
**When** 查看选择器下方区域
**Then** 显示三个汇总卡片：总成本（美元，保留 4 位小数）、总调用次数、总 token 用量（prompt + completion），使用 Ant Design Statistic 组件

**AC-3: 分组视图切换**
**Given** 汇总卡片下方的主体区域
**When** 查看分组切换控件
**Then** 提供两个选项（Radio.Group）：按环节分组、按提供商分组，默认选中"按环节分组"

**AC-4: 按环节分组表格**
**Given** 选中"按环节分组"视图
**When** 查看表格
**Then** 表格列包含：环节名称（中文映射）、调用次数、Prompt Tokens、Completion Tokens、Total Tokens、成本（美元）、成本占比（%），数据按成本降序排列

**AC-5: 按提供商分组表格**
**Given** 选中"按提供商分组"视图
**When** 查看表格
**Then** 表格列包含：提供商名称、调用次数、Prompt Tokens、Completion Tokens、Total Tokens、成本（美元）、成本占比（%），数据按成本降序排列

**AC-6: 切换时间范围触发刷新**
**Given** 运营人员更改日期范围
**When** RangePicker onChange 触发
**Then** 自动重新请求 `GET /api/v1/costs/report` 并刷新汇总卡片和分组表格

**AC-7: 切换分组维度触发刷新**
**Given** 运营人员点击另一个分组选项
**When** Radio.Group onChange 触发
**Then** 自动重新请求 `GET /api/v1/costs/report?group_by=...` 并刷新分组表格

**AC-8: TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/cost.ts`
**Then** 定义 CostGroupItem、CostReport 类型，字段名与后端 snake_case 一致

**AC-9: Pinia Store 管理**
**Given** 前端需要管理成本报告数据
**When** 查看 `web/src/stores/costs.ts`
**Then** 定义 `useCostsStore`，包含 loading/error 状态管理、报告数据、日期范围、分组维度、loadReport action

**AC-10: 前端 API 调用层**
**Given** 前端需要调用 Costs API
**When** 查看 `web/src/api/costs.ts`
**Then** 封装 `fetchCostReport(params)` 函数

**AC-11: 页面加载初始化**
**Given** 运营人员首次进入成本报告页面
**When** 页面 mounted
**Then** 自动调用 `GET /api/v1/costs/report?group_by=call_type`（默认本月 + 按环节分组）获取数据

**AC-12: 空数据展示**
**Given** 所选时间范围内无 LLM 调用记录
**When** 查看页面
**Then** 汇总卡片显示 0 值，表格显示空状态提示

## Tasks / Subtasks

### Task 1: 创建 Cost TypeScript 类型定义 [AC-8] [done]

1.1. 创建 `web/src/types/cost.ts`：
  ```typescript
  export interface CostGroupItem {
    name: string
    calls: number
    prompt_tokens: number
    completion_tokens: number
    total_tokens: number
    total_cost: number
    cost_percentage: number
  }

  export interface CostReport {
    date_from: string
    date_to: string
    total_calls: number
    total_prompt_tokens: number
    total_completion_tokens: number
    total_cost: number
    group_by: string | null
    groups: CostGroupItem[]
  }
  ```
  - 字段名与后端 `src/schemas/cost.py` 的 CostReport / CostGroupItem 完全对应（snake_case）
  - 日期时间字段用 `string`（后端返回 ISO 8601）

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 创建 Costs API 调用函数 [AC-10] [done]

2.1. 创建 `web/src/api/costs.ts`：
  ```typescript
  import apiClient from './client'
  import type { CostReport } from '@/types/cost'

  export interface FetchCostReportParams {
    date_from?: string  // ISO 8601
    date_to?: string    // ISO 8601
    group_by?: string   // "call_type" | "provider"
  }

  export async function fetchCostReport(params: FetchCostReportParams = {}): Promise<CostReport> {
    const response = await apiClient.get<CostReport>('/costs/report', { params })
    return response.data
  }
  ```
  - 遵循 `web/src/api/dashboard.ts` 模式：import apiClient、返回 response.data
  - params 传 query string 参数（date_from、date_to、group_by）
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Pinia Costs Store [AC-9, AC-11] [done]

3.1. 创建 `web/src/stores/costs.ts`：
  ```typescript
  import { ref } from 'vue'
  import { defineStore } from 'pinia'
  import type { CostReport } from '@/types/cost'
  import { fetchCostReport } from '@/api/costs'

  export const useCostsStore = defineStore('costs', () => {
    const report = ref<CostReport | null>(null)
    const loading = ref(false)
    const error = ref<string | null>(null)
    const groupBy = ref<string>('call_type')
    const dateRange = ref<[string, string] | null>(null) // [date_from, date_to] ISO strings

    async function loadReport() {
      loading.value = true
      error.value = null
      try {
        const params: Record<string, string> = { group_by: groupBy.value }
        if (dateRange.value) {
          params.date_from = dateRange.value[0]
          params.date_to = dateRange.value[1]
        }
        report.value = await fetchCostReport(params)
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to load cost report'
      } finally {
        loading.value = false
      }
    }

    function setGroupBy(value: string) {
      groupBy.value = value
      loadReport()
    }

    function setDateRange(range: [string, string] | null) {
      dateRange.value = range
      loadReport()
    }

    return { report, loading, error, groupBy, dateRange, loadReport, setGroupBy, setDateRange }
  })
  ```

**关键设计要点：**
- 遵循 `useDashboardStore` 的 loading/error 模式
- `groupBy` 和 `dateRange` 作为响应式状态管理
- `setGroupBy` / `setDateRange` 修改状态后自动触发 `loadReport()`
- `catch (e: unknown)` + `e instanceof Error` 模式

**验证：** TypeScript 编译无报错

### Task 4: 实现 CostsView 页面 [AC-1 ~ AC-7, AC-11, AC-12] [done]

4.1. 替换 `web/src/views/CostsView.vue` 占位内容为完整实现：

**页面结构：**
- 页面标题"成本报告"
- 操作栏：左侧 RangePicker + 右侧 Radio.Group 分组切换
- 错误提示（a-alert）
- 汇总卡片行（三个 Statistic）
- 分组数据表格

**环节名称中文映射：**
```typescript
const callTypeLabels: Record<string, string> = {
  cluster: '聚类',
  summarize: '摘要',
  translate: '翻译',
  seo_title: 'SEO 标题',
  density_check: '浓度检测',
  classify: '分类',
  score: '评分',
}
```

**汇总卡片：**
- 使用 `a-row` + `a-col :span="8"` 三等分
- 每个 `a-card` 内嵌 `a-statistic`：
  - 总成本：`title="总成本 (USD)"`，`:value="report.total_cost"`，`:precision="4"`
  - 总调用次数：`title="总调用次数"`，`:value="report.total_calls"`
  - 总 Token：`title="总 Token"`，`:value="report.total_prompt_tokens + report.total_completion_tokens"`

**分组表格列定义（按环节分组）：**
```typescript
const callTypeColumns = [
  { title: '环节', dataIndex: 'name', width: 120 },
  { title: '调用次数', dataIndex: 'calls', width: 100, align: 'right' },
  { title: 'Prompt Tokens', dataIndex: 'prompt_tokens', width: 140, align: 'right' },
  { title: 'Completion Tokens', dataIndex: 'completion_tokens', width: 160, align: 'right' },
  { title: 'Total Tokens', dataIndex: 'total_tokens', width: 130, align: 'right' },
  { title: '成本 (USD)', dataIndex: 'total_cost', width: 120, align: 'right' },
  { title: '占比', dataIndex: 'cost_percentage', width: 80, align: 'right' },
]
```

**分组表格列定义（按提供商分组）：**
```typescript
const providerColumns = [
  { title: '提供商', dataIndex: 'name', width: 120 },
  { title: '调用次数', dataIndex: 'calls', width: 100, align: 'right' },
  { title: 'Prompt Tokens', dataIndex: 'prompt_tokens', width: 140, align: 'right' },
  { title: 'Completion Tokens', dataIndex: 'completion_tokens', width: 160, align: 'right' },
  { title: 'Total Tokens', dataIndex: 'total_tokens', width: 130, align: 'right' },
  { title: '成本 (USD)', dataIndex: 'total_cost', width: 120, align: 'right' },
  { title: '占比', dataIndex: 'cost_percentage', width: 80, align: 'right' },
]
```

**列渲染实现（通过 #bodyCell slot）：**

- **name 列（按环节分组时）：** 通过 `callTypeLabels` 映射中文名，未知值 fallback 显示原始值
- **name 列（按提供商分组时）：** 直接显示原始值
- **calls / prompt_tokens / completion_tokens / total_tokens 列：** 使用 `toLocaleString()` 千分位格式化
- **total_cost 列：** 保留 4 位小数，`value.toFixed(4)`
- **cost_percentage 列：** 显示为 `XX.X%` 格式

**RangePicker 配置：**
- 使用 `a-range-picker`
- 默认值：本月月初至今天
- onChange 回调：将选中的 dayjs 值转为 ISO 字符串，调用 `costsStore.setDateRange()`

**Radio.Group 配置：**
- 两个 Radio.Button：`按环节分组`（value="call_type"）、`按提供商分组`（value="provider"）
- 默认选中 "call_type"
- onChange 回调：调用 `costsStore.setGroupBy(value)`

**页面完整 script：**
```typescript
<script setup lang="ts">
import { onMounted, computed } from 'vue'
import dayjs from 'dayjs'
import type { Dayjs } from 'dayjs'
import { useCostsStore } from '@/stores/costs'

const costsStore = useCostsStore()

// Call type Chinese label mapping
const callTypeLabels: Record<string, string> = {
  cluster: '聚类',
  summarize: '摘要',
  translate: '翻译',
  seo_title: 'SEO 标题',
  density_check: '浓度检测',
  classify: '分类',
  score: '评分',
}

// Default date range: first day of current month to today
const defaultRange: [Dayjs, Dayjs] = [dayjs().startOf('month'), dayjs()]
const pickerValue = computed(() => {
  if (costsStore.dateRange) {
    return [dayjs(costsStore.dateRange[0]), dayjs(costsStore.dateRange[1])] as [Dayjs, Dayjs]
  }
  return defaultRange
})

// Table columns for call_type grouping
const callTypeColumns = [
  { title: '环节', dataIndex: 'name', width: 120 },
  { title: '调用次数', dataIndex: 'calls', width: 100, align: 'right' as const },
  { title: 'Prompt Tokens', dataIndex: 'prompt_tokens', width: 140, align: 'right' as const },
  { title: 'Completion Tokens', dataIndex: 'completion_tokens', width: 160, align: 'right' as const },
  { title: 'Total Tokens', dataIndex: 'total_tokens', width: 130, align: 'right' as const },
  { title: '成本 (USD)', dataIndex: 'total_cost', width: 120, align: 'right' as const },
  { title: '占比', dataIndex: 'cost_percentage', width: 80, align: 'right' as const },
]

// Table columns for provider grouping
const providerColumns = [
  { title: '提供商', dataIndex: 'name', width: 120 },
  { title: '调用次数', dataIndex: 'calls', width: 100, align: 'right' as const },
  { title: 'Prompt Tokens', dataIndex: 'prompt_tokens', width: 140, align: 'right' as const },
  { title: 'Completion Tokens', dataIndex: 'completion_tokens', width: 160, align: 'right' as const },
  { title: 'Total Tokens', dataIndex: 'total_tokens', width: 130, align: 'right' as const },
  { title: '成本 (USD)', dataIndex: 'total_cost', width: 120, align: 'right' as const },
  { title: '占比', dataIndex: 'cost_percentage', width: 80, align: 'right' as const },
]

// Active columns based on groupBy selection
const activeColumns = computed(() =>
  costsStore.groupBy === 'call_type' ? callTypeColumns : providerColumns
)

// Format call_type name to Chinese
function formatGroupName(name: string): string {
  if (costsStore.groupBy === 'call_type') {
    return callTypeLabels[name] || name
  }
  return name
}

// Format number with thousand separators
function formatNumber(value: number): string {
  return value.toLocaleString()
}

// Format cost with 4 decimal places
function formatCost(value: number): string {
  return value.toFixed(4)
}

// Format percentage
function formatPercentage(value: number): string {
  return `${value.toFixed(1)}%`
}

// Handle date range change
function onDateRangeChange(dates: [Dayjs, Dayjs] | null) {
  if (dates) {
    costsStore.setDateRange([
      dates[0].startOf('day').toISOString(),
      dates[1].endOf('day').toISOString(),
    ])
  } else {
    costsStore.setDateRange(null)
  }
}

// Handle group by change
function onGroupByChange(e: { target: { value: string } }) {
  costsStore.setGroupBy(e.target.value)
}

onMounted(() => {
  costsStore.loadReport()
})
</script>
```

**页面完整模板：**
```vue
<template>
  <div>
    <a-typography-title :level="3">成本报告</a-typography-title>

    <!-- Controls bar: date range + group by toggle -->
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px">
      <a-range-picker
        :value="pickerValue"
        @change="onDateRangeChange"
      />
      <a-radio-group :value="costsStore.groupBy" @change="onGroupByChange">
        <a-radio-button value="call_type">按环节分组</a-radio-button>
        <a-radio-button value="provider">按提供商分组</a-radio-button>
      </a-radio-group>
    </div>

    <!-- Error alert -->
    <a-alert
      v-if="costsStore.error"
      type="error"
      :message="costsStore.error"
      show-icon
      style="margin-bottom: 16px"
    >
      <template #action>
        <a-button size="small" @click="costsStore.loadReport()">重试</a-button>
      </template>
    </a-alert>

    <!-- Summary cards -->
    <a-row :gutter="16" style="margin-bottom: 16px">
      <a-col :span="8">
        <a-card>
          <a-statistic
            title="总成本 (USD)"
            :value="costsStore.report?.total_cost ?? 0"
            :precision="4"
            :loading="costsStore.loading"
          />
        </a-card>
      </a-col>
      <a-col :span="8">
        <a-card>
          <a-statistic
            title="总调用次数"
            :value="costsStore.report?.total_calls ?? 0"
            :loading="costsStore.loading"
          />
        </a-card>
      </a-col>
      <a-col :span="8">
        <a-card>
          <a-statistic
            title="总 Token"
            :value="(costsStore.report?.total_prompt_tokens ?? 0) + (costsStore.report?.total_completion_tokens ?? 0)"
            :loading="costsStore.loading"
          />
        </a-card>
      </a-col>
    </a-row>

    <!-- Group breakdown table -->
    <a-table
      :columns="activeColumns"
      :data-source="costsStore.report?.groups ?? []"
      :loading="costsStore.loading"
      :pagination="false"
      row-key="name"
      size="small"
    >
      <template #bodyCell="{ column, record }">
        <template v-if="column.dataIndex === 'name'">
          {{ formatGroupName(record.name) }}
        </template>
        <template v-else-if="column.dataIndex === 'calls'">
          {{ formatNumber(record.calls) }}
        </template>
        <template v-else-if="column.dataIndex === 'prompt_tokens'">
          {{ formatNumber(record.prompt_tokens) }}
        </template>
        <template v-else-if="column.dataIndex === 'completion_tokens'">
          {{ formatNumber(record.completion_tokens) }}
        </template>
        <template v-else-if="column.dataIndex === 'total_tokens'">
          {{ formatNumber(record.total_tokens) }}
        </template>
        <template v-else-if="column.dataIndex === 'total_cost'">
          {{ formatCost(record.total_cost) }}
        </template>
        <template v-else-if="column.dataIndex === 'cost_percentage'">
          {{ formatPercentage(record.cost_percentage) }}
        </template>
      </template>
    </a-table>
  </div>
</template>
```

**关键设计要点：**
- `pagination: false`，分组条目数量有限，不分页
- 只读表格，无操作列、无行选择
- 环节名称通过 `callTypeLabels` 映射中文
- 数值列右对齐，千分位格式化
- 成本列保留 4 位小数（LLM 单次调用成本通常很小）
- 日期选择器与分组切换在同一操作栏，左右分布
- `dayjs` 用于日期处理（Ant Design Vue RangePicker 默认使用 dayjs）

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 5: 端到端验证 [pending-manual]

5.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

5.2. 浏览器访问 `http://localhost:5173/costs`，验证：
  - 页面显示"成本报告"标题
  - 日期范围选择器显示本月范围
  - 汇总卡片显示总成本、总调用次数、总 Token（无数据时显示 0）
  - 默认显示按环节分组表格
  - 环节名称显示中文
  - 切换到"按提供商分组"后表格刷新
  - 修改日期范围后数据刷新
  - 数值列右对齐，千分位格式化
  - 成本列保留 4 位小数
  - 占比列显示百分比

5.3. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

5.4. 验证前端构建：
  - `cd web && npm run build` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 6.3 提供的 Costs API
2. **前端 API 层隔离：** 通过 `web/src/api/costs.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useDashboardStore` 的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，Statistic / Table / RangePicker / Radio.Group 直接使用
6. **代码注释使用英文**
7. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`
8. **纯数据表格：** 不做图表，成本数据用表格展示

### 已有后端 API 接口（Story 6.3 已实现）

| 端点 | 方法 | 说明 | 响应类型 |
|------|------|------|---------|
| `/api/v1/costs/report` | GET | 成本报告（汇总 + 可选分组） | `CostReport` |

**Query 参数：**
- `date_from` (datetime, optional) — 开始日期（含），ISO 8601，默认本月月初
- `date_to` (datetime, optional) — 结束日期（不含），ISO 8601，默认当前时间
- `group_by` (string, optional) — 分组维度：`call_type` 或 `provider`，不传则无分组

**CostReport 响应字段（后端 `src/schemas/cost.py`）：**
- `date_from` (datetime) — 查询起始时间
- `date_to` (datetime) — 查询结束时间
- `total_calls` (int) — 总调用次数
- `total_prompt_tokens` (int) — 总 prompt token 数
- `total_completion_tokens` (int) — 总 completion token 数
- `total_cost` (float) — 总成本（美元）
- `group_by` (string | null) — 分组维度
- `groups` (list[CostGroupItem]) — 分组明细列表

**CostGroupItem 字段：**
- `name` (string) — 分组名称（call_type 值或 provider 名）
- `calls` (int) — 调用次数
- `prompt_tokens` (int) — prompt token 数
- `completion_tokens` (int) — completion token 数
- `total_tokens` (int) — 总 token 数
- `total_cost` (float) — 成本（美元）
- `cost_percentage` (float) — 成本占比百分比（如 45.3）

### 环节名称中文映射

| call_type 值 | 中文名 |
|-------------|--------|
| cluster | 聚类 |
| summarize | 摘要 |
| translate | 翻译 |
| seo_title | SEO 标题 |
| density_check | 浓度检测 |
| classify | 分类 |
| score | 评分 |

注意：如果后端返回的 call_type 不在映射表中，直接显示原始值（fallback）。

### 前端代码模式参照（已建立的模式）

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
- 日期时间字段用 `string`

**页面组件模式：** `web/src/views/SourcesView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `a-alert v-if error` 错误展示 + 重试按钮
- `a-table` 列渲染通过 `#bodyCell` slot

**组件库使用：** Ant Design Vue 4.x
- Table, Card, Statistic, RangePicker, Radio, Button, Alert, Typography, Row, Col
- ConfigProvider 已启用 `compactAlgorithm` 紧凑模式 + `colorPrimary: '#0D9488'` Teal 主色
- RangePicker 使用 dayjs（Ant Design Vue 4 默认日期库）

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Table, Card, Statistic, RangePicker, Radio, Button, Alert, Typography, Row, Col）
- dayjs（Ant Design Vue 4 默认日期库，无需额外安装）
- axios（通过 apiClient 封装）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证：日期选择器、汇总卡片、分组切换、表格展示、数值格式化

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── cost.ts                      # 新增：Cost TypeScript 类型
├── api/
│   └── costs.ts                     # 新增：Costs API 调用函数
├── stores/
│   └── costs.ts                     # 新增：useCostsStore（报告数据管理）
├── views/
│   └── CostsView.vue                # 修改：从占位页面替换为完整实现
```

不修改后端文件。不修改其他前端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 6 > Story 6.4
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 4（成本报告页）
- Story 6.3：`_bmad-output/implementation-artifacts/6-3-cost-service-and-api.md` — Costs API 接口定义、schema 定义
- Story 6.2：`_bmad-output/implementation-artifacts/6-2-source-monitoring-page.md` — 前端只读表格页面模式参照（TypeScript 类型、API 层、Pinia store、Table 列渲染）
- 现有代码参考：
  - `src/api/routers/costs.py` — 后端 Costs API 实现（GET /api/v1/costs/report）
  - `src/schemas/cost.py` — 后端 Pydantic schema 定义（CostReport、CostGroupItem 类型对照）
  - `src/services/cost_service.py` — 后端 Cost Service（get_cost_report 返回结构）
  - `src/db/models/llm_usage.py` — LLMUsage ORM 模型（call_type 值参照）
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/api/dashboard.ts` — API 调用函数模式
  - `web/src/stores/dashboard.ts` — Pinia store 模式
  - `web/src/types/dashboard.ts` — TypeScript 类型模式
  - `web/src/views/SourcesView.vue` — 表格页面模式参照（列渲染、#bodyCell slot）
  - `web/src/router/index.ts` — 路由已有 `/costs` 路由指向 CostsView
