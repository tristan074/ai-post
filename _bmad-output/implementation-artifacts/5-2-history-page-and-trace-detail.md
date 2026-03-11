# Story 5.2: 历史记录页与全链路详情

Status: done

## Story

As a 运营人员，
I want 在历史记录页按时间/状态筛选话题，点击查看完整处理链路，
So that 回溯分析话题为什么评分高/低、处理过程是否有异常。

## Acceptance Criteria

**AC-1: 筛选栏展示**
**Given** Topic trace API 已就绪（Story 5.1 完成），Topics list API 已就绪（Story 3.1 完成）
**When** 运营人员访问历史记录页面 `/history`
**Then** 页面顶部显示筛选栏：时间范围选择器（日期选择）、状态筛选（全部/scored/classified/selected/processing/completed）

**AC-2: 表格展示**
**Given** 历史记录页面已加载
**When** 查看主体表格
**Then** 使用 Ant Design Table 组件，列包含：话题标题、评分（数值）、分类（hot/warm 彩色标签）、状态标签、来源数、创建时间

**AC-3: 默认排序与分页**
**Given** 表格加载数据
**When** 查看表格默认状态
**Then** 表格按 created_at 降序排列（与候选话题页不同，历史记录按时间排序），支持翻页（后端分页），每页 20 条

**AC-4: 行展开快速预览**
**Given** 表格已展示话题数据
**When** 点击表格行展开
**Then** 使用 expandedRowRender 展示快速预览面板，包含：话题摘要、状态、来源数，复用 TopicExpandRow 组件

**AC-5: "查看链路"按钮导航**
**Given** 表格已展示话题数据
**When** 点击某行的"查看链路"按钮
**Then** 跳转到全链路详情页 `/history/trace/:id`

**AC-6: 全链路详情页 — Timeline 展示**
**Given** 用户从历史记录列表点击"查看链路"
**When** 全链路详情页加载完成
**Then** 使用 Ant Design Timeline 组件展示处理链路时间线：抓取 → 去重 → 聚类 → 评分 → 分类 → 素材生成
**And** 每个时间线节点使用不同颜色标识：fetch=blue、dedup=cyan、cluster=purple、score=orange、classify=green、material=geekblue

**AC-7: 全链路详情页 — 阶段详细数据**
**Given** 全链路详情页已加载
**When** 查看各时间线节点
**Then** 抓取阶段展示来源列表（源名称、原文标题、URL、抓取时间）
**And** 去重阶段展示去重结果（原因、canonical_id、相似度分数）
**And** 聚类阶段展示归属信息（raw_content 数量、cluster_batch_ids）
**And** 评分阶段展示 consensus_score 和 heat_signals 各信号明细
**And** 分类阶段展示 classification 结果
**And** 素材生成阶段展示 material 信息（如有）

**AC-8: 全链路详情页 — 话题头部信息**
**Given** 全链路详情页已加载
**When** 查看页面头部
**Then** 显示话题基本信息卡片：评分、分类标签、状态标签、创建时间

**AC-9: 全链路详情页 — 原始内容追溯**
**Given** 全链路详情页已加载抓取阶段数据
**When** 点击某条原始内容条目
**Then** 展开显示该原始内容被哪些源抓到以及去重/聚类归属信息（调用 `GET /api/v1/raw-contents/{id}/trace`）

**AC-10: 全链路详情页 — 返回导航**
**Given** 用户在全链路详情页
**When** 点击返回按钮
**Then** 返回历史记录列表页，保持之前的筛选和分页状态

**AC-11: Pinia Store 管理**
**Given** 前端需要管理历史列表和 trace 数据
**When** 查看 `web/src/stores/history.ts`
**Then** 定义 `useHistoryStore`，包含 loading/error 状态管理、历史列表数据（复用 Topics API）、筛选条件（status/date_from/date_to）、分页状态（page/page_size/total）、trace 数据缓存、raw content trace 缓存

**AC-12: 前端 API 调用层**
**Given** 前端需要调用 Trace API
**When** 查看 `web/src/api/topics.ts`
**Then** 新增 `fetchTopicTrace(topicId)` 和 `fetchRawContentTrace(rawContentId)` 函数

**AC-13: TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/topic.ts`
**Then** 新增 TopicTrace、TraceStage、TraceEvent、TraceRawContentItem、TraceMaterialItem、RawContentTrace 类型，字段名与后端 snake_case 一致

**AC-14: 路由注册**
**Given** 需要新的全链路详情页路由
**When** 查看 `web/src/router/index.ts`
**Then** 新增路由 `/history/trace/:id`，指向 TraceDetailView 组件，props: true

## Tasks / Subtasks

### Task 1: 新增 Trace TypeScript 类型定义 [AC-13]

1.1. 在 `web/src/types/topic.ts` 中新增以下类型定义：

```typescript
export interface TraceEvent {
  id: number
  entity_type: string
  entity_id: number
  from_status: string | null
  to_status: string
  timestamp: string
  metadata: Record<string, unknown>
}

export interface TraceRawContentItem {
  id: number
  source_name: string
  source_type: string
  title: string
  url: string
  fetched_at: string
  status: string
  events: TraceEvent[]
}

export interface TraceStage {
  stage: string  // "fetch" | "dedup" | "cluster" | "score" | "classify" | "material"
  timestamp: string | null
  summary: Record<string, unknown>
  events: TraceEvent[]
}

export interface TraceMaterialItem {
  id: number
  platform: string
  status: string
  created_at: string
  events: TraceEvent[]
}

export interface TopicTrace {
  topic_id: number
  consensus_score: number
  classification: string
  status: string
  created_at: string
  raw_contents: TraceRawContentItem[]
  stages: TraceStage[]
  materials: TraceMaterialItem[]
}

export interface RawContentTrace {
  id: number
  title: string
  url: string
  status: string
  source_name: string
  source_type: string
  fetched_at: string
  events: TraceEvent[]
  topic_id: number | null
  topic_title: string | null
  dedup_canonical_id: number | null
}
```

- 字段名与后端 `src/schemas/topic.py` 的 Trace schema 完全对应（snake_case）
- 日期时间字段用 `string`（JSON 序列化为 ISO 字符串）
- metadata 字段用 `Record<string, unknown>` 对应后端 `dict`

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 扩展 Topics API 调用函数 [AC-12]

2.1. 在 `web/src/api/topics.ts` 中新增：

```typescript
import type { TopicTrace, RawContentTrace } from '@/types/topic'

export async function fetchTopicTrace(topicId: number): Promise<TopicTrace> {
  const response = await apiClient.get<TopicTrace>(`/topics/${topicId}/trace`)
  return response.data
}

export async function fetchRawContentTrace(rawContentId: number): Promise<RawContentTrace> {
  const response = await apiClient.get<RawContentTrace>(`/raw-contents/${rawContentId}/trace`)
  return response.data
}
```

- 遵循已有 `fetchTopics`、`fetchTopicDetail` 的模式
- `fetchRawContentTrace` 调用 raw-contents 端点（Story 5.1 已创建）
- 不做额外错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Pinia History Store [AC-11]

3.1. 创建 `web/src/stores/history.ts`：

```typescript
import { ref, reactive } from 'vue'
import { defineStore } from 'pinia'
import type {
  TopicListItem,
  TopicDetail,
  TopicFilters,
  TopicTrace,
  RawContentTrace,
} from '@/types/topic'
import { fetchTopics, fetchTopicDetail, fetchTopicTrace, fetchRawContentTrace } from '@/api/topics'

export const useHistoryStore = defineStore('history', () => {
  const topics = ref<TopicListItem[]>([])
  const total = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Filter state — history uses created_at desc by default
  const filters = reactive<TopicFilters>({
    classification: null,
    status: null,
    date_from: null,
    date_to: null,
    sort_by: 'created_at',
    sort_order: 'desc',
    page: 1,
    page_size: 20,
  })

  // Cache for expanded row details: topic_id -> TopicDetail
  const detailCache = ref<Record<number, TopicDetail>>({})
  const detailLoading = ref<Record<number, boolean>>({})

  // Trace data for detail page
  const traceData = ref<TopicTrace | null>(null)
  const traceLoading = ref(false)
  const traceError = ref<string | null>(null)

  // Raw content trace cache: raw_content_id -> RawContentTrace
  const rcTraceCache = ref<Record<number, RawContentTrace>>({})
  const rcTraceLoading = ref<Record<number, boolean>>({})

  async function loadTopics() {
    loading.value = true
    error.value = null
    try {
      const response = await fetchTopics(filters)
      topics.value = response.data
      total.value = response.total
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load history'
    } finally {
      loading.value = false
    }
  }

  async function loadTopicDetail(topicId: number) {
    if (detailCache.value[topicId]) return
    detailLoading.value[topicId] = true
    try {
      const detail = await fetchTopicDetail(topicId)
      detailCache.value[topicId] = detail
    } catch (e: unknown) {
      console.error(`[History Detail Error] ${topicId}`, e)
    } finally {
      detailLoading.value[topicId] = false
    }
  }

  async function loadTopicTrace(topicId: number) {
    traceLoading.value = true
    traceError.value = null
    traceData.value = null
    try {
      traceData.value = await fetchTopicTrace(topicId)
    } catch (e: unknown) {
      traceError.value = e instanceof Error ? e.message : 'Failed to load trace'
    } finally {
      traceLoading.value = false
    }
  }

  async function loadRawContentTrace(rawContentId: number) {
    if (rcTraceCache.value[rawContentId]) return
    rcTraceLoading.value[rawContentId] = true
    try {
      const trace = await fetchRawContentTrace(rawContentId)
      rcTraceCache.value[rawContentId] = trace
    } catch (e: unknown) {
      console.error(`[RC Trace Error] ${rawContentId}`, e)
    } finally {
      rcTraceLoading.value[rawContentId] = false
    }
  }

  function updateFilters(newFilters: Partial<TopicFilters>) {
    Object.assign(filters, newFilters)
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

  function resetTrace() {
    traceData.value = null
    traceError.value = null
    rcTraceCache.value = {}
  }

  return {
    topics,
    total,
    loading,
    error,
    filters,
    detailCache,
    detailLoading,
    traceData,
    traceLoading,
    traceError,
    rcTraceCache,
    rcTraceLoading,
    loadTopics,
    loadTopicDetail,
    loadTopicTrace,
    loadRawContentTrace,
    updateFilters,
    changePage,
    resetTrace,
  }
})
```

**关键设计要点：**
- 历史记录页复用 Topics list API（`fetchTopics`），通过 filters 控制筛选和排序
- 默认排序 `created_at desc`（与候选话题页的 `consensus_score desc` 不同）
- `traceData` 管理当前查看的全链路数据（一次只看一个话题的 trace）
- `rcTraceCache` 缓存已加载的 raw content trace（展开追溯时使用）
- `detailCache` / `detailLoading` 用于历史列表的行展开快速预览
- `resetTrace()` 在离开详情页时清理 trace 数据
- 遵循 `useTopicsStore` 和 `useDashboardStore` 的 loading/error 模式

**验证：** TypeScript 编译无报错

### Task 4: 创建 TraceTimeline 组件 [AC-6, AC-7, AC-9]

4.1. 创建 `web/src/components/TraceTimeline.vue`：

**Props 定义：**
```typescript
interface Props {
  trace: TopicTrace
}
```

**组件模板结构：**

```vue
<template>
  <div class="trace-timeline">
    <a-timeline mode="left">
      <a-timeline-item
        v-for="stage in trace.stages"
        :key="stage.stage"
        :color="stageColor(stage.stage)"
      >
        <template #dot>
          <component :is="stageIcon(stage.stage)" style="font-size: 16px" />
        </template>

        <!-- Stage header -->
        <div class="stage-header">
          <a-typography-text strong>{{ stageLabel(stage.stage) }}</a-typography-text>
          <a-typography-text v-if="stage.timestamp" type="secondary" style="margin-left: 8px; font-size: 12px">
            {{ formatTime(stage.timestamp) }}
          </a-typography-text>
        </div>

        <!-- Stage content — different layout per stage -->

        <!-- Fetch stage: source list -->
        <div v-if="stage.stage === 'fetch'" class="stage-content">
          <a-typography-text type="secondary">
            {{ stage.summary.source_count }} 个来源抓取
          </a-typography-text>
          <div
            v-for="rc in trace.raw_contents"
            :key="rc.id"
            class="rc-item"
          >
            <div style="display: flex; justify-content: space-between; align-items: center">
              <div>
                <a-tag size="small">{{ rc.source_name }}</a-tag>
                <a :href="rc.url" target="_blank" rel="noopener noreferrer">
                  {{ rc.title }}
                </a>
              </div>
              <a-button
                type="link"
                size="small"
                :loading="historyStore.rcTraceLoading[rc.id] || false"
                @click="toggleRcTrace(rc.id)"
              >
                {{ expandedRcIds.includes(rc.id) ? '收起' : '追溯' }}
              </a-button>
            </div>
            <a-typography-text type="secondary" style="font-size: 12px">
              抓取时间：{{ formatTime(rc.fetched_at) }}
            </a-typography-text>
            <!-- Expanded raw content trace -->
            <div v-if="expandedRcIds.includes(rc.id)" class="rc-trace-detail">
              <a-spin v-if="historyStore.rcTraceLoading[rc.id]" size="small" />
              <template v-else-if="historyStore.rcTraceCache[rc.id]">
                <a-descriptions :column="2" size="small" bordered>
                  <a-descriptions-item label="来源">
                    {{ historyStore.rcTraceCache[rc.id].source_name }}
                    ({{ historyStore.rcTraceCache[rc.id].source_type }})
                  </a-descriptions-item>
                  <a-descriptions-item label="状态">
                    <a-tag>{{ historyStore.rcTraceCache[rc.id].status }}</a-tag>
                  </a-descriptions-item>
                  <a-descriptions-item label="归属话题">
                    {{ historyStore.rcTraceCache[rc.id].topic_title || '未聚类' }}
                  </a-descriptions-item>
                  <a-descriptions-item label="去重 Canonical ID">
                    {{ historyStore.rcTraceCache[rc.id].dedup_canonical_id ?? '无' }}
                  </a-descriptions-item>
                </a-descriptions>
                <!-- Raw content events mini timeline -->
                <div v-if="historyStore.rcTraceCache[rc.id].events.length > 0" style="margin-top: 8px">
                  <a-typography-text strong style="font-size: 12px">事件链：</a-typography-text>
                  <div
                    v-for="evt in historyStore.rcTraceCache[rc.id].events"
                    :key="evt.id"
                    style="font-size: 12px; padding: 2px 0; color: #6b7280"
                  >
                    {{ evt.from_status || '(new)' }} → {{ evt.to_status }}
                    <span style="margin-left: 8px">{{ formatTime(evt.timestamp) }}</span>
                  </div>
                </div>
              </template>
            </div>
          </div>
        </div>

        <!-- Dedup stage -->
        <div v-else-if="stage.stage === 'dedup'" class="stage-content">
          <a-typography-text type="secondary">
            去重 {{ stage.summary.deduplicated_count }} 条
          </a-typography-text>
          <div v-if="stage.summary.reasons" style="margin-top: 4px">
            <a-tag v-for="reason in (stage.summary.reasons as string[])" :key="reason" size="small">
              {{ reason }}
            </a-tag>
          </div>
          <!-- Dedup events detail -->
          <div
            v-for="evt in stage.events"
            :key="evt.id"
            style="font-size: 12px; padding: 4px 0; color: #6b7280"
          >
            raw_content #{{ evt.entity_id }}:
            {{ (evt.metadata as Record<string, unknown>).reason }}
            <template v-if="(evt.metadata as Record<string, unknown>).canonical_id">
              → canonical #{{ (evt.metadata as Record<string, unknown>).canonical_id }}
            </template>
            <template v-if="(evt.metadata as Record<string, unknown>).similarity_score">
              (相似度: {{ ((evt.metadata as Record<string, unknown>).similarity_score as number).toFixed(2) }})
            </template>
          </div>
        </div>

        <!-- Cluster stage -->
        <div v-else-if="stage.stage === 'cluster'" class="stage-content">
          <a-typography-text type="secondary">
            聚类 {{ stage.summary.raw_content_count }} 条原始内容
          </a-typography-text>
          <div v-if="(stage.summary.cluster_batch_ids as string[])?.length" style="margin-top: 4px">
            <a-typography-text style="font-size: 12px" type="secondary">
              批次：{{ (stage.summary.cluster_batch_ids as string[]).join(', ') }}
            </a-typography-text>
          </div>
        </div>

        <!-- Score stage -->
        <div v-else-if="stage.stage === 'score'" class="stage-content">
          <a-descriptions :column="3" size="small" bordered>
            <a-descriptions-item label="综合评分">
              <a-typography-text strong>
                {{ (stage.summary.consensus_score as number)?.toFixed(1) }}
              </a-typography-text>
            </a-descriptions-item>
            <a-descriptions-item label="评分事件数">
              {{ stage.summary.score_event_count }}
            </a-descriptions-item>
          </a-descriptions>
          <!-- Heat signals detail -->
          <div v-if="stage.summary.heat_signals" style="margin-top: 8px">
            <a-descriptions :column="3" size="small" bordered>
              <a-descriptions-item
                v-for="(value, key) in (stage.summary.heat_signals as Record<string, number>)"
                :key="key"
                :label="signalLabel(key as string)"
              >
                <a-typography-text strong>
                  {{ typeof value === 'number' ? value.toFixed(2) : value }}
                </a-typography-text>
              </a-descriptions-item>
            </a-descriptions>
          </div>
        </div>

        <!-- Classify stage -->
        <div v-else-if="stage.stage === 'classify'" class="stage-content">
          <a-space>
            <a-typography-text type="secondary">分类结果：</a-typography-text>
            <a-tag :color="classificationColor(stage.summary.classification as string)">
              {{ stage.summary.classification }}
            </a-tag>
            <a-typography-text type="secondary">
              评分：{{ (stage.summary.consensus_score as number)?.toFixed(1) }}
            </a-typography-text>
          </a-space>
        </div>

        <!-- Material stage -->
        <div v-else-if="stage.stage === 'material'" class="stage-content">
          <a-typography-text type="secondary">
            {{ stage.summary.material_count }} 个素材
          </a-typography-text>
          <div v-if="trace.materials.length > 0" style="margin-top: 4px">
            <div
              v-for="mat in trace.materials"
              :key="mat.id"
              style="padding: 4px 0"
            >
              <a-space>
                <a-typography-text>素材 #{{ mat.id }}</a-typography-text>
                <a-tag>{{ mat.platform }}</a-tag>
                <a-tag :color="materialStatusColor(mat.status)">{{ materialStatusLabel(mat.status) }}</a-tag>
                <a-typography-text type="secondary" style="font-size: 12px">
                  {{ formatTime(mat.created_at) }}
                </a-typography-text>
              </a-space>
            </div>
          </div>
        </div>
      </a-timeline-item>
    </a-timeline>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import {
  CloudDownloadOutlined,
  CopyOutlined,
  ClusterOutlined,
  StarOutlined,
  TagOutlined,
  FileTextOutlined,
} from '@ant-design/icons-vue'
import type { TopicTrace } from '@/types/topic'
import { useHistoryStore } from '@/stores/history'

interface Props {
  trace: TopicTrace
}

defineProps<Props>()

const historyStore = useHistoryStore()

// Track expanded raw content IDs for trace drill-down
const expandedRcIds = ref<number[]>([])

function toggleRcTrace(rcId: number) {
  const idx = expandedRcIds.value.indexOf(rcId)
  if (idx >= 0) {
    expandedRcIds.value.splice(idx, 1)
  } else {
    expandedRcIds.value.push(rcId)
    historyStore.loadRawContentTrace(rcId)
  }
}

// Stage display config
function stageLabel(stage: string): string {
  const map: Record<string, string> = {
    fetch: '抓取',
    dedup: '去重',
    cluster: '聚类',
    score: '评分',
    classify: '分类',
    material: '素材生成',
  }
  return map[stage] || stage
}

function stageColor(stage: string): string {
  const map: Record<string, string> = {
    fetch: 'blue',
    dedup: 'cyan',
    cluster: 'purple',
    score: 'orange',
    classify: 'green',
    material: '#1677ff',
  }
  return map[stage] || 'gray'
}

function stageIcon(stage: string) {
  const map: Record<string, unknown> = {
    fetch: CloudDownloadOutlined,
    dedup: CopyOutlined,
    cluster: ClusterOutlined,
    score: StarOutlined,
    classify: TagOutlined,
    material: FileTextOutlined,
  }
  return map[stage] || CloudDownloadOutlined
}

// Signal name display mapping (shared with TopicExpandRow)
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

function classificationColor(classification: string): string {
  const map: Record<string, string> = { hot: 'red', warm: 'orange', unknown: 'default' }
  return map[classification] || 'default'
}

function materialStatusColor(status: string): string {
  const map: Record<string, string> = {
    draft: 'blue',
    reviewed: 'cyan',
    approved: 'green',
    needs_polish: 'orange',
    published: 'green',
  }
  return map[status] || 'default'
}

function materialStatusLabel(status: string): string {
  const map: Record<string, string> = {
    draft: '草稿',
    reviewed: '已审阅',
    approved: '已通过',
    needs_polish: '需打磨',
    published: '已发布',
  }
  return map[status] || status
}

function formatTime(dateStr: string): string {
  return new Date(dateStr).toLocaleString('zh-CN')
}
</script>

<style scoped>
.trace-timeline {
  padding: 8px 0;
}
.stage-header {
  margin-bottom: 8px;
}
.stage-content {
  padding: 8px 0;
}
.rc-item {
  padding: 8px;
  margin-top: 8px;
  background: #f9fafb;
  border-radius: 4px;
}
.rc-trace-detail {
  margin-top: 8px;
  padding: 8px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 4px;
}
</style>
```

**关键设计要点：**
- 使用 Ant Design Timeline `mode="left"` 模式，时间线在左侧
- 每个 stage 使用不同颜色和图标（@ant-design/icons-vue），视觉区分明确
- 抓取阶段列出 raw_contents，每条支持"追溯"展开，调用 raw-contents trace API
- 去重阶段展示 reason、canonical_id、similarity_score
- 聚类阶段展示 raw_content_count、cluster_batch_ids
- 评分阶段展示 consensus_score、heat_signals 信号明细（复用 signalLabel 映射）
- 分类阶段展示 classification 标签和评分
- 素材生成阶段展示 material 列表（id、platform、status）
- raw content trace 展开后显示 source、status、topic 归属、dedup canonical_id、事件链

**验证：** TypeScript 编译无报错

### Task 5: 实现 HistoryView 历史记录列表页 [AC-1, AC-2, AC-3, AC-4, AC-5]

5.1. 替换 `web/src/views/HistoryView.vue` 占位内容为完整实现：

**页面结构：**
- 页面标题 "历史记录"
- 筛选栏区域（a-card 包裹）：时间范围选择器、状态筛选
- 主体表格区域（a-table + expandedRowRender）

**筛选栏实现：**
```vue
<a-card size="small" style="margin-bottom: 16px">
  <a-space :size="16" wrap>
    <!-- Status filter -->
    <a-space>
      <span>状态：</span>
      <a-select
        :value="historyStore.filters.status || undefined"
        placeholder="全部状态"
        allow-clear
        style="width: 140px"
        size="small"
        @change="(val: string | undefined) => historyStore.updateFilters({ status: val || null })"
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
  </a-space>
</a-card>
```

**表格实现：**
```vue
<a-table
  :columns="columns"
  :data-source="historyStore.topics"
  :loading="historyStore.loading"
  :pagination="paginationConfig"
  :expanded-row-keys="expandedRowKeys"
  row-key="id"
  size="small"
  @change="handleTableChange"
  @expand="handleExpand"
>
  <template #bodyCell="{ column, record }">
    <template v-if="column.dataIndex === 'title'">
      <a-typography-text>{{ record.title }}</a-typography-text>
    </template>
    <template v-else-if="column.dataIndex === 'consensus_score'">
      <a-typography-text strong>{{ record.consensus_score.toFixed(1) }}</a-typography-text>
    </template>
    <template v-else-if="column.dataIndex === 'classification'">
      <a-tag :color="classificationColor(record.classification)">
        {{ record.classification }}
      </a-tag>
    </template>
    <template v-else-if="column.dataIndex === 'status'">
      <a-tag :color="statusColor(record.status)">
        {{ statusLabel(record.status) }}
      </a-tag>
    </template>
    <template v-else-if="column.dataIndex === 'source_count'">
      {{ record.source_count }}
    </template>
    <template v-else-if="column.dataIndex === 'created_at'">
      <a-typography-text type="secondary" style="font-size: 12px">
        {{ formatTime(record.created_at) }}
      </a-typography-text>
    </template>
    <template v-else-if="column.key === 'action'">
      <a-button
        type="link"
        size="small"
        @click="navigateToTrace(record.id)"
      >
        查看链路
      </a-button>
    </template>
  </template>

  <template #expandedRowRender="{ record }">
    <TopicExpandRow
      :detail="historyStore.detailCache[record.id]"
      :loading="historyStore.detailLoading[record.id] || false"
    />
  </template>
</a-table>
```

5.2. 页面 script：
```typescript
<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useHistoryStore } from '@/stores/history'
import TopicExpandRow from '@/components/TopicExpandRow.vue'
import type { Dayjs } from 'dayjs'

const router = useRouter()
const historyStore = useHistoryStore()

const expandedRowKeys = ref<number[]>([])

const columns = [
  { title: '话题标题', dataIndex: 'title', ellipsis: true },
  { title: '评分', dataIndex: 'consensus_score', width: 80 },
  { title: '分类', dataIndex: 'classification', width: 80 },
  { title: '状态', dataIndex: 'status', width: 100 },
  { title: '来源数', dataIndex: 'source_count', width: 80 },
  { title: '创建时间', dataIndex: 'created_at', width: 160 },
  { title: '操作', key: 'action', width: 100 },
]

const paginationConfig = computed(() => ({
  current: historyStore.filters.page,
  pageSize: historyStore.filters.page_size,
  total: historyStore.total,
  showSizeChanger: true,
  showTotal: (total: number) => `共 ${total} 条`,
  pageSizeOptions: ['10', '20', '50'],
}))

const dateRangeValue = computed(() => {
  if (historyStore.filters.date_from && historyStore.filters.date_to) {
    return [historyStore.filters.date_from, historyStore.filters.date_to]
  }
  return null
})

function classificationColor(classification: string): string {
  const map: Record<string, string> = { hot: 'red', warm: 'orange', unknown: 'default' }
  return map[classification] || 'default'
}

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

function handleDateRangeChange(dates: [Dayjs, Dayjs] | null) {
  if (dates && dates[0] && dates[1]) {
    historyStore.updateFilters({
      date_from: dates[0].format('YYYY-MM-DD'),
      date_to: dates[1].format('YYYY-MM-DD'),
    })
  } else {
    historyStore.updateFilters({ date_from: null, date_to: null })
  }
}

function handleTableChange(pagination: any) {
  historyStore.changePage(pagination.current, pagination.pageSize)
}

function handleExpand(expanded: boolean, record: any) {
  if (expanded) {
    expandedRowKeys.value.push(record.id)
    historyStore.loadTopicDetail(record.id)
  } else {
    expandedRowKeys.value = expandedRowKeys.value.filter(k => k !== record.id)
  }
}

function navigateToTrace(topicId: number) {
  router.push({ name: 'trace-detail', params: { id: String(topicId) } })
}

onMounted(() => {
  historyStore.loadTopics()
})
</script>
```

**关键设计要点：**
- 复用 Topics list API（`fetchTopics`），通过 `useHistoryStore` 中的 filters 控制
- 默认排序 `created_at desc`（历史记录按时间倒序）
- 筛选栏比候选话题页简化：去掉分类筛选和排序切换（历史记录固定按时间排序）
- 行展开复用 `TopicExpandRow` 组件（与候选话题页一致）
- "查看链路"按钮导航到 `/history/trace/:id`
- `onMounted` 自动加载第一页数据

**验证：**
- TypeScript 编译无报错
- `npm run build` 成功

### Task 6: 创建 TraceDetailView 全链路详情页 [AC-6, AC-7, AC-8, AC-9, AC-10]

6.1. 创建 `web/src/views/TraceDetailView.vue`：

```vue
<template>
  <div>
    <!-- Back navigation -->
    <a-page-header
      title="全链路详情"
      @back="router.back()"
      style="padding: 0; margin-bottom: 16px"
    />

    <!-- Error alert -->
    <a-alert
      v-if="historyStore.traceError"
      type="error"
      :message="historyStore.traceError"
      show-icon
      style="margin-bottom: 16px"
    >
      <template #action>
        <a-button size="small" @click="loadTrace()">重试</a-button>
      </template>
    </a-alert>

    <a-spin :spinning="historyStore.traceLoading">
      <template v-if="historyStore.traceData">
        <!-- Topic header info card -->
        <a-card size="small" style="margin-bottom: 16px">
          <a-descriptions :column="4" size="small">
            <a-descriptions-item label="话题 ID">
              #{{ historyStore.traceData.topic_id }}
            </a-descriptions-item>
            <a-descriptions-item label="评分">
              <a-typography-text strong>
                {{ historyStore.traceData.consensus_score.toFixed(1) }}
              </a-typography-text>
            </a-descriptions-item>
            <a-descriptions-item label="分类">
              <a-tag :color="classificationColor(historyStore.traceData.classification)">
                {{ historyStore.traceData.classification }}
              </a-tag>
            </a-descriptions-item>
            <a-descriptions-item label="状态">
              <a-tag :color="statusColor(historyStore.traceData.status)">
                {{ statusLabel(historyStore.traceData.status) }}
              </a-tag>
            </a-descriptions-item>
            <a-descriptions-item label="创建时间">
              {{ formatTime(historyStore.traceData.created_at) }}
            </a-descriptions-item>
            <a-descriptions-item label="来源数">
              {{ historyStore.traceData.raw_contents.length }}
            </a-descriptions-item>
            <a-descriptions-item label="处理阶段数">
              {{ historyStore.traceData.stages.length }}
            </a-descriptions-item>
            <a-descriptions-item label="素材数">
              {{ historyStore.traceData.materials.length }}
            </a-descriptions-item>
          </a-descriptions>
        </a-card>

        <!-- Trace timeline -->
        <a-card title="处理链路" size="small">
          <TraceTimeline :trace="historyStore.traceData" />
        </a-card>
      </template>
    </a-spin>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useHistoryStore } from '@/stores/history'
import TraceTimeline from '@/components/TraceTimeline.vue'

const props = defineProps<{ id: string }>()
const router = useRouter()
const historyStore = useHistoryStore()

function classificationColor(classification: string): string {
  const map: Record<string, string> = { hot: 'red', warm: 'orange', unknown: 'default' }
  return map[classification] || 'default'
}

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

function loadTrace() {
  const topicId = Number(props.id)
  if (!isNaN(topicId)) {
    historyStore.loadTopicTrace(topicId)
  }
}

onMounted(() => {
  loadTrace()
})

onUnmounted(() => {
  historyStore.resetTrace()
})
</script>
```

**关键设计要点：**
- 使用 `a-page-header` 提供返回导航（`router.back()` 返回历史列表）
- 头部信息卡片展示话题基本信息：ID、评分、分类、状态、创建时间、来源数、阶段数、素材数
- 主体使用 `TraceTimeline` 组件渲染全链路时间线
- `onUnmounted` 中调用 `resetTrace()` 清理 trace 数据和 rc trace 缓存
- `props.id` 从路由参数获取（`props: true` 配置）
- 错误状态支持重试

**验证：**
- TypeScript 编译无报错
- `npm run build` 成功

### Task 7: 注册路由 [AC-14]

7.1. 在 `web/src/router/index.ts` 中新增路由：

在 history 路由后面添加 trace-detail 路由：

```typescript
{
  path: '/history/trace/:id',
  name: 'trace-detail',
  component: () => import('@/views/TraceDetailView.vue'),
  props: true,
},
```

**注意：** 该路由必须在 `/history` 之后定义（或由于 path 更具体，Vue Router 会正确匹配）。

**验证：**
- 访问 `/history/trace/1` 能正确加载 TraceDetailView
- `/history` 仍正确加载 HistoryView

### Task 8: 端到端验证

8.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

8.2. 浏览器访问 `http://localhost:5173/history`，验证：
  - 页面显示"历史记录"标题
  - 筛选栏展示：状态下拉、时间范围选择器
  - 表格显示话题数据（或空数据时显示空状态）
  - 切换状态筛选后表格数据刷新
  - 选择时间范围后表格数据刷新
  - 点击分页器切换页码
  - 点击表格行展开详情面板（复用 TopicExpandRow）
  - 点击"查看链路"跳转到全链路详情页

8.3. 浏览器访问 `http://localhost:5173/history/trace/{id}`（替换为实际话题 ID），验证：
  - 页面显示返回导航按钮
  - 头部信息卡片展示话题基本信息
  - Timeline 展示处理链路各阶段
  - 各阶段展示详细数据
  - 抓取阶段的原始内容支持"追溯"展开
  - 点击返回按钮能回到历史列表

8.4. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

8.5. 验证前端构建：
  - `cd web && npm run build` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 5.1 的 Trace API 和 Story 3.1 的 Topics API
2. **复用 Topics API：** 历史记录列表直接调用 `GET /api/v1/topics`（list_topics 已支持时间/状态筛选），不新建后端 API
3. **前端 API 层隔离：** 通过 `web/src/api/topics.ts` 调用 API，不在组件中直接调用 axios
4. **Pinia store 模式：** 遵循 `useTopicsStore` 和 `useDashboardStore` 的 loading/error 模式
5. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
6. **不做过度定制：** 使用 Ant Design Vue 默认样式，不自定义 CSS 主题
7. **代码注释使用英文**
8. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`

### 已有后端 API 接口

| 端点 | 方法 | 说明 | 来源 Story |
|------|------|------|-----------|
| `/api/v1/topics` | GET | 话题列表（分页+筛选+排序） | Story 3.1 |
| `/api/v1/topics/{id}` | GET | 话题详情 | Story 3.1 |
| `/api/v1/topics/{id}/trace` | GET | 全链路追踪 | Story 5.1 |
| `/api/v1/raw-contents/{id}/trace` | GET | 原始内容归属追溯 | Story 5.1 |

**Topics List API Query Params（历史记录页使用）：**
- `page` (int, default 1) — 页码
- `page_size` (int, default 20, max 100) — 每页条数
- `status` (string, optional) — 状态筛选：scored, classified, selected, processing, completed
- `sort_by` (string, default "consensus_score") — 排序字段，历史记录使用 created_at
- `sort_order` (string, default "desc") — 排序方向
- `date_from` (datetime, optional) — 创建时间起始
- `date_to` (datetime, optional) — 创建时间截止

**TopicTrace 响应结构：**
- `topic_id` (int) — 话题 ID
- `consensus_score` (float) — 综合评分
- `classification` (string) — hot / warm / unknown
- `status` (string) — 话题状态
- `created_at` (datetime) — 创建时间
- `raw_contents` (TraceRawContentItem[]) — 关联的原始内容列表
- `stages` (TraceStage[]) — 处理阶段列表（fetch/dedup/cluster/score/classify/material）
- `materials` (TraceMaterialItem[]) — 关联的素材列表

**TraceStage 结构：**
- `stage` (string) — 阶段名
- `timestamp` (datetime | null) — 阶段最早事件时间
- `summary` (dict) — 阶段特定的汇总数据
- `events` (TraceEvent[]) — 该阶段的事件列表

**各阶段 summary 结构：**
- fetch: `{ source_count: int }`
- dedup: `{ deduplicated_count: int, reasons: string[] }`
- cluster: `{ raw_content_count: int, cluster_batch_ids: string[] }`
- score: `{ consensus_score: float, heat_signals: dict, score_event_count: int }`
- classify: `{ classification: string, consensus_score: float }`
- material: `{ material_count: int }`

**RawContentTrace 响应结构：**
- `id` (int) — 原始内容 ID
- `title` (string) — 标题
- `url` (string) — URL
- `status` (string) — 状态
- `source_name` (string) — 来源名称
- `source_type` (string) — 来源类型
- `fetched_at` (datetime) — 抓取时间
- `events` (TraceEvent[]) — 事件列表
- `topic_id` (int | null) — 归属话题 ID
- `topic_title` (string | null) — 归属话题标题
- `dedup_canonical_id` (int | null) — 去重 canonical ID

### 前端代码模式参照（已建立的模式）

**API 调用层模式：** `web/src/api/topics.ts`（已有 fetchTopics、fetchTopicDetail）
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/topics.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T | null>(null)` 数据、`ref(false)` loading、`ref<string | null>(null)` error
- `catch (e: unknown)` + `e instanceof Error ? e.message : 'fallback'`

**TypeScript 类型模式：** `web/src/types/topic.ts`
- export interface，字段名 snake_case
- 日期时间字段用 `string`（JSON ISO 字符串）

**页面组件模式：** `web/src/views/TopicsView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法加载数据
- `a-alert v-if error` 错误展示 + 重试按钮
- 筛选栏 + 表格 + 行展开的标准结构

**组件库使用：** Ant Design Vue 4.x
- Table, Tag, Button, Spin, Alert, Space, Typography, Card, Select, RangePicker, Descriptions, Timeline, PageHeader
- @ant-design/icons-vue（CloudDownloadOutlined, CopyOutlined, ClusterOutlined, StarOutlined, TagOutlined, FileTextOutlined）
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

### Timeline 阶段颜色映射

| 阶段 | 颜色 | 图标 |
|------|------|------|
| fetch | blue | CloudDownloadOutlined |
| dedup | cyan | CopyOutlined |
| cluster | purple | ClusterOutlined |
| score | orange | StarOutlined |
| classify | green | TagOutlined |
| material | #1677ff | FileTextOutlined |

### 评分信号显示名称映射

| 信号 key | 中文显示 |
|----------|---------|
| source_diversity | 来源多样性 |
| freshness | 时效性 |
| engagement | 参与度 |
| content_quality | 内容质量 |
| topic_relevance | 话题相关性 |

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Table, Tag, Button, Spin, Alert, Space, Typography, Card, Select, RangePicker, Descriptions, Timeline, PageHeader）
- @ant-design/icons-vue（CloudDownloadOutlined, CopyOutlined, ClusterOutlined, StarOutlined, TagOutlined, FileTextOutlined）
- axios（通过 apiClient 封装）
- dayjs（Ant Design Vue 的日期选择器依赖 dayjs）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证：历史列表筛选联动、分页、行展开、查看链路导航、Timeline 展示、原始内容追溯展开、返回导航

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── topic.ts                    # 修改：新增 Trace 相关 TypeScript 类型
├── api/
│   └── topics.ts                   # 修改：新增 fetchTopicTrace、fetchRawContentTrace
├── stores/
│   └── history.ts                  # 新增：useHistoryStore（列表+筛选+trace+rc trace）
├── components/
│   └── TraceTimeline.vue           # 新增：全链路时间线组件
├── views/
│   ├── HistoryView.vue             # 修改：从占位页面替换为完整实现
│   └── TraceDetailView.vue         # 新增：全链路详情页
├── router/
│   └── index.ts                    # 修改：新增 /history/trace/:id 路由
```

不修改后端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 5 > Story 5.2
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 3（历史数据回溯与调试）
- Story 5.1：`_bmad-output/implementation-artifacts/5-1-topic-trace-service-and-api.md` — Trace API 接口定义、schema 定义、数据库表结构
- Story 3.1：`_bmad-output/implementation-artifacts/3-1-topic-service-and-api.md` — Topics API（list_topics 含时间/状态筛选）
- Story 3.2：`_bmad-output/implementation-artifacts/3-2-candidate-topics-list-page.md` — 前端模式参照（TypeScript 类型、API 层、Pinia store、TopicsView 页面、TopicExpandRow 组件）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Testing Rules
- 现有代码参考：
  - `src/api/routers/topics.py` — 后端 Topics API 和 Trace API
  - `src/api/routers/raw_contents.py` — 后端 Raw Contents Trace API
  - `src/schemas/topic.py` — 后端 Pydantic schema 定义（TopicTrace、RawContentTrace 等）
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/api/topics.ts` — 已有 Topics API 调用函数
  - `web/src/stores/topics.ts` — Pinia store 模式参照
  - `web/src/stores/dashboard.ts` — Pinia store 模式参照
  - `web/src/types/topic.ts` — 已有 Topic TypeScript 类型
  - `web/src/views/TopicsView.vue` — 列表页实现模式参照
  - `web/src/views/MaterialDetailView.vue` — 详情页实现模式参照（PageHeader、onUnmounted 清理）
  - `web/src/components/TopicExpandRow.vue` — 展开行组件（历史列表复用）
  - `web/src/router/index.ts` — 路由配置参照
