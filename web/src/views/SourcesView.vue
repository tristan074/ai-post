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

<style scoped>
:deep(.row-warning) {
  background-color: #FFF7ED !important;
}
:deep(.row-warning:hover > td) {
  background-color: #FFEDD5 !important;
}
</style>
