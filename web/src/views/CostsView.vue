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
