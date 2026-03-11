<template>
  <div>
    <a-typography-title :level="3">管道控制台</a-typography-title>
    <a-spin :spinning="pipelineStore.loading">
      <a-alert
        v-if="pipelineStore.error"
        type="error"
        :message="pipelineStore.error"
        show-icon
        style="margin-bottom: 16px"
      >
        <template #action>
          <a-button size="small" @click="pipelineStore.loadStatus()">重试</a-button>
        </template>
      </a-alert>

      <template v-if="pipelineStore.pipelineStatus">
        <PipelineSteps
          :steps="pipelineStore.pipelineStatus.steps"
          :expanded-logs="pipelineStore.expandedLogs"
          @run="handleRun"
          @expand="handleExpand"
        />

        <!-- All completed banner -->
        <a-alert
          v-if="pipelineStore.allCompleted"
          type="success"
          show-icon
          style="margin-top: 16px; max-width: 800px"
        >
          <template #message>
            今日处理完成
            <a-button type="link" size="small" @click="router.push('/topics')">
              前往候选列表
            </a-button>
          </template>
        </a-alert>
      </template>
    </a-spin>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { usePipelineStore } from '@/stores/pipeline'
import PipelineSteps from '@/components/PipelineSteps.vue'

const router = useRouter()
const pipelineStore = usePipelineStore()

function handleRun(stepName: string) {
  pipelineStore.triggerStep(stepName)
}

function handleExpand(stepName: string) {
  pipelineStore.loadStepLogs(stepName)
}

onMounted(() => {
  pipelineStore.loadStatus()
})

onUnmounted(() => {
  pipelineStore.stopPolling()
})
</script>
