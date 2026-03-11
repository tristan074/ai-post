<template>
  <div>
    <!-- Back navigation -->
    <a-page-header
      title="素材详情"
      @back="router.back()"
      style="padding: 0; margin-bottom: 16px"
    />

    <!-- Error alert -->
    <a-alert
      v-if="materialsStore.error"
      type="error"
      :message="materialsStore.error"
      show-icon
      style="margin-bottom: 16px"
    />

    <a-spin :spinning="materialsStore.loading">
      <template v-if="materialsStore.materialDetail">
        <a-row :gutter="24">
          <!-- Left: Content area (~65%) -->
          <a-col :span="16">
            <!-- Translated content card -->
            <a-card size="small" style="margin-bottom: 16px">
              <template #title>
                <div style="display: flex; justify-content: space-between; align-items: center">
                  <span>翻译内容</span>
                  <a-button
                    v-if="!materialsStore.isEditing && materialsStore.materialDetail.content_translated"
                    type="link"
                    size="small"
                    @click="materialsStore.startEditing()"
                  >
                    编辑
                  </a-button>
                </div>
              </template>
              <div v-if="materialsStore.isEditing">
                <a-textarea
                  v-model:value="materialsStore.editingContent"
                  :auto-size="{ minRows: 6, maxRows: 20 }"
                  style="line-height: 1.8"
                />
              </div>
              <div v-else-if="materialsStore.materialDetail.content_translated">
                <div style="white-space: pre-wrap; line-height: 1.8">
                  {{ materialsStore.materialDetail.content_translated }}
                </div>
              </div>
              <a-empty v-else description="暂无翻译内容" />
            </a-card>

            <!-- SEO titles card -->
            <a-card title="候选标题" size="small" style="margin-bottom: 16px">
              <template v-if="materialsStore.isEditing && materialsStore.editingTitles && materialsStore.editingTitles.length > 0">
                <div
                  v-for="(title, index) in materialsStore.editingTitles"
                  :key="index"
                  style="margin-bottom: 8px; display: flex; align-items: center; gap: 8px"
                >
                  <span style="flex-shrink: 0; color: #6b7280">{{ index + 1 }}.</span>
                  <a-input
                    :value="title"
                    @update:value="(val: string) => materialsStore.updateEditingTitle(index, val)"
                    style="flex: 1"
                  />
                </div>
              </template>
              <template v-else-if="materialsStore.materialDetail.seo_titles && materialsStore.materialDetail.seo_titles.length > 0">
                <ol style="margin: 0; padding-left: 20px">
                  <li
                    v-for="(title, index) in materialsStore.materialDetail.seo_titles"
                    :key="index"
                    style="margin-bottom: 8px; line-height: 1.6"
                  >
                    {{ title }}
                  </li>
                </ol>
              </template>
              <a-empty v-else description="暂无候选标题" />
            </a-card>

            <!-- Images preview card -->
            <a-card title="配图预览" size="small" style="margin-bottom: 16px">
              <template
                v-if="
                  materialsStore.materialDetail.images &&
                  materialsStore.materialDetail.images.length > 0
                "
              >
                <div style="margin-bottom: 8px">
                  <a-typography-text type="secondary">
                    共 {{ materialsStore.materialDetail.images.length }} 张配图
                  </a-typography-text>
                </div>
                <a-image-preview-group>
                  <a-space :size="8" wrap>
                    <a-image
                      v-for="(img, index) in materialsStore.materialDetail.images"
                      :key="index"
                      :src="img.original_url"
                      :width="120"
                      :height="120"
                      style="object-fit: cover; border-radius: 4px"
                    />
                  </a-space>
                </a-image-preview-group>
              </template>
              <a-empty v-else description="暂无配图" />
            </a-card>

            <!-- Save/Cancel bar (only visible when editing) -->
            <a-card
              v-if="materialsStore.hasUnsavedChanges"
              size="small"
              style="margin-bottom: 16px; border-color: #0d9488"
            >
              <div style="display: flex; justify-content: flex-end; gap: 8px">
                <a-button @click="materialsStore.cancelEditing()">
                  取消
                </a-button>
                <a-button
                  type="primary"
                  :loading="materialsStore.saving"
                  @click="materialsStore.saveChanges()"
                >
                  保存修改
                </a-button>
              </div>
            </a-card>

            <!-- Action buttons row -->
            <a-card size="small">
              <a-space :size="12" wrap>
                <!-- Trigger translate -->
                <span>
                  <a-button
                    :loading="isStepRunning('translate')"
                    :disabled="!!materialsStore.materialDetail.content_translated"
                    size="small"
                    @click="materialsStore.triggerTranslate()"
                  >
                    触发翻译
                  </a-button>
                  <a-tag :color="stepStatusColor('translate')" style="margin-left: 4px">
                    {{ stepStatusLabel('translate') }}
                  </a-tag>
                </span>

                <!-- Trigger SEO titles -->
                <span>
                  <a-button
                    :loading="isStepRunning('seo_titles')"
                    :disabled="!materialsStore.materialDetail.content_translated"
                    size="small"
                    @click="materialsStore.triggerSeoTitlesAction()"
                  >
                    触发标题生成
                  </a-button>
                  <a-tag :color="stepStatusColor('seo_titles')" style="margin-left: 4px">
                    {{ stepStatusLabel('seo_titles') }}
                  </a-tag>
                </span>

                <!-- Trigger extract images -->
                <span>
                  <a-button
                    :loading="isStepRunning('extract_images')"
                    :disabled="!materialsStore.materialDetail.content_translated"
                    size="small"
                    @click="materialsStore.triggerExtractImagesAction()"
                  >
                    触发配图提取
                  </a-button>
                  <a-tag :color="stepStatusColor('extract_images')" style="margin-left: 4px">
                    {{ stepStatusLabel('extract_images') }}
                  </a-tag>
                </span>

                <!-- Trigger density check -->
                <span>
                  <a-button
                    :loading="isStepRunning('density_check')"
                    :disabled="!materialsStore.materialDetail.content_translated"
                    size="small"
                    @click="materialsStore.triggerDensityCheckAction()"
                  >
                    触发浓度检测
                  </a-button>
                  <a-tag :color="stepStatusColor('density_check')" style="margin-left: 4px">
                    {{ stepStatusLabel('density_check') }}
                  </a-tag>
                </span>
              </a-space>
            </a-card>
          </a-col>

          <!-- Right: Sidebar (~35%) -->
          <a-col :span="8">
            <!-- Topic info card -->
            <a-card title="话题来源" size="small" style="margin-bottom: 16px">
              <template v-if="materialsStore.materialDetail.topic">
                <a-descriptions :column="1" size="small">
                  <a-descriptions-item label="评分">
                    <a-typography-text strong>
                      {{ materialsStore.materialDetail.topic.consensus_score.toFixed(1) }}
                    </a-typography-text>
                  </a-descriptions-item>
                  <a-descriptions-item label="分类">
                    <a-tag
                      :color="
                        classificationColor(
                          materialsStore.materialDetail.topic.classification,
                        )
                      "
                    >
                      {{ materialsStore.materialDetail.topic.classification }}
                    </a-tag>
                  </a-descriptions-item>
                  <a-descriptions-item label="来源数">
                    {{ materialsStore.materialDetail.topic.source_count }}
                  </a-descriptions-item>
                </a-descriptions>

                <!-- Raw contents from topic detail -->
                <template v-if="materialsStore.topicDetail?.raw_contents?.length">
                  <a-divider style="margin: 12px 0" />
                  <a-typography-text strong style="font-size: 12px">
                    来源列表：
                  </a-typography-text>
                  <div
                    v-for="rc in materialsStore.topicDetail.raw_contents"
                    :key="rc.id"
                    style="
                      margin-top: 8px;
                      padding: 8px;
                      background: #f9fafb;
                      border-radius: 4px;
                    "
                  >
                    <div>
                      <a-typography-text type="secondary" style="font-size: 12px">
                        {{ rc.source_name }}
                      </a-typography-text>
                    </div>
                    <div>
                      <a
                        :href="rc.url"
                        target="_blank"
                        rel="noopener"
                        style="font-size: 13px"
                      >
                        {{ rc.title }}
                      </a>
                    </div>
                  </div>
                </template>
              </template>
              <a-empty v-else description="无话题信息" />
            </a-card>

            <!-- Heat signals card -->
            <a-card title="评分信号" size="small" style="margin-bottom: 16px">
              <template v-if="materialsStore.topicDetail?.heat_signals">
                <a-descriptions :column="1" size="small">
                  <a-descriptions-item
                    v-for="(value, key) in materialsStore.topicDetail.heat_signals"
                    :key="key"
                    :label="String(key)"
                  >
                    {{ typeof value === 'number' ? value.toFixed(2) : value }}
                  </a-descriptions-item>
                </a-descriptions>
              </template>
              <a-empty v-else description="暂无评分信号" />
            </a-card>

            <!-- AI Density card -->
            <a-card title="AI 浓度评分" size="small" style="margin-bottom: 16px">
              <template v-if="materialsStore.materialDetail.ai_density_score !== null">
                <div style="display: flex; align-items: center; gap: 8px">
                  <a-typography-title :level="3" style="margin: 0">
                    {{ materialsStore.materialDetail.ai_density_score }}
                  </a-typography-title>
                  <a-tag
                    :color="densityColor(materialsStore.materialDetail.ai_density_score)"
                  >
                    {{ densityLabel(materialsStore.materialDetail.ai_density_score) }}
                  </a-tag>
                </div>
              </template>
              <a-empty v-else description="未检测" />
            </a-card>

            <!-- Status & timeline card -->
            <a-card title="处理状态" size="small" style="margin-bottom: 16px">
              <a-descriptions :column="1" size="small">
                <a-descriptions-item label="状态">
                  <a-tag
                    :color="
                      materialStatusColor(materialsStore.materialDetail.status)
                    "
                  >
                    {{ materialStatusLabel(materialsStore.materialDetail.status) }}
                  </a-tag>
                </a-descriptions-item>
                <a-descriptions-item label="平台">
                  {{ materialsStore.materialDetail.platform }}
                </a-descriptions-item>
                <a-descriptions-item label="批次">
                  {{ materialsStore.materialDetail.wave_number }}
                </a-descriptions-item>
                <a-descriptions-item label="创建时间">
                  {{ formatTime(materialsStore.materialDetail.created_at) }}
                </a-descriptions-item>
                <a-descriptions-item label="更新时间">
                  {{ formatTime(materialsStore.materialDetail.updated_at) }}
                </a-descriptions-item>
              </a-descriptions>
            </a-card>
          </a-col>
        </a-row>
      </template>
    </a-spin>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { useRouter, onBeforeRouteLeave } from 'vue-router'
import { useMaterialsStore } from '@/stores/materials'

const props = defineProps<{ id: string }>()
const router = useRouter()
const materialsStore = useMaterialsStore()

// Warn before leaving with unsaved changes (browser navigation)
function handleBeforeUnload(e: BeforeUnloadEvent) {
  if (materialsStore.hasUnsavedChanges) {
    e.preventDefault()
    e.returnValue = ''
  }
}

// Warn before route change with unsaved changes (Vue Router navigation)
onBeforeRouteLeave((_to, _from, next) => {
  if (materialsStore.hasUnsavedChanges) {
    const answer = window.confirm('有未保存的修改，确定离开吗？')
    if (answer) {
      next()
    } else {
      next(false)
    }
  } else {
    next()
  }
})

// Step status helpers
function isStepRunning(step: string): boolean {
  return materialsStore.stepTasks[step]?.status === 'running'
}

function stepStatusColor(step: string): string {
  const task = materialsStore.stepTasks[step]
  if (!task) {
    // Infer from material data
    return inferStepCompleted(step) ? 'success' : 'default'
  }
  const map: Record<string, string> = {
    running: 'processing',
    completed: 'success',
    failed: 'error',
  }
  return map[task.status] || 'default'
}

function stepStatusLabel(step: string): string {
  const task = materialsStore.stepTasks[step]
  if (!task) {
    return inferStepCompleted(step) ? '已完成' : '未执行'
  }
  const map: Record<string, string> = {
    running: '执行中',
    completed: '已完成',
    failed: '失败',
  }
  return map[task.status] || '未执行'
}

function inferStepCompleted(step: string): boolean {
  const m = materialsStore.materialDetail
  if (!m) return false
  switch (step) {
    case 'translate':
      return !!m.content_translated
    case 'seo_titles':
      return !!(m.seo_titles && m.seo_titles.length > 0)
    case 'extract_images':
      return !!(m.images && m.images.length > 0)
    case 'density_check':
      return m.ai_density_score !== null
    default:
      return false
  }
}

// Color helpers
function classificationColor(classification: string): string {
  const map: Record<string, string> = { hot: 'red', warm: 'orange', unknown: 'default' }
  return map[classification] || 'default'
}

function densityColor(score: number): string {
  if (score < 20) return 'success'
  if (score < 50) return 'warning'
  return 'error'
}

function densityLabel(score: number): string {
  if (score < 20) return '低风险'
  if (score < 50) return '中风险'
  return '高风险'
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

onMounted(() => {
  const materialId = Number(props.id)
  if (!isNaN(materialId)) {
    materialsStore.loadMaterialDetail(materialId)
  }
  window.addEventListener('beforeunload', handleBeforeUnload)
})

onUnmounted(() => {
  window.removeEventListener('beforeunload', handleBeforeUnload)
  materialsStore.stopPolling()
  materialsStore.resetState()
})
</script>
