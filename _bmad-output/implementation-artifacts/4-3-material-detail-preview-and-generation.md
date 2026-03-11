# Story 4.3: 素材详情页——预览与生成

Status: done

## Story

As a 运营人员，
I want 在素材详情页查看生成结果，逐步触发翻译/标题/配图/浓度检测，预览完整素材，
So that 掌握每步生成结果并决定是否需要调整。

## Acceptance Criteria

**AC-1: 路由注册**
**Given** 现有 Vue Router 已有 `/materials` 路由
**When** 查看 `web/src/router/index.ts`
**Then** 新增 `/materials/:id` 路由，指向 `MaterialDetailView.vue`，路由名称为 `material-detail`

**AC-2: 左右布局结构**
**Given** 运营人员从候选列表点击进入素材详情页
**When** 页面加载完成
**Then** 页面采用左右布局：左侧内容区（约 65%宽度）+ 右侧元信息侧边栏（约 35%宽度），使用 Ant Design Row/Col 实现

**AC-3: 左侧内容区——翻译文本展示**
**Given** 素材已有翻译文本（`content_translated` 非空）
**When** 查看左侧内容区
**Then** 顶部展示翻译文本大文本块，使用卡片包裹，标题为"翻译内容"

**AC-4: 左侧内容区——候选标题列表**
**Given** 素材已有 SEO 候选标题（`seo_titles` 非空）
**When** 查看左侧内容区
**Then** 翻译文本下方展示候选标题列表，每个标题为独立行，使用有序列表或 Radio 选择形式

**AC-5: 左侧内容区——配图预览**
**Given** 素材已有配图信息（`images` 非空）
**When** 查看左侧内容区
**Then** 候选标题下方展示配图预览区域，显示缩略图（使用 Ant Design Image 组件），展示图片数量

**AC-6: 左侧底部——操作按钮行**
**Given** 素材详情页已加载
**When** 查看左侧内容区底部
**Then** 显示操作按钮行：触发翻译、触发标题生成、触发配图提取、触发浓度检测，每个按钮旁显示该步骤状态标签（未执行/执行中/已完成/失败）

**AC-7: 右侧侧边栏——话题来源信息**
**Given** 素材关联的话题有 raw_contents 数据
**When** 查看右侧侧边栏
**Then** 显示话题来源信息区块：关联的 topic 基本信息（评分、分类）、来源列表（源名称、原文标题、URL 链接）

**AC-8: 右侧侧边栏——评分信号明细**
**Given** 素材关联的话题有 heat_signals 数据
**When** 查看右侧侧边栏
**Then** 显示评分信号明细区块，以键值对形式展示各评分维度和数值

**AC-9: 右侧侧边栏——AI 浓度评分**
**Given** 素材有 ai_density_score 数据
**When** 查看右侧侧边栏
**Then** 显示 AI 浓度评分区块，数值 + 色彩指示（低于 20 绿色，20-50 橙色，50 以上红色）

**AC-10: 右侧侧边栏——处理状态时间线**
**Given** 素材有 status、created_at、updated_at 数据
**When** 查看右侧侧边栏
**Then** 显示处理状态和时间信息（素材状态标签、创建时间、更新时间）

**AC-11: 触发翻译按钮**
**Given** 素材 content_translated 为空
**When** 点击"触发翻译"按钮
**Then** 调用 `POST /api/v1/materials/generate`（topic_ids 包含当前素材的 topic_id），按钮变为加载态

**AC-12: 触发标题生成按钮**
**Given** 素材 content_translated 非空
**When** 点击"触发标题生成"按钮
**Then** 调用 `POST /api/v1/materials/{id}/seo-titles`，按钮变为加载态

**AC-13: 触发配图提取按钮**
**Given** 素材已有翻译内容
**When** 点击"触发配图提取"按钮
**Then** 调用 `POST /api/v1/materials/{id}/extract-images`，按钮变为加载态

**AC-14: 触发浓度检测按钮**
**Given** 素材 content_translated 非空
**When** 点击"触发浓度检测"按钮
**Then** 调用 `POST /api/v1/materials/{id}/density-check`，按钮变为加载态

**AC-15: 轮询状态更新**
**Given** 触发任一后台任务后
**When** 前端每 3 秒轮询 `GET /api/v1/tasks/{task_id}` 或刷新素材详情
**Then** 任务完成后自动停止轮询，页面刷新对应区域内容

**AC-16: TypeScript 类型补充**
**Given** 前端需要 MaterialDetail 等类型
**When** 查看 `web/src/types/material.ts`
**Then** 补充 MaterialDetail、MaterialTopicInfo、MaterialImage 等类型定义，字段与后端 schema 对应（snake_case）

**AC-17: Materials API 补充**
**Given** 前端需要调用素材详情和触发 API
**When** 查看 `web/src/api/materials.ts`
**Then** 补充 `fetchMaterialDetail(id)`、`triggerSeoTitles(id)`、`triggerExtractImages(id)`、`triggerDensityCheck(id)` 函数

**AC-18: Materials Store**
**Given** 前端需要管理素材详情数据和轮询逻辑
**When** 查看 `web/src/stores/materials.ts`
**Then** 定义 `useMaterialsStore`，包含 materialDetail 数据、loading/error 状态、各步骤触发和轮询逻辑

**AC-19: 页面加载初始化**
**Given** 运营人员通过路由参数进入 `/materials/:id`
**When** 页面 mounted
**Then** 自动调用 `GET /api/v1/materials/{id}` 获取素材详情，同时加载关联话题详情

**AC-20: 话题详情额外加载**
**Given** MaterialDetail 中的 topic 字段只有基本信息（id、consensus_score、classification、source_count、summary_zh）
**When** 需要展示话题来源列表和评分信号明细
**Then** 额外调用 `GET /api/v1/topics/{topic_id}` 获取完整话题详情（含 raw_contents、heat_signals）

**AC-21: 导航入口**
**Given** 候选话题列表页操作列
**When** 查看操作列
**Then** 新增"查看详情"链接按钮，点击跳转到 `/materials/:id`（需素材已生成），或在话题状态为 processing/completed 时显示

## Tasks / Subtasks

### Task 1: 补充 Material TypeScript 类型定义 [AC-16]

1.1. 修改 `web/src/types/material.ts`，新增类型：
  ```typescript
  export interface MaterialTopicInfo {
    id: number
    consensus_score: number
    classification: string
    source_count: number
    summary_zh: string | null
  }

  export interface MaterialImage {
    original_url: string
    local_path: string
    filename: string
  }

  export interface MaterialDetail {
    id: number
    topic_id: number
    platform: string
    content_translated: string | null
    seo_titles: string[] | null
    images: MaterialImage[] | null
    ai_density_score: number | null
    personal_comment: string | null
    wave_number: number
    status: string
    created_at: string
    updated_at: string
    topic: MaterialTopicInfo | null
  }
  ```
  - 字段名与后端 `src/schemas/material.py` 的 MaterialDetail 完全对应（snake_case）
  - `images` 数组中每个元素为 `MaterialImage`（原始 URL、本地路径、文件名）
  - 日期时间字段用 `string`（与 topic.ts 一致）
  - 保留已有的 `GenerateMaterialRequest` 和 `MaterialTaskResponse` 不变

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 补充 Materials API 调用函数 [AC-17]

2.1. 修改 `web/src/api/materials.ts`，在已有 `generateMaterials` 函数下方新增：
  ```typescript
  import type {
    MaterialTaskResponse,
    GenerateMaterialRequest,
    MaterialDetail,
  } from '@/types/material'

  export async function fetchMaterialDetail(materialId: number): Promise<MaterialDetail> {
    const response = await apiClient.get<MaterialDetail>(`/materials/${materialId}`)
    return response.data
  }

  export async function triggerSeoTitles(materialId: number): Promise<MaterialTaskResponse> {
    const response = await apiClient.post<MaterialTaskResponse>(
      `/materials/${materialId}/seo-titles`
    )
    return response.data
  }

  export async function triggerExtractImages(materialId: number): Promise<MaterialTaskResponse> {
    const response = await apiClient.post<MaterialTaskResponse>(
      `/materials/${materialId}/extract-images`
    )
    return response.data
  }

  export async function triggerDensityCheck(materialId: number): Promise<MaterialTaskResponse> {
    const response = await apiClient.post<MaterialTaskResponse>(
      `/materials/${materialId}/density-check`
    )
    return response.data
  }
  ```
  - 遵循 `web/src/api/topics.ts` 的模式：import apiClient、返回 response.data
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Materials Store [AC-18, AC-15]

3.1. 创建 `web/src/stores/materials.ts`：
  ```typescript
  import { ref, computed } from 'vue'
  import { defineStore } from 'pinia'
  import type { MaterialDetail } from '@/types/material'
  import type { TopicDetail } from '@/types/topic'
  import {
    fetchMaterialDetail,
    generateMaterials,
    triggerSeoTitles,
    triggerExtractImages,
    triggerDensityCheck,
  } from '@/api/materials'
  import { fetchTopicDetail } from '@/api/topics'

  const POLL_INTERVAL = 3000 // 3 seconds

  export const useMaterialsStore = defineStore('materials', () => {
    const materialDetail = ref<MaterialDetail | null>(null)
    const topicDetail = ref<TopicDetail | null>(null)
    const loading = ref(false)
    const error = ref<string | null>(null)

    // Per-step task tracking: step_name -> { taskId, status }
    const stepTasks = ref<Record<string, { task_id: string; status: string }>>({})

    let pollTimer: ReturnType<typeof setInterval> | null = null

    // Computed: check if any step is running
    const hasRunningStep = computed(() => {
      return Object.values(stepTasks.value).some((t) => t.status === 'running')
    })

    async function loadMaterialDetail(materialId: number) {
      loading.value = true
      error.value = null
      try {
        materialDetail.value = await fetchMaterialDetail(materialId)
        // Also load full topic detail for sidebar
        if (materialDetail.value?.topic_id) {
          await loadTopicDetail(materialDetail.value.topic_id)
        }
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to load material detail'
      } finally {
        loading.value = false
      }
    }

    async function loadTopicDetail(topicId: number) {
      try {
        topicDetail.value = await fetchTopicDetail(topicId)
      } catch (e: unknown) {
        console.error(`[Material Store] Failed to load topic detail: ${topicId}`, e)
      }
    }

    async function refreshMaterialDetail() {
      // Silent refresh without loading flag (for polling)
      if (!materialDetail.value) return
      try {
        materialDetail.value = await fetchMaterialDetail(materialDetail.value.id)
      } catch (e: unknown) {
        console.error('[Material Store] Refresh error', e)
      }
    }

    async function triggerTranslate() {
      if (!materialDetail.value) return
      const stepName = 'translate'
      try {
        const result = await generateMaterials([materialDetail.value.topic_id])
        stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
        startPolling()
      } catch (e: unknown) {
        // Error handled by interceptor
      }
    }

    async function triggerSeoTitlesAction() {
      if (!materialDetail.value) return
      const stepName = 'seo_titles'
      try {
        const result = await triggerSeoTitles(materialDetail.value.id)
        if (result.status === 'already_running') {
          stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
        } else {
          stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
        }
        startPolling()
      } catch (e: unknown) {
        // Error handled by interceptor
      }
    }

    async function triggerExtractImagesAction() {
      if (!materialDetail.value) return
      const stepName = 'extract_images'
      try {
        const result = await triggerExtractImages(materialDetail.value.id)
        stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
        startPolling()
      } catch (e: unknown) {
        // Error handled by interceptor
      }
    }

    async function triggerDensityCheckAction() {
      if (!materialDetail.value) return
      const stepName = 'density_check'
      try {
        const result = await triggerDensityCheck(materialDetail.value.id)
        stepTasks.value[stepName] = { task_id: result.task_id, status: 'running' }
        startPolling()
      } catch (e: unknown) {
        // Error handled by interceptor
      }
    }

    function startPolling() {
      if (pollTimer) return // Already polling
      pollTimer = setInterval(async () => {
        await refreshMaterialDetail()
        // Check if we can stop polling by detecting data changes
        // After refresh, if no step is marked running, stop
        checkAndStopPolling()
      }, POLL_INTERVAL)
    }

    function checkAndStopPolling() {
      // Compare material data to detect completion:
      // If previously empty fields now have data, mark corresponding step as completed
      if (!materialDetail.value) return

      const m = materialDetail.value
      if (stepTasks.value['translate']?.status === 'running' && m.content_translated) {
        stepTasks.value['translate'] = { ...stepTasks.value['translate'], status: 'completed' }
      }
      if (stepTasks.value['seo_titles']?.status === 'running' && m.seo_titles && m.seo_titles.length > 0) {
        stepTasks.value['seo_titles'] = { ...stepTasks.value['seo_titles'], status: 'completed' }
      }
      if (stepTasks.value['extract_images']?.status === 'running' && m.images && m.images.length > 0) {
        stepTasks.value['extract_images'] = { ...stepTasks.value['extract_images'], status: 'completed' }
      }
      if (stepTasks.value['density_check']?.status === 'running' && m.ai_density_score !== null) {
        stepTasks.value['density_check'] = { ...stepTasks.value['density_check'], status: 'completed' }
      }

      // If no step is running anymore, stop polling
      if (!hasRunningStep.value) {
        stopPolling()
      }
    }

    function stopPolling() {
      if (pollTimer) {
        clearInterval(pollTimer)
        pollTimer = null
      }
    }

    function resetState() {
      materialDetail.value = null
      topicDetail.value = null
      loading.value = false
      error.value = null
      stepTasks.value = {}
      stopPolling()
    }

    return {
      materialDetail,
      topicDetail,
      loading,
      error,
      stepTasks,
      hasRunningStep,
      loadMaterialDetail,
      refreshMaterialDetail,
      triggerTranslate,
      triggerSeoTitlesAction,
      triggerExtractImagesAction,
      triggerDensityCheckAction,
      startPolling,
      stopPolling,
      resetState,
    }
  })
  ```

**关键设计要点：**
- `loadMaterialDetail()` 初始加载时带 loading 状态，同时加载关联话题详情
- `refreshMaterialDetail()` 轮询时不设 loading（避免界面闪烁）
- `stepTasks` 追踪每个步骤的任务状态（running/completed），用于按钮状态显示
- `checkAndStopPolling()` 通过检测素材数据变化来推断步骤完成（翻译有了内容、标题有了数据等）
- `startPolling()` 幂等（已有 timer 不重复创建）
- `stopPolling()` 在没有 running 步骤时自动调用
- `resetState()` 在离开页面时清理状态
- 遵循 `usePipelineStore` 的 loading/error/polling 模式

**验证：** TypeScript 编译无报错

### Task 4: 新增路由 `/materials/:id` [AC-1]

4.1. 修改 `web/src/router/index.ts`，在 `/materials` 路由后新增：
  ```typescript
  {
    path: '/materials/:id',
    name: 'material-detail',
    component: () => import('@/views/MaterialDetailView.vue'),
    props: true,
  },
  ```
  - 使用 `props: true` 将路由参数 `id` 作为组件 prop 传入
  - 路由名称 `material-detail` 用于编程式导航

**验证：** TypeScript 编译无报错

### Task 5: 创建 MaterialDetailView 页面组件 [AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-10, AC-11, AC-12, AC-13, AC-14, AC-19, AC-20]

5.1. 创建 `web/src/views/MaterialDetailView.vue`：

**页面结构设计：**

```vue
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
            <a-card title="翻译内容" size="small" style="margin-bottom: 16px">
              <div v-if="materialsStore.materialDetail.content_translated">
                <div style="white-space: pre-wrap; line-height: 1.8">
                  {{ materialsStore.materialDetail.content_translated }}
                </div>
              </div>
              <a-empty v-else description="暂无翻译内容" />
            </a-card>

            <!-- SEO titles card -->
            <a-card title="候选标题" size="small" style="margin-bottom: 16px">
              <template v-if="materialsStore.materialDetail.seo_titles && materialsStore.materialDetail.seo_titles.length > 0">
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
              <template v-if="materialsStore.materialDetail.images && materialsStore.materialDetail.images.length > 0">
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

            <!-- Action buttons row -->
            <a-card size="small">
              <a-space :size="12" wrap>
                <!-- Trigger translate -->
                <span>
                  <a-button
                    :loading="isStepRunning('translate')"
                    :disabled="!!materialsStore.materialDetail.content_translated"
                    @click="materialsStore.triggerTranslate()"
                    size="small"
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
                    @click="materialsStore.triggerSeoTitlesAction()"
                    size="small"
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
                    @click="materialsStore.triggerExtractImagesAction()"
                    size="small"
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
                    @click="materialsStore.triggerDensityCheckAction()"
                    size="small"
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
                    <a-tag :color="classificationColor(materialsStore.materialDetail.topic.classification)">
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
                  <a-typography-text strong style="font-size: 12px">来源列表：</a-typography-text>
                  <div
                    v-for="rc in materialsStore.topicDetail.raw_contents"
                    :key="rc.id"
                    style="margin-top: 8px; padding: 8px; background: #f9fafb; border-radius: 4px"
                  >
                    <div>
                      <a-typography-text type="secondary" style="font-size: 12px">
                        {{ rc.source_name }}
                      </a-typography-text>
                    </div>
                    <div>
                      <a :href="rc.url" target="_blank" rel="noopener" style="font-size: 13px">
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
                  <a-tag :color="densityColor(materialsStore.materialDetail.ai_density_score)">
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
                  <a-tag :color="materialStatusColor(materialsStore.materialDetail.status)">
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
import { useRouter, useRoute } from 'vue-router'
import { useMaterialsStore } from '@/stores/materials'

const props = defineProps<{ id: string }>()
const router = useRouter()
const route = useRoute()
const materialsStore = useMaterialsStore()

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
    case 'translate': return !!m.content_translated
    case 'seo_titles': return !!(m.seo_titles && m.seo_titles.length > 0)
    case 'extract_images': return !!(m.images && m.images.length > 0)
    case 'density_check': return m.ai_density_score !== null
    default: return false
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
})

onUnmounted(() => {
  materialsStore.stopPolling()
  materialsStore.resetState()
})
</script>
```

**关键设计要点：**
- 使用 `a-row/a-col` 的 `span={16, 8}` 实现约 65%/35% 左右布局
- 左侧分为四个内容卡片：翻译内容、候选标题、配图预览、操作按钮行
- 右侧分为四个信息卡片：话题来源、评分信号、AI 浓度评分、处理状态
- 每个操作按钮旁边有对应步骤的状态标签
- `inferStepCompleted()` 根据素材现有数据推断步骤完成状态（页面首次加载时无 stepTasks 记录）
- 配图使用 `a-image-preview-group` + `a-image` 组件，支持点击预览大图
- 路由参数 `id` 作为 string prop 传入，`onMounted` 中转为 number
- `onUnmounted` 停止轮询并重置 store 状态
- 使用 `a-page-header` 提供返回导航

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 6: 修改 TopicsView 添加"查看详情"导航入口 [AC-21]

6.1. 修改 `web/src/views/TopicsView.vue`：

**在 script 中新增 router 引用：**
```typescript
import { useRouter } from 'vue-router'
const router = useRouter()
```

**在操作列模板中，"生成素材"按钮下方新增"查看详情"链接：**
```vue
<!-- Action column (updated) -->
<template v-else-if="column.key === 'action'">
  <a-space :size="4" direction="vertical">
    <a-button
      type="link"
      size="small"
      :disabled="!canGenerate(record.status)"
      :loading="rowGenerating[record.id] || false"
      @click="handleSingleGenerate(record.id)"
    >
      生成素材
    </a-button>
    <a-button
      v-if="record.status === 'processing' || record.status === 'completed'"
      type="link"
      size="small"
      @click="navigateToMaterial(record.id)"
    >
      查看详情
    </a-button>
  </a-space>
</template>
```

**新增导航函数：**
```typescript
async function navigateToMaterial(topicId: number) {
  // Navigate to material detail page
  // We need to find the material_id for this topic
  // For now, navigate to materials list filtered by this topic
  // The material_id is not in the topic list data, so we use
  // a convention: first try to get material for this topic via API
  router.push({ name: 'materials' })
}
```

**注意：** TopicListItem 中不包含 material_id 信息。有两种方案处理：
1. 方案 A：先调用 materials list API 按 topic_id 查询获取 material_id，然后跳转
2. 方案 B：跳转到素材管理列表页，让用户在列表中找到对应素材

考虑到当前后端 materials list API 没有 `topic_id` 筛选参数，采用方案 B 更为简单。但更好的体验是在操作列中直接跳转，因此这里做如下处理：

**实际实现方案：**
在 TopicsView 的行展开详情中，如果话题状态为 processing/completed，展开面板中也显示"前往素材详情"链接。但由于当前 TopicDetail 不含 material_id，暂时跳转到素材管理列表页。

简化为：操作列"查看详情"按钮跳转到 `/materials` 列表页。后续 Story 可以增加 topic_id 到 material_id 的映射。

```typescript
function navigateToMaterial(_topicId: number) {
  router.push({ name: 'materials' })
}
```

**验证：** TypeScript 编译无报错

### Task 7: 端到端验证

7.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

7.2. 浏览器验证路由：
  - 访问 `http://localhost:5173/materials/1` 能进入素材详情页
  - 无素材时显示错误信息（API 返回 404）

7.3. 有数据时验证：
  - 左侧内容区正确展示翻译文本、候选标题、配图预览
  - 右侧侧边栏正确展示话题来源、评分信号、AI 浓度评分、处理状态
  - 操作按钮可点击，触发后按钮变为加载态
  - 每 3 秒轮询刷新数据，步骤完成后自动停止轮询
  - 步骤状态标签正确更新

7.4. 导航验证：
  - 候选话题列表中 processing/completed 状态的话题行有"查看详情"按钮
  - 点击可跳转

7.5. 验证构建：
  - `cd web && npm run build` 通过
  - 后端 `make test` 通过
  - 后端 `make lint` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 4.1 提供的 Materials API
2. **前端 API 层隔离：** 通过 `web/src/api/materials.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `usePipelineStore` 的 loading/error/polling 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **轮询间隔统一 3 秒：** 在 store 中定义常量 `POLL_INTERVAL = 3000`
6. **不做过度定制：** 使用 Ant Design Vue 默认样式，不自定义 CSS 主题
7. **代码注释使用英文**
8. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`

### 已有后端 API 接口（Story 4.1 已实现）

| 端点 | 方法 | 说明 | 响应类型 |
|------|------|------|---------|
| `/api/v1/materials/{id}` | GET | 获取素材详情 | `MaterialDetail` |
| `/api/v1/materials/generate` | POST | 批量触发素材生成（翻译） | `MaterialTaskResponse` |
| `/api/v1/materials/{id}/seo-titles` | POST | 触发 SEO 标题生成 | `MaterialTaskResponse` |
| `/api/v1/materials/{id}/extract-images` | POST | 触发配图提取 | `MaterialTaskResponse` |
| `/api/v1/materials/{id}/density-check` | POST | 触发浓度检测 | `MaterialTaskResponse` |
| `/api/v1/topics/{id}` | GET | 获取话题详情（含 raw_contents、heat_signals） | `TopicDetail` |

**MaterialDetail 字段说明：**
- `id` (int) — 素材主键
- `topic_id` (int) — 关联话题 ID
- `platform` (string) — "wechat" 或 "douyin"
- `content_translated` (string | null) — 翻译后的中文内容
- `seo_titles` (string[] | null) — SEO 候选标题列表
- `images` (object[] | null) — 配图信息（`{original_url, local_path, filename}`）
- `ai_density_score` (float | null) — AI 浓度评分（0-100）
- `personal_comment` (string | null) — 个人评论
- `wave_number` (int) — 批次号
- `status` (string) — "draft" | "reviewed" | "approved" | "needs_polish" | "published"
- `created_at` (datetime) — 创建时间
- `updated_at` (datetime) — 更新时间
- `topic` (MaterialTopicInfo | null) — 关联话题基本信息（id, consensus_score, classification, source_count, summary_zh）

**MaterialTaskResponse 字段说明：**
- `task_id` (string) — 后台任务 ID
- `status` (string) — "started" 或 "already_running"
- `topic_count` (int | null) — 仅 generate 端点有值

**MaterialTopicInfo 限制：**
- MaterialDetail 中的 `topic` 字段只含基本信息，不含 `raw_contents` 和 `heat_signals`
- 需要额外调用 `GET /api/v1/topics/{topic_id}` 获取完整话题详情
- store 中 `loadTopicDetail()` 在 `loadMaterialDetail()` 成功后自动调用

### 轮询逻辑说明

**轮询状态机：**
```
页面进入 → loadMaterialDetail() → 展示数据 → 无轮询

点击操作按钮 → triggerXxxAction() → API 触发 → stepTasks[step] = "running"
             → startPolling()

轮询中 → refreshMaterialDetail()（不设 loading）
       → checkAndStopPolling()
       → 有 running 步骤? → 是 → 继续轮询
                         → 否 → stopPolling()

页面离开 → onUnmounted() → stopPolling() + resetState()
```

**轮询行为：**
- 轮询 `GET /api/v1/materials/{id}`（刷新素材详情），不使用 task status API
- 通过检测素材数据变化推断步骤完成（如 content_translated 从 null 变为非空 → translate 完成）
- 轮询请求失败不中断轮询（console.error 后继续）
- 轮询间隔 3 秒，使用 `setInterval`

### 前端代码模式参照（已建立的模式）

**API 调用层模式：** `web/src/api/materials.ts`（已有）、`web/src/api/topics.ts`
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/pipeline.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T | null>(null)` 数据、`ref(false)` loading、`ref<string | null>(null)` error
- 轮询 startPolling/stopPolling + `setInterval`
- `catch (e: unknown)` + `e instanceof Error ? e.message : 'fallback'`

**TypeScript 类型模式：** `web/src/types/material.ts`（已有部分）、`web/src/types/topic.ts`
- export interface，字段名 snake_case
- 日期时间字段用 `string`

**页面组件模式：** `web/src/views/PipelineView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `onUnmounted` 中停止轮询
- `a-spin :spinning` 包裹内容
- `a-alert v-if error` 错误展示

**组件库使用：** Ant Design Vue 4.x
- Card, Tag, Button, Spin, Alert, Space, Typography, Descriptions, Row, Col, Image, PageHeader, Empty, Divider
- ConfigProvider 已启用 `compactAlgorithm` 紧凑模式 + `colorPrimary: '#0D9488'` Teal 主色

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Card, Tag, Button, Spin, Alert, Space, Typography, Descriptions, Row, Col, Image, PageHeader, Empty, Divider）
- axios（通过 apiClient 封装）
- vue-router（useRouter, useRoute, props: true）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证：左右布局、内容展示、操作按钮、轮询行为、导航跳转

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── material.ts                  # 修改：补充 MaterialDetail、MaterialTopicInfo、MaterialImage 类型
├── api/
│   └── materials.ts                 # 修改：补充 fetchMaterialDetail、triggerSeoTitles、triggerExtractImages、triggerDensityCheck
├── stores/
│   └── materials.ts                 # 新增：useMaterialsStore（素材详情数据 + 步骤触发 + 轮询逻辑）
├── router/
│   └── index.ts                     # 修改：新增 /materials/:id 路由
├── views/
│   ├── MaterialDetailView.vue       # 新增：素材详情页（左右布局，内容区 + 元信息侧边栏）
│   └── TopicsView.vue               # 修改：操作列新增"查看详情"按钮
```

不修改后端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 4 > Story 4.3
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 2（素材详情页设计）、主内容区+侧边栏元信息布局
- Story 4.1：`_bmad-output/implementation-artifacts/4-1-material-service-and-api.md` — Materials API 定义、MaterialDetail schema、后台任务触发模式
- Story 4.2：`_bmad-output/implementation-artifacts/4-2-topic-selection-and-material-generation.md` — 话题选取入口、MaterialTaskResponse 类型、generateMaterials API
- Story 2.2：`_bmad-output/implementation-artifacts/2-2-pipeline-console-page.md` — 轮询模式参照（3 秒间隔、startPolling/stopPolling、loadStatusSilent）
- Story 3.2：`_bmad-output/implementation-artifacts/3-2-candidate-topics-list-page.md` — TopicsView 现有实现
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack
- 现有代码参考：
  - `web/src/views/TopicsView.vue` — 候选话题页面（本 Story 修改操作列）
  - `web/src/stores/pipeline.ts` — 轮询模式参照（POLL_INTERVAL、startPolling、stopPolling）
  - `web/src/stores/topics.ts` — Store 模式参照
  - `web/src/api/materials.ts` — 已有 generateMaterials 函数（本 Story 扩展）
  - `web/src/api/topics.ts` — fetchTopicDetail 函数（侧边栏话题详情加载）
  - `web/src/types/material.ts` — 已有 MaterialTaskResponse 类型（本 Story 扩展）
  - `web/src/types/topic.ts` — TopicDetail 类型（侧边栏展示）
  - `web/src/api/client.ts` — axios 实例 + 错误拦截模式
  - `web/src/router/index.ts` — 路由配置（本 Story 新增路由）
  - `src/schemas/material.py` — 后端 Pydantic schema（类型对照）
  - `src/api/routers/materials.py` — 后端 Materials Router（API 端点实现）
