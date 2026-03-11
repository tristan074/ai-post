<template>
  <div>
    <a-typography-title :level="3">历史记录</a-typography-title>

    <!-- Error alert -->
    <a-alert
      v-if="historyStore.error"
      type="error"
      :message="historyStore.error"
      show-icon
      style="margin-bottom: 16px"
    >
      <template #action>
        <a-button size="small" @click="historyStore.loadTopics()">重试</a-button>
      </template>
    </a-alert>

    <!-- Filter bar -->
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

    <!-- Main table -->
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
  </div>
</template>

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
