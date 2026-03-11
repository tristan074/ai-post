<template>
  <div>
    <a-typography-title :level="3">Dashboard</a-typography-title>
    <a-spin :spinning="dashboardStore.loading">
      <a-alert
        v-if="dashboardStore.error"
        type="error"
        :message="dashboardStore.error"
        show-icon
        style="margin-bottom: 16px"
      >
        <template #action>
          <a-button size="small" @click="dashboardStore.loadDashboard()">重试</a-button>
        </template>
      </a-alert>

      <template v-if="dashboardStore.data">
        <a-row :gutter="16" style="margin-bottom: 16px">
          <!-- Pipeline overview -->
          <a-col :span="12">
            <a-card title="今日概览" size="small">
              <a-statistic
                title="已完成步骤"
                :value="dashboardStore.data.pipeline_overview.completed_steps"
                :suffix="`/ ${dashboardStore.data.pipeline_overview.total_steps}`"
              />
              <div v-if="dashboardStore.data.pipeline_overview.last_run_at" style="margin-top: 8px">
                <a-typography-text type="secondary">
                  最后运行：{{ formatTime(dashboardStore.data.pipeline_overview.last_run_at) }}
                </a-typography-text>
              </div>
              <a-button
                type="link"
                style="padding: 0; margin-top: 12px"
                @click="router.push('/pipeline')"
              >
                继续处理
              </a-button>
            </a-card>
          </a-col>
          <!-- Topic stats -->
          <a-col :span="12">
            <a-card title="候选统计" size="small">
              <a-row :gutter="16">
                <a-col :span="8">
                  <a-statistic title="今日新增" :value="dashboardStore.data.topic_stats.new_today" />
                </a-col>
                <a-col :span="8">
                  <a-statistic title="待处理" :value="dashboardStore.data.topic_stats.pending" />
                </a-col>
                <a-col :span="8">
                  <a-statistic title="已生成素材" :value="dashboardStore.data.topic_stats.materials_generated" />
                </a-col>
              </a-row>
            </a-card>
          </a-col>
        </a-row>

        <a-row :gutter="16">
          <!-- Recent activities -->
          <a-col :span="12">
            <a-card title="最近活动" size="small">
              <template v-if="dashboardStore.data.recent_activities.length > 0">
                <a-timeline>
                  <a-timeline-item v-for="activity in dashboardStore.data.recent_activities" :key="activity.id">
                    <div>
                      [{{ activity.entity_type }}] {{ activity.entity_id }}:
                      {{ activity.from_status ?? '(none)' }} → {{ activity.to_status }}
                    </div>
                    <a-typography-text type="secondary" style="font-size: 12px">
                      {{ formatTime(activity.timestamp) }}
                    </a-typography-text>
                  </a-timeline-item>
                </a-timeline>
              </template>
              <a-typography-text v-else type="secondary">暂无活动记录</a-typography-text>
            </a-card>
          </a-col>
          <!-- Source status -->
          <a-col :span="12">
            <a-card title="消息源状态" size="small">
              <a-statistic
                title="正常 / 总数"
                :value="dashboardStore.data.source_status.healthy_sources"
                :suffix="`/ ${dashboardStore.data.source_status.total_sources}`"
              />
              <div style="margin-top: 12px">
                <a-alert
                  v-if="dashboardStore.data.source_status.unhealthy_sources > 0"
                  type="warning"
                  show-icon
                  :message="`${dashboardStore.data.source_status.unhealthy_sources} 个异常源`"
                  :description="dashboardStore.data.source_status.unhealthy_source_names.join(', ')"
                />
                <a-tag v-else color="success">全部正常</a-tag>
              </div>
            </a-card>
          </a-col>
        </a-row>
      </template>
    </a-spin>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useDashboardStore } from '@/stores/dashboard'

const router = useRouter()
const dashboardStore = useDashboardStore()

function formatTime(isoString: string): string {
  return new Date(isoString).toLocaleString('zh-CN')
}

onMounted(() => {
  dashboardStore.loadDashboard()
})
</script>
