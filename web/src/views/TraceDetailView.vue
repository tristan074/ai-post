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
