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

<script setup lang="ts">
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
