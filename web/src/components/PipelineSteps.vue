<template>
  <div class="pipeline-steps">
    <div v-for="(step, index) in steps" :key="step.step_name" class="step-card">
      <!-- Step indicator line -->
      <div class="step-indicator">
        <div class="step-dot" :class="step.status" />
        <div v-if="index < steps.length - 1" class="step-line" />
      </div>

      <!-- Step content -->
      <div class="step-content">
        <a-card size="small" :bordered="true">
          <template #title>
            <span>{{ index + 1 }}. {{ stepLabel(step.step_name) }}</span>
            <a-tag :color="statusTagColor(step.status)" style="margin-left: 8px">
              {{ statusTagText(step.status) }}
            </a-tag>
            <LoadingOutlined v-if="step.status === 'running'" style="margin-left: 4px" />
          </template>

          <template #extra>
            <a-button
              v-if="step.status === 'idle' || step.status === 'completed'"
              type="primary"
              size="small"
              @click="$emit('run', step.step_name)"
            >
              执行
            </a-button>
            <a-button v-else-if="step.status === 'running'" size="small" disabled loading>
              执行中
            </a-button>
            <a-space v-else-if="step.status === 'failed'">
              <a-button
                type="primary"
                danger
                size="small"
                @click="$emit('run', step.step_name)"
              >
                重试
              </a-button>
            </a-space>
          </template>

          <!-- Body: running indicator -->
          <div v-if="step.status === 'running'" style="text-align: center; padding: 8px 0">
            <a-spin />
            <div style="margin-top: 8px; color: #6b7280">执行中...</div>
          </div>

          <!-- Body: completed result stats -->
          <div v-else-if="step.status === 'completed' && step.result">
            <a-space :size="16">
              <a-typography-text>处理 {{ step.result.processed }} 条</a-typography-text>
              <a-typography-text type="secondary"
                >跳过 {{ step.result.skipped }}</a-typography-text
              >
              <a-typography-text v-if="step.result.failed > 0" type="danger"
                >失败 {{ step.result.failed }}</a-typography-text
              >
              <a-typography-text type="success"
                >新增 {{ step.result.created }}</a-typography-text
              >
            </a-space>
            <div style="margin-top: 4px">
              <a-typography-text type="secondary" style="font-size: 12px">
                耗时 {{ step.result.duration_seconds }}s
              </a-typography-text>
            </div>
          </div>

          <!-- Body: failed error message -->
          <div v-else-if="step.status === 'failed'">
            <a-typography-text type="danger">
              {{ step.result?.error_message || step.error || '未知错误' }}
            </a-typography-text>
          </div>

          <!-- Body: idle -->
          <div v-else>
            <a-typography-text type="secondary">等待执行</a-typography-text>
          </div>

          <!-- Expandable details -->
          <div
            v-if="step.status === 'completed' || step.status === 'failed'"
            style="margin-top: 8px"
          >
            <a-button
              type="link"
              size="small"
              style="padding: 0"
              @click="toggleExpand(step.step_name)"
            >
              {{ isExpanded(step.step_name) ? '收起' : '查看详情' }}
            </a-button>
            <div v-if="isExpanded(step.step_name)" style="margin-top: 8px">
              <a-spin v-if="!expandedLogs[step.step_name]" size="small" />
              <div v-else>
                <a-descriptions :column="2" size="small" bordered>
                  <a-descriptions-item label="开始时间">
                    {{ formatTime(expandedLogs[step.step_name]!.started_at) }}
                  </a-descriptions-item>
                  <a-descriptions-item label="结束时间">
                    {{ formatTime(expandedLogs[step.step_name]!.finished_at) }}
                  </a-descriptions-item>
                </a-descriptions>
                <div
                  v-if="expandedLogs[step.step_name]?.result?.details"
                  style="margin-top: 8px"
                >
                  <a-typography-text strong style="font-size: 12px"
                    >详细数据：</a-typography-text
                  >
                  <pre
                    style="
                      font-size: 12px;
                      background: #f5f5f5;
                      padding: 8px;
                      border-radius: 4px;
                      margin-top: 4px;
                    "
                    >{{
                      JSON.stringify(expandedLogs[step.step_name]!.result!.details, null, 2)
                    }}</pre
                  >
                </div>
                <div
                  v-if="expandedLogs[step.step_name]?.result?.error_message"
                  style="margin-top: 8px"
                >
                  <a-alert
                    type="error"
                    :message="expandedLogs[step.step_name]!.result!.error_message"
                  />
                </div>
              </div>
            </div>
          </div>
        </a-card>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { LoadingOutlined } from '@ant-design/icons-vue'
import type { StepStatus } from '@/types/pipeline'

defineProps<{
  steps: StepStatus[]
  expandedLogs: Record<string, StepStatus | null>
}>()

const emit = defineEmits<{
  (e: 'run', stepName: string): void
  (e: 'expand', stepName: string): void
}>()

// Step display name mapping
const STEP_LABELS: Record<string, string> = {
  fetch_rss: '内容获取（RSS）',
  fetch_hn: '内容获取（HN）',
  dedup: '去重',
  cluster: '聚类',
  score: '评分',
  summarize: '摘要',
  classify: '分类',
}

// Internal expanded state tracking
const expandedSet = ref<Set<string>>(new Set())

function stepLabel(stepName: string): string {
  return STEP_LABELS[stepName] || stepName
}

function statusTagColor(status: string): string | undefined {
  switch (status) {
    case 'running':
      return 'processing'
    case 'completed':
      return 'success'
    case 'failed':
      return 'error'
    default:
      return undefined
  }
}

function statusTagText(status: string): string {
  switch (status) {
    case 'running':
      return '执行中'
    case 'completed':
      return '成功'
    case 'failed':
      return '失败'
    default:
      return '未执行'
  }
}

function formatTime(isoString: string | null): string {
  if (!isoString) return '-'
  return new Date(isoString).toLocaleString('zh-CN')
}

function isExpanded(stepName: string): boolean {
  return expandedSet.value.has(stepName)
}

function toggleExpand(stepName: string) {
  if (expandedSet.value.has(stepName)) {
    expandedSet.value.delete(stepName)
  } else {
    expandedSet.value.add(stepName)
    // Emit expand event to trigger log loading on first expand
    emit('expand', stepName)
  }
}
</script>

<style scoped>
.pipeline-steps {
  max-width: 800px;
}
.step-card {
  display: flex;
  position: relative;
}
.step-indicator {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 24px;
  margin-right: 12px;
}
.step-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #d9d9d9;
  margin-top: 14px;
  flex-shrink: 0;
}
.step-dot.running {
  background: #1890ff;
}
.step-dot.completed {
  background: #52c41a;
}
.step-dot.failed {
  background: #ff4d4f;
}
.step-line {
  width: 2px;
  flex: 1;
  background: #e5e7eb;
}
.step-content {
  flex: 1;
  margin-bottom: 8px;
}
</style>
