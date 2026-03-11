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

    <!-- Main table -->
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
  </div>
</template>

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
