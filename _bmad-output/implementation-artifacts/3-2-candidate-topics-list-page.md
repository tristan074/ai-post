# Story 3.2: 候选话题列表页

Status: done

## Story

As a 运营人员，
I want 在候选话题页浏览按评分排序的话题列表，按分类和状态筛选，展开查看详情，
So that 快速判断今天的候选质量并做出选题决策。

## Acceptance Criteria

**AC-1: 筛选栏展示**
**Given** Topic API 已就绪（Story 3.1 完成），数据库中有处理完成的话题数据
**When** 运营人员访问候选话题页面 `/topics`
**Then** 页面顶部显示筛选栏：分类筛选（全部/hot/warm）、状态筛选（全部/scored/classified/selected/processing/completed）、时间范围选择（日期范围）、排序切换（评分/时间）

**AC-2: 表格展示**
**Given** 候选话题页面已加载
**When** 查看主体表格
**Then** 使用 Ant Design Table 组件，列包含：勾选框（rowSelection）、话题标题、评分（数值）、分类（hot/warm 彩色标签）、来源数、状态标签、操作按钮

**AC-3: 默认排序与分页**
**Given** 表格加载数据
**When** 查看表格默认状态
**Then** 表格按 consensus_score 降序排列，支持翻页（后端分页），每页 20 条

**AC-4: 行展开详情面板**
**Given** 表格已展示话题数据
**When** 点击表格行展开
**Then** 使用 expandedRowRender 展示详情面板，包含：聚合来源列表（源名称、原文标题、URL 可点击）、评分信号明细（各维度得分）、中文摘要全文

**AC-5: 状态标签彩色 Tag**
**Given** 表格已展示话题数据
**When** 查看状态列
**Then** 使用 Ant Design Tag 组件，不同状态对应不同颜色：scored=blue、classified=cyan、selected=orange、processing=geekblue、completed=green

**AC-6: 分类标签彩色 Tag**
**Given** 表格已展示话题数据
**When** 查看分类列
**Then** hot 显示红色 Tag、warm 显示橙色 Tag、unknown 显示默认灰色 Tag

**AC-7: 筛选联动刷新**
**Given** 筛选栏已展示
**When** 运营人员切换分类筛选、状态筛选、时间范围或排序方式
**Then** 表格数据自动刷新（调用 API 重新请求），筛选条件通过 query params 传递给 `GET /api/v1/topics`

**AC-8: 行展开请求详情**
**Given** 用户点击展开某行
**When** 该行的详情数据尚未加载
**Then** 调用 `GET /api/v1/topics/{id}` 获取详情数据，展开区域显示加载态，加载完成后渲染详情内容

**AC-9: Pinia Store 管理**
**Given** 前端需要管理话题列表数据、筛选条件和分页状态
**When** 查看 `web/src/stores/topics.ts`
**Then** 定义 `useTopicsStore`，包含 loading/error 状态管理、话题列表数据、筛选条件（classification/status/date_from/date_to/sort_by/sort_order）、分页状态（page/page_size/total）、展开行的详情缓存、loadTopics/loadTopicDetail 等 action

**AC-10: 前端 API 调用层**
**Given** 前端需要调用 Topics API
**When** 查看 `web/src/api/topics.ts`
**Then** 封装 `fetchTopics(params)` 和 `fetchTopicDetail(id)` 函数

**AC-11: TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/topic.ts`
**Then** 定义 TopicListItem、TopicListResponse、TopicDetail、TopicRawContent 类型，字段名与后端 snake_case 一致

**AC-12: TopicExpandRow 展开行组件**
**Given** 展开行内容需要独立可复用组件
**When** 查看 `web/src/components/TopicExpandRow.vue`
**Then** 实现展开行组件，接收 TopicDetail 数据 props，渲染聚合来源列表、评分信号明细、中文摘要

**AC-13: 页面加载初始化**
**Given** 运营人员首次进入候选话题页面
**When** 页面 mounted
**Then** 自动调用 `GET /api/v1/topics` 获取默认排序的第一页数据

## Tasks / Subtasks

### Task 1: 创建 Topic TypeScript 类型定义 [AC-11] [x]

1.1. 创建 `web/src/types/topic.ts`：
  ```typescript
  export interface TopicRawContent {
    id: number
    source_name: string
    title: string
    url: string
    author: string | null
    published_at: string | null
  }

  export interface TopicListItem {
    id: number
    title: string
    consensus_score: number
    classification: string  // "hot" | "warm" | "unknown"
    source_count: number
    status: string  // "scored" | "classified" | "selected" | "processing" | "completed"
    created_at: string
  }

  export interface TopicListResponse {
    data: TopicListItem[]
    total: number
    page: number
    page_size: number
  }

  export interface TopicDetail {
    id: number
    consensus_score: number
    classification: string
    source_count: number
    status: string
    summary_zh: string | null
    heat_signals: Record<string, number>
    created_at: string
    updated_at: string
    raw_contents: TopicRawContent[]
  }

  export interface TopicFilters {
    classification: string | null
    status: string | null
    date_from: string | null
    date_to: string | null
    sort_by: string
    sort_order: string
    page: number
    page_size: number
  }
  ```
  - 字段名与后端 `src/schemas/topic.py` 完全对应（snake_case）
  - TopicFilters 是前端专用的筛选条件聚合类型

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 创建 Topics API 调用函数 [AC-10] [x]

2.1. 创建 `web/src/api/topics.ts`：
  ```typescript
  import apiClient from './client'
  import type { TopicListResponse, TopicDetail, TopicFilters } from '@/types/topic'

  export async function fetchTopics(filters: Partial<TopicFilters>): Promise<TopicListResponse> {
    const params: Record<string, string | number> = {}
    if (filters.page) params.page = filters.page
    if (filters.page_size) params.page_size = filters.page_size
    if (filters.classification) params.classification = filters.classification
    if (filters.status) params.status = filters.status
    if (filters.sort_by) params.sort_by = filters.sort_by
    if (filters.sort_order) params.sort_order = filters.sort_order
    if (filters.date_from) params.date_from = filters.date_from
    if (filters.date_to) params.date_to = filters.date_to

    const response = await apiClient.get<TopicListResponse>('/topics', { params })
    return response.data
  }

  export async function fetchTopicDetail(topicId: number): Promise<TopicDetail> {
    const response = await apiClient.get<TopicDetail>(`/topics/${topicId}`)
    return response.data
  }
  ```
  - 遵循 `web/src/api/dashboard.ts` 的模式：import apiClient、返回 response.data
  - 筛选参数仅在有值时传递，避免发送 null 参数
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Pinia Topics Store [AC-9, AC-7, AC-13] [x]

3.1. 创建 `web/src/stores/topics.ts`：
  ```typescript
  import { ref, reactive } from 'vue'
  import { defineStore } from 'pinia'
  import type { TopicListItem, TopicDetail, TopicFilters } from '@/types/topic'
  import { fetchTopics, fetchTopicDetail } from '@/api/topics'

  export const useTopicsStore = defineStore('topics', () => {
    const topics = ref<TopicListItem[]>([])
    const total = ref(0)
    const loading = ref(false)
    const error = ref<string | null>(null)

    // Filter state with defaults
    const filters = reactive<TopicFilters>({
      classification: null,
      status: null,
      date_from: null,
      date_to: null,
      sort_by: 'consensus_score',
      sort_order: 'desc',
      page: 1,
      page_size: 20,
    })

    // Cache for expanded row details: topic_id -> TopicDetail
    const detailCache = ref<Record<number, TopicDetail>>({})
    const detailLoading = ref<Record<number, boolean>>({})

    async function loadTopics() {
      loading.value = true
      error.value = null
      try {
        const response = await fetchTopics(filters)
        topics.value = response.data
        total.value = response.total
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to load topics'
      } finally {
        loading.value = false
      }
    }

    async function loadTopicDetail(topicId: number) {
      // Skip if already cached
      if (detailCache.value[topicId]) return
      detailLoading.value[topicId] = true
      try {
        const detail = await fetchTopicDetail(topicId)
        detailCache.value[topicId] = detail
      } catch (e: unknown) {
        console.error(`[Topics Detail Error] ${topicId}`, e)
      } finally {
        detailLoading.value[topicId] = false
      }
    }

    function updateFilters(newFilters: Partial<TopicFilters>) {
      Object.assign(filters, newFilters)
      // Reset to page 1 when filters change (except page itself)
      if (!('page' in newFilters)) {
        filters.page = 1
      }
      loadTopics()
    }

    function changePage(page: number, pageSize: number) {
      filters.page = page
      filters.page_size = pageSize
      loadTopics()
    }

    return {
      topics,
      total,
      loading,
      error,
      filters,
      detailCache,
      detailLoading,
      loadTopics,
      loadTopicDetail,
      updateFilters,
      changePage,
    }
  })
  ```

**关键设计要点：**
- `filters` 使用 `reactive` 以便整体管理筛选状态
- `detailCache` 缓存已加载的话题详情，避免重复请求
- `detailLoading` 追踪每个话题详情的加载状态（用于展开行的 loading 态）
- `updateFilters()` 更新筛选条件后自动重置到第一页并刷新列表
- `changePage()` 用于分页器切换
- 遵循 `useDashboardStore` 的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）

**验证：** TypeScript 编译无报错

### Task 4: 创建 TopicExpandRow 展开行组件 [AC-4, AC-12] [x]

4.1. 创建 `web/src/components/TopicExpandRow.vue`：

**Props 定义：**
```typescript
interface Props {
  detail: TopicDetail | undefined
  loading: boolean
}
```

**组件模板结构：**
```vue
<template>
  <div class="topic-expand-row">
    <!-- Loading state -->
    <div v-if="loading" style="text-align: center; padding: 16px">
      <a-spin />
    </div>

    <!-- Detail content -->
    <template v-else-if="detail">
      <!-- Summary section -->
      <div v-if="detail.summary_zh" class="expand-section">
        <a-typography-title :level="5">中文摘要</a-typography-title>
        <a-typography-paragraph>{{ detail.summary_zh }}</a-typography-paragraph>
      </div>

      <!-- Scoring signals section -->
      <div v-if="detail.heat_signals && Object.keys(detail.heat_signals).length > 0" class="expand-section">
        <a-typography-title :level="5">评分信号</a-typography-title>
        <a-descriptions :column="3" size="small" bordered>
          <a-descriptions-item
            v-for="(value, key) in detail.heat_signals"
            :key="key"
            :label="signalLabel(key as string)"
          >
            <a-typography-text strong>{{ typeof value === 'number' ? value.toFixed(2) : value }}</a-typography-text>
          </a-descriptions-item>
        </a-descriptions>
      </div>

      <!-- Raw contents / sources section -->
      <div v-if="detail.raw_contents.length > 0" class="expand-section">
        <a-typography-title :level="5">聚合来源（{{ detail.raw_contents.length }}）</a-typography-title>
        <a-table
          :columns="sourceColumns"
          :data-source="detail.raw_contents"
          :pagination="false"
          size="small"
          row-key="id"
        >
          <template #bodyCell="{ column, record }">
            <template v-if="column.dataIndex === 'title'">
              <a :href="record.url" target="_blank" rel="noopener noreferrer">
                {{ record.title }}
              </a>
            </template>
            <template v-else-if="column.dataIndex === 'published_at'">
              {{ record.published_at ? formatTime(record.published_at) : '-' }}
            </template>
          </template>
        </a-table>
      </div>
    </template>

    <!-- No data -->
    <div v-else style="text-align: center; padding: 16px">
      <a-typography-text type="secondary">无详情数据</a-typography-text>
    </div>
  </div>
</template>
```

4.2. 组件 script：
```typescript
<script setup lang="ts">
import { h } from 'vue'
import type { TopicDetail } from '@/types/topic'

interface Props {
  detail: TopicDetail | undefined
  loading: boolean
}

defineProps<Props>()

// Source table columns
const sourceColumns = [
  { title: '来源', dataIndex: 'source_name', width: 120 },
  { title: '原文标题', dataIndex: 'title' },
  { title: '作者', dataIndex: 'author', width: 100 },
  { title: '发布时间', dataIndex: 'published_at', width: 160 },
]

// Signal name display mapping
const signalLabelMap: Record<string, string> = {
  source_diversity: '来源多样性',
  freshness: '时效性',
  engagement: '参与度',
  content_quality: '内容质量',
  topic_relevance: '话题相关性',
}

function signalLabel(key: string): string {
  return signalLabelMap[key] || key
}

function formatTime(dateStr: string): string {
  return new Date(dateStr).toLocaleString('zh-CN')
}
</script>
```

4.3. 组件样式：
```css
<style scoped>
.topic-expand-row {
  padding: 8px 0;
}
.expand-section {
  margin-bottom: 16px;
}
.expand-section:last-child {
  margin-bottom: 0;
}
</style>
```

**验证：** TypeScript 编译无报错，组件 props 类型正确

### Task 5: 实现 TopicsView 页面 [AC-1, AC-2, AC-3, AC-5, AC-6, AC-7, AC-8, AC-13] [x]

5.1. 替换 `web/src/views/TopicsView.vue` 占位内容为完整实现：

**页面结构：**
- 页面标题 "候选话题"
- 筛选栏区域（a-card 包裹）
- 主体表格区域（a-table + expandedRowRender）

**筛选栏实现：**
```vue
<!-- Filter bar -->
<a-card size="small" style="margin-bottom: 16px">
  <a-space :size="16" wrap>
    <!-- Classification filter -->
    <a-space>
      <span>分类：</span>
      <a-radio-group
        :value="topicsStore.filters.classification || 'all'"
        @change="(e: any) => topicsStore.updateFilters({ classification: e.target.value === 'all' ? null : e.target.value })"
        button-style="solid"
        size="small"
      >
        <a-radio-button value="all">全部</a-radio-button>
        <a-radio-button value="hot">Hot</a-radio-button>
        <a-radio-button value="warm">Warm</a-radio-button>
      </a-radio-group>
    </a-space>

    <!-- Status filter -->
    <a-space>
      <span>状态：</span>
      <a-select
        :value="topicsStore.filters.status || undefined"
        placeholder="全部状态"
        allow-clear
        style="width: 140px"
        size="small"
        @change="(val: string | undefined) => topicsStore.updateFilters({ status: val || null })"
      >
        <a-select-option value="scored">已评分</a-select-option>
        <a-select-option value="classified">已分类</a-select-option>
        <a-select-option value="selected">已选取</a-select-option>
        <a-select-option value="processing">处理中</a-select-option>
        <a-select-option value="completed">已完成</a-select-option>
      </a-select>
    </a-space>

    <!-- Date range filter -->
    <a-space>
      <span>时间：</span>
      <a-range-picker
        size="small"
        :value="dateRangeValue"
        @change="handleDateRangeChange"
      />
    </a-space>

    <!-- Sort control -->
    <a-space>
      <span>排序：</span>
      <a-select
        :value="topicsStore.filters.sort_by"
        style="width: 110px"
        size="small"
        @change="(val: string) => topicsStore.updateFilters({ sort_by: val })"
      >
        <a-select-option value="consensus_score">评分</a-select-option>
        <a-select-option value="created_at">时间</a-select-option>
      </a-select>
      <a-button
        size="small"
        @click="topicsStore.updateFilters({ sort_order: topicsStore.filters.sort_order === 'desc' ? 'asc' : 'desc' })"
      >
        {{ topicsStore.filters.sort_order === 'desc' ? '降序' : '升序' }}
      </a-button>
    </a-space>
  </a-space>
</a-card>
```

**表格实现：**
```vue
<a-table
  :columns="columns"
  :data-source="topicsStore.topics"
  :loading="topicsStore.loading"
  :pagination="paginationConfig"
  :expanded-row-keys="expandedRowKeys"
  :row-selection="rowSelection"
  row-key="id"
  size="small"
  @change="handleTableChange"
  @expand="handleExpand"
>
  <!-- Column rendering -->
  <template #bodyCell="{ column, record }">
    <!-- Title column -->
    <template v-if="column.dataIndex === 'title'">
      <a-typography-text>{{ record.title }}</a-typography-text>
    </template>

    <!-- Score column -->
    <template v-else-if="column.dataIndex === 'consensus_score'">
      <a-typography-text strong>{{ record.consensus_score.toFixed(1) }}</a-typography-text>
    </template>

    <!-- Classification column -->
    <template v-else-if="column.dataIndex === 'classification'">
      <a-tag :color="classificationColor(record.classification)">
        {{ record.classification }}
      </a-tag>
    </template>

    <!-- Status column -->
    <template v-else-if="column.dataIndex === 'status'">
      <a-tag :color="statusColor(record.status)">
        {{ statusLabel(record.status) }}
      </a-tag>
    </template>

    <!-- Source count column -->
    <template v-else-if="column.dataIndex === 'source_count'">
      {{ record.source_count }}
    </template>

    <!-- Created at column -->
    <template v-else-if="column.dataIndex === 'created_at'">
      <a-typography-text type="secondary" style="font-size: 12px">
        {{ formatTime(record.created_at) }}
      </a-typography-text>
    </template>
  </template>

  <!-- Expanded row -->
  <template #expandedRowRender="{ record }">
    <TopicExpandRow
      :detail="topicsStore.detailCache[record.id]"
      :loading="topicsStore.detailLoading[record.id] || false"
    />
  </template>
</a-table>
```

5.2. 页面完整 script：
```typescript
<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useTopicsStore } from '@/stores/topics'
import TopicExpandRow from '@/components/TopicExpandRow.vue'
import type { Dayjs } from 'dayjs'

const topicsStore = useTopicsStore()

// Expanded row keys tracking
const expandedRowKeys = ref<number[]>([])

// Selected row keys for batch operations (prepare for Story 4.2)
const selectedRowKeys = ref<number[]>([])

const rowSelection = computed(() => ({
  selectedRowKeys: selectedRowKeys.value,
  onChange: (keys: number[]) => {
    selectedRowKeys.value = keys
  },
}))

// Table columns definition
const columns = [
  { title: '话题标题', dataIndex: 'title', ellipsis: true },
  { title: '评分', dataIndex: 'consensus_score', width: 80, sorter: true },
  { title: '分类', dataIndex: 'classification', width: 80 },
  { title: '来源数', dataIndex: 'source_count', width: 80 },
  { title: '状态', dataIndex: 'status', width: 100 },
  { title: '创建时间', dataIndex: 'created_at', width: 160 },
]

// Pagination config
const paginationConfig = computed(() => ({
  current: topicsStore.filters.page,
  pageSize: topicsStore.filters.page_size,
  total: topicsStore.total,
  showSizeChanger: true,
  showTotal: (total: number) => `共 ${total} 条`,
  pageSizeOptions: ['10', '20', '50'],
}))

// Date range value for a-range-picker
const dateRangeValue = computed(() => {
  if (topicsStore.filters.date_from && topicsStore.filters.date_to) {
    return [topicsStore.filters.date_from, topicsStore.filters.date_to]
  }
  return null
})

// Classification tag color mapping
function classificationColor(classification: string): string {
  const map: Record<string, string> = {
    hot: 'red',
    warm: 'orange',
    unknown: 'default',
  }
  return map[classification] || 'default'
}

// Status tag color mapping
function statusColor(status: string): string {
  const map: Record<string, string> = {
    scored: 'blue',
    classified: 'cyan',
    selected: 'orange',
    processing: 'geekblue',
    completed: 'green',
  }
  return map[status] || 'default'
}

// Status display label mapping
function statusLabel(status: string): string {
  const map: Record<string, string> = {
    scored: '已评分',
    classified: '已分类',
    selected: '已选取',
    processing: '处理中',
    completed: '已完成',
  }
  return map[status] || status
}

function formatTime(dateStr: string): string {
  return new Date(dateStr).toLocaleString('zh-CN')
}

// Handle date range change
function handleDateRangeChange(dates: [Dayjs, Dayjs] | null) {
  if (dates && dates[0] && dates[1]) {
    topicsStore.updateFilters({
      date_from: dates[0].format('YYYY-MM-DD'),
      date_to: dates[1].format('YYYY-MM-DD'),
    })
  } else {
    topicsStore.updateFilters({
      date_from: null,
      date_to: null,
    })
  }
}

// Handle table change (pagination)
function handleTableChange(pagination: any) {
  topicsStore.changePage(pagination.current, pagination.pageSize)
}

// Handle row expand — load detail on first expand
function handleExpand(expanded: boolean, record: any) {
  if (expanded) {
    expandedRowKeys.value.push(record.id)
    topicsStore.loadTopicDetail(record.id)
  } else {
    expandedRowKeys.value = expandedRowKeys.value.filter(k => k !== record.id)
  }
}

onMounted(() => {
  topicsStore.loadTopics()
})
</script>
```

5.3. 页面完整模板：
```vue
<template>
  <div>
    <a-typography-title :level="3">候选话题</a-typography-title>

    <!-- Error alert -->
    <a-alert
      v-if="topicsStore.error"
      type="error"
      :message="topicsStore.error"
      show-icon
      style="margin-bottom: 16px"
    >
      <template #action>
        <a-button size="small" @click="topicsStore.loadTopics()">重试</a-button>
      </template>
    </a-alert>

    <!-- Filter bar card -->
    <!-- (filter bar content as defined above) -->

    <!-- Main table -->
    <!-- (table content as defined above) -->
  </div>
</template>
```

**关键设计要点：**
- `expandedRowKeys` 手动管理展开行 keys，配合 `@expand` 事件触发详情加载
- `rowSelection` 使用 computed 包裹，为后续 Story 4.2 批量操作预留 selectedRowKeys
- `handleExpand` 展开时调用 `loadTopicDetail`，收起时从 expandedRowKeys 移除
- `handleTableChange` 处理分页变化
- `handleDateRangeChange` 处理日期范围选择器变化，null 表示清除
- 筛选栏各控件直接调用 `topicsStore.updateFilters()`，store 内部自动重置页码并刷新
- 表格列定义不含 render 函数，通过 `#bodyCell` slot 统一渲染
- `onMounted` 自动加载第一页数据

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 6: 端到端验证 [x]

6.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

6.2. 浏览器访问 `http://localhost:5173/topics`，验证：
  - 页面显示"候选话题"标题
  - 筛选栏展示：分类 Radio 组、状态下拉、时间范围选择器、排序控制
  - 表格显示话题数据（或空数据时显示空状态）
  - 切换分类筛选后表格数据刷新
  - 切换状态筛选后表格数据刷新
  - 切换排序方式后表格数据刷新
  - 点击分页器切换页码
  - 点击表格行展开详情面板，显示摘要、评分信号、聚合来源
  - 展开行加载中显示 Spin
  - 勾选框可勾选（不触发操作，为 Story 4.2 预留）
  - hot 标签红色、warm 标签橙色
  - 不同状态标签颜色正确

6.3. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

6.4. 验证前端构建：
  - `cd web && npm run build` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 3.1 提供的 Topics API
2. **前端 API 层隔离：** 通过 `web/src/api/topics.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useDashboardStore` 的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，不自定义 CSS 主题
6. **代码注释使用英文**
7. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`

### 已有后端 API 接口（Story 3.1 已实现）

| 端点 | 方法 | 说明 | 响应类型 |
|------|------|------|---------|
| `/api/v1/topics` | GET | 话题列表（分页+筛选+排序） | `TopicListResponse { data, total, page, page_size }` |
| `/api/v1/topics/{id}` | GET | 话题详情 | `TopicDetail` |

**列表 API Query Params：**
- `page` (int, default 1) — 页码
- `page_size` (int, default 20, max 100) — 每页条数
- `classification` (string, optional) — 分类筛选：hot, warm
- `status` (string, optional) — 状态筛选：scored, classified, selected, processing, completed
- `sort_by` (string, default "consensus_score") — 排序字段：consensus_score, created_at
- `sort_order` (string, default "desc") — 排序方向：desc, asc
- `date_from` (datetime, optional) — 创建时间起始（ISO 8601）
- `date_to` (datetime, optional) — 创建时间截止（ISO 8601）

**TopicListItem 字段：**
- `id` (int) — 主键
- `title` (string) — 中文摘要截断 80 字，无摘要则取 raw_content 标题
- `consensus_score` (float) — 综合评分
- `classification` (string) — hot / warm / unknown
- `source_count` (int) — 聚合来源数量
- `status` (string) — scored / classified / selected / processing / completed
- `created_at` (datetime) — 创建时间

**TopicDetail 额外字段：**
- `summary_zh` (string | null) — 中文摘要全文
- `heat_signals` (dict) — 评分信号明细，如 `{"source_diversity": 0.8, "freshness": 0.6}`
- `updated_at` (datetime) — 更新时间
- `raw_contents` (TopicRawContent[]) — 聚合来源列表

**TopicRawContent 字段：**
- `id` (int) — 主键
- `source_name` (string) — 消息源名称
- `title` (string) — 原文标题
- `url` (string) — 原文 URL
- `author` (string | null) — 作者
- `published_at` (datetime | null) — 发布时间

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
- 日期时间字段用 `string | null`

**页面组件模式：** `web/src/views/DashboardView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `a-spin :spinning` 包裹内容
- `a-alert v-if error` 错误展示 + 重试按钮

**组件库使用：** Ant Design Vue 4.x
- Table, Tag, Button, Spin, Alert, Space, Typography, Card, Select, Radio, RangePicker, Descriptions
- ConfigProvider 已启用 `compactAlgorithm` 紧凑模式 + `colorPrimary: '#0D9488'` Teal 主色

### 状态标签颜色映射

| 状态 | Tag color | 中文标签 |
|------|-----------|---------|
| scored | blue | 已评分 |
| classified | cyan | 已分类 |
| selected | orange | 已选取 |
| processing | geekblue | 处理中 |
| completed | green | 已完成 |

### 分类标签颜色映射

| 分类 | Tag color |
|------|-----------|
| hot | red |
| warm | orange |
| unknown | default |

### 评分信号显示名称映射

| 信号 key | 中文显示 |
|----------|---------|
| source_diversity | 来源多样性 |
| freshness | 时效性 |
| engagement | 参与度 |
| content_quality | 内容质量 |
| topic_relevance | 话题相关性 |

此映射表可能不完整，展开行组件对未知 key 直接显示原始 key 名。

### 后续 Story 预留

- **Story 4.2（话题选取与素材生成入口）：** 本 Story 已预留 `rowSelection` 和 `selectedRowKeys`，Story 4.2 将在此基础上添加批量操作栏和"生成素材"按钮
- 表格列暂不包含"操作"列，Story 4.2 会添加操作列（单条"生成素材"按钮）

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Table, Tag, Button, Spin, Alert, Space, Typography, Card, Select, Radio, RangePicker, Descriptions）
- @ant-design/icons-vue（按需使用）
- axios（通过 apiClient 封装）
- dayjs（Ant Design Vue 的日期选择器依赖 dayjs）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证各状态展示、筛选联动、分页、行展开、标签颜色

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── topic.ts                    # 新增：Topic TypeScript 类型
├── api/
│   └── topics.ts                   # 新增：Topics API 调用函数
├── stores/
│   └── topics.ts                   # 新增：useTopicsStore（列表+筛选+详情缓存）
├── components/
│   └── TopicExpandRow.vue          # 新增：展开行组件
├── views/
│   └── TopicsView.vue              # 修改：从占位页面替换为完整实现
```

不修改后端文件。不修改其他前端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 3 > Story 3.2
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 2（候选浏览与素材生成）、候选话题列表页设计、Defining Experience
- Story 3.1：`_bmad-output/implementation-artifacts/3-1-topic-service-and-api.md` — Topics API 接口定义、schema 定义
- Story 2.2：`_bmad-output/implementation-artifacts/2-2-pipeline-console-page.md` — 前端组件模式参照（TypeScript 类型、API 层、Pinia store、页面组件）
- Story 1.3：`_bmad-output/implementation-artifacts/1-3-dashboard-homepage.md` — 前端代码模式参照（Pinia store、API 层、TypeScript 类型、页面组件）
- 现有代码参考：
  - `src/api/routers/topics.py` — 后端 Topics API 实现
  - `src/schemas/topic.py` — 后端 Pydantic schema 定义（类型对照）
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/api/dashboard.ts` — API 调用函数模式
  - `web/src/stores/dashboard.ts` — Pinia store 模式
  - `web/src/types/dashboard.ts` — TypeScript 类型模式
  - `web/src/types/pipeline.ts` — TypeScript 类型模式
  - `web/src/views/DashboardView.vue` — 页面组件模式
  - `web/src/components/PipelineSteps.vue` — 组件模式参照
  - `web/src/router/index.ts` — 路由已有 `/topics` 路由指向 TopicsView

## Dev Agent Record

- 实现日期：2026-03-12
- 所有 Task (1-6) 已完成
- `npm run build`（含 vue-tsc 类型检查）通过，无报错
- 严格按 spec 实现，未修改任何后端文件
- 创建文件：`web/src/types/topic.ts`、`web/src/api/topics.ts`、`web/src/stores/topics.ts`、`web/src/components/TopicExpandRow.vue`
- 修改文件：`web/src/views/TopicsView.vue`（占位替换为完整实现）
- 代码风格：遵循已有 dashboard/pipeline 模式，snake_case 全链路，英文注释，Ant Design Vue 4.x 组件
