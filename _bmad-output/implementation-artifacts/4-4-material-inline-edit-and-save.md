# Story 4.4: 素材内联编辑与保存

Status: done

## Story

As a 运营人员，
I want 在素材详情页直接编辑翻译文本和标题并保存，
So that 对生成结果不满意时可以手动调整。

## Acceptance Criteria

**AC-1: 翻译文本内联编辑**
**Given** 素材详情页已展示，素材有翻译文本（`content_translated` 非空）
**When** 运营人员点击翻译文本区域的"编辑"按钮
**Then** 文本区域变为 Ant Design `a-textarea` 可编辑状态，显示当前翻译内容，支持自由修改

**AC-2: 候选标题内联编辑**
**Given** 素材详情页已展示，素材有候选标题（`seo_titles` 非空）
**When** 运营人员点击某个标题旁的"编辑"按钮
**Then** 该标题变为 `a-input` 可编辑输入框，可修改标题内容

**AC-3: 编辑状态追踪**
**Given** 运营人员开始编辑翻译文本或标题
**When** 修改了任意内容
**Then** Store 中的 `hasUnsavedChanges` 变为 `true`，页面底部出现"保存修改"和"取消"按钮

**AC-4: 保存修改按钮**
**Given** 有未保存的修改（`hasUnsavedChanges` 为 true）
**When** 运营人员点击"保存修改"按钮
**Then** 调用 `PATCH /api/v1/materials/{id}`，body 包含修改的字段（`content_translated`、`seo_titles`），按钮显示加载态

**AC-5: 保存成功反馈**
**Given** PATCH 请求成功返回
**When** 保存完成
**Then** 显示 Ant Design `message.success("保存成功")` 提示，页面数据刷新为最新值，退出编辑状态

**AC-6: 保存失败处理**
**Given** PATCH 请求失败（网络错误或服务端错误）
**When** 保存失败
**Then** 显示 `message.error` 错误信息，修改内容不丢失，用户可重试

**AC-7: 取消编辑**
**Given** 有未保存的修改
**When** 运营人员点击"取消"按钮
**Then** 恢复为修改前的原始数据，退出编辑状态，`hasUnsavedChanges` 变为 `false`

**AC-8: 离开页面确认提示**
**Given** 有未保存的修改（`hasUnsavedChanges` 为 true）
**When** 运营人员试图离开当前页面（点击侧边栏导航、浏览器后退、关闭标签页）
**Then** 弹出确认提示（"有未保存的修改，确定离开吗？"），确认后离开，取消后留在当前页面

**AC-9: 无修改时不显示按钮**
**Given** 运营人员未修改任何内容，或已保存/取消
**When** 查看页面底部
**Then** 不显示"保存修改"和"取消"按钮

**AC-10: MaterialUpdate 类型补充**
**Given** 前端需要 MaterialUpdate 请求类型
**When** 查看 `web/src/types/material.ts`
**Then** 新增 `MaterialUpdate` 接口，字段与后端 `src/schemas/material.py` 的 `MaterialUpdate` 对应

**AC-11: Materials API 补充 updateMaterial 函数**
**Given** 前端需要调用 PATCH 接口
**When** 查看 `web/src/api/materials.ts`
**Then** 新增 `updateMaterial(materialId, updates)` 函数，调用 `PATCH /api/v1/materials/{materialId}`

**AC-12: Materials Store 编辑状态管理**
**Given** Store 需要管理编辑状态
**When** 查看 `web/src/stores/materials.ts`
**Then** 新增编辑相关状态和方法：`editingContent`、`editingTitles`、`hasUnsavedChanges`、`startEditing()`、`cancelEditing()`、`saveChanges()`

## Tasks / Subtasks

### Task 1: 补充 MaterialUpdate TypeScript 类型 [AC-10]

1.1. 修改 `web/src/types/material.ts`，新增：
  ```typescript
  export interface MaterialUpdate {
    content_translated?: string | null
    seo_titles?: string[] | null
    personal_comment?: string | null
  }
  ```
  - 字段与后端 `src/schemas/material.py` 的 `MaterialUpdate` 完全对应（snake_case）
  - 所有字段可选（对应后端 `= None` 默认值）

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 补充 updateMaterial API 函数 [AC-11]

2.1. 修改 `web/src/api/materials.ts`，在已有函数下方新增：
  ```typescript
  import type {
    MaterialTaskResponse,
    GenerateMaterialRequest,
    MaterialDetail,
    MaterialUpdate,
  } from '@/types/material'

  export async function updateMaterial(
    materialId: number,
    updates: MaterialUpdate,
  ): Promise<MaterialDetail> {
    const response = await apiClient.patch<MaterialDetail>(
      `/materials/${materialId}`,
      updates,
    )
    return response.data
  }
  ```
  - 遵循已有 API 层模式：import apiClient、返回 response.data
  - 返回类型为 `MaterialDetail`（后端 PATCH 返回更新后的完整详情）
  - 不在 API 层做错误处理

**验证：** TypeScript 编译无报错

### Task 3: 扩展 Materials Store 编辑状态管理 [AC-3, AC-12]

3.1. 修改 `web/src/stores/materials.ts`，新增编辑相关状态和方法：

**新增 import：**
```typescript
import { updateMaterial } from '@/api/materials'
import { message } from 'ant-design-vue'
```

**新增状态（在现有 `stepTasks` 下方）：**
```typescript
// Editing state
const isEditing = ref(false)
const editingContent = ref<string | null>(null)
const editingTitles = ref<string[] | null>(null)
const saving = ref(false)

// Track unsaved changes
const hasUnsavedChanges = computed(() => {
  if (!isEditing.value || !materialDetail.value) return false
  const contentChanged = editingContent.value !== materialDetail.value.content_translated
  const titlesChanged =
    JSON.stringify(editingTitles.value) !== JSON.stringify(materialDetail.value.seo_titles)
  return contentChanged || titlesChanged
})
```

**新增方法：**
```typescript
function startEditing() {
  if (!materialDetail.value) return
  isEditing.value = true
  // Copy current values as editing draft
  editingContent.value = materialDetail.value.content_translated
  editingTitles.value = materialDetail.value.seo_titles
    ? [...materialDetail.value.seo_titles]
    : null
}

function cancelEditing() {
  isEditing.value = false
  editingContent.value = null
  editingTitles.value = null
}

function updateEditingTitle(index: number, value: string) {
  if (!editingTitles.value) return
  editingTitles.value[index] = value
}

async function saveChanges() {
  if (!materialDetail.value || !hasUnsavedChanges.value) return

  saving.value = true
  try {
    const updates: Record<string, unknown> = {}

    // Only include changed fields
    if (editingContent.value !== materialDetail.value.content_translated) {
      updates.content_translated = editingContent.value
    }
    if (
      JSON.stringify(editingTitles.value) !==
      JSON.stringify(materialDetail.value.seo_titles)
    ) {
      updates.seo_titles = editingTitles.value
    }

    const updated = await updateMaterial(materialDetail.value.id, updates)
    materialDetail.value = updated
    isEditing.value = false
    editingContent.value = null
    editingTitles.value = null
    message.success('保存成功')
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : '保存失败'
    message.error(msg)
    // Keep editing state so user can retry
  } finally {
    saving.value = false
  }
}
```

**修改 `resetState()` 方法，增加清除编辑状态：**
```typescript
function resetState() {
  materialDetail.value = null
  topicDetail.value = null
  loading.value = false
  error.value = null
  stepTasks.value = {}
  isEditing.value = false
  editingContent.value = null
  editingTitles.value = null
  saving.value = false
  stopPolling()
}
```

**修改 return，导出新增状态和方法：**
```typescript
return {
  // ...existing exports...
  isEditing,
  editingContent,
  editingTitles,
  saving,
  hasUnsavedChanges,
  startEditing,
  cancelEditing,
  updateEditingTitle,
  saveChanges,
}
```

**关键设计要点：**
- `startEditing()` 时复制当前数据到编辑副本（`editingContent`、`editingTitles`），避免直接修改 store 中的 `materialDetail`
- `hasUnsavedChanges` 通过比较编辑副本与原始数据计算，`seo_titles` 使用 `JSON.stringify` 深比较
- `saveChanges()` 只提交实际变化的字段（`exclude_none` 语义对应前端只传有变化的字段）
- `cancelEditing()` 丢弃编辑副本，恢复原始数据
- 保存失败不退出编辑状态，保留用户输入
- 使用 `ant-design-vue` 的 `message` 组件做成功/失败提示

**验证：** TypeScript 编译无报错

### Task 4: 修改 MaterialDetailView 翻译内容区域为可编辑 [AC-1, AC-9]

4.1. 修改 `web/src/views/MaterialDetailView.vue`，将翻译内容卡片改为支持编辑模式：

**翻译内容卡片改造（替换现有的静态展示）：**
```vue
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
```

**关键要点：**
- 卡片标题右侧添加"编辑"按钮，仅在非编辑模式且有翻译内容时显示
- 编辑模式下用 `a-textarea` 替换静态文本，`v-model:value` 绑定到 `materialsStore.editingContent`
- `auto-size` 控制文本框自适应高度

### Task 5: 修改 MaterialDetailView 候选标题区域为可编辑 [AC-2]

5.1. 修改候选标题卡片，在每个标题旁添加编辑功能：

**候选标题卡片改造：**
```vue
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
```

**关键要点：**
- 编辑模式下，每个标题变为 `a-input`，通过 `updateEditingTitle(index, val)` 更新
- 非编辑模式保持原有的有序列表展示
- 编辑模式随翻译内容的"编辑"按钮统一触发（`startEditing()` 同时初始化 content 和 titles 的编辑副本）

### Task 6: 添加保存/取消操作栏 [AC-3, AC-4, AC-7, AC-9]

6.1. 在操作按钮卡片上方新增保存/取消操作栏：

```vue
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
```

**放置位置：** 在左侧 `a-col :span="16"` 中，配图预览卡片下方、操作按钮卡片上方。

**关键要点：**
- 仅在 `hasUnsavedChanges` 为 true 时显示
- "保存修改"按钮有 `loading` 状态绑定 `materialsStore.saving`
- "取消"按钮调用 `materialsStore.cancelEditing()`
- 卡片边框使用主色调 `#0d9488`（Teal 600）突出显示

### Task 7: 实现离开页面确认提示 [AC-8]

7.1. 修改 `web/src/views/MaterialDetailView.vue`，添加离开确认逻辑：

**新增 import 和 route guard：**
```typescript
import { onMounted, onUnmounted, onBeforeUnmount } from 'vue'
import { useRouter, onBeforeRouteLeave } from 'vue-router'

// Warn before leaving with unsaved changes (browser navigation)
function handleBeforeUnload(e: BeforeUnloadEvent) {
  if (materialsStore.hasUnsavedChanges) {
    e.preventDefault()
    // Modern browsers show a generic message, returnValue is legacy
    e.returnValue = ''
  }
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
```

**关键要点：**
- 两层防护：`onBeforeRouteLeave`（Vue Router 内部导航）+ `beforeunload`（浏览器关闭/刷新）
- `onBeforeRouteLeave` 使用 `window.confirm` 弹出确认对话框
- `beforeunload` 使用标准浏览器 API，现代浏览器会显示通用提示文案
- `onUnmounted` 中移除 `beforeunload` 事件监听

### Task 8: 端到端验证

8.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

8.2. 浏览器验证编辑功能：
  - 访问 `http://localhost:5173/materials/{id}`（需有翻译内容的素材）
  - 验证翻译内容卡片右侧有"编辑"按钮
  - 点击"编辑"后翻译内容变为 textarea 可编辑，候选标题变为 input 可编辑
  - 修改内容后底部出现"保存修改"和"取消"按钮
  - 点击"取消"恢复原始数据
  - 修改内容后点击"保存修改"，验证 PATCH 请求发送成功，显示成功提示
  - 保存后数据刷新为最新值

8.3. 验证离开确认：
  - 编辑状态下点击侧边栏导航，弹出确认提示
  - 点击"取消"留在当前页面
  - 点击"确定"离开页面
  - 编辑状态下关闭浏览器标签页，弹出浏览器原生确认提示

8.4. 验证边界情况：
  - 无翻译内容时不显示"编辑"按钮
  - 无修改时不显示"保存修改"按钮
  - 保存失败时修改内容不丢失，可重试
  - 保存成功后编辑状态清除

8.5. 验证构建：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 通过（本 Story 不修改后端代码）
  - 后端 `make lint` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 4.1 已实现的 `PATCH /api/v1/materials/{id}` 接口
2. **前端 API 层隔离：** 通过 `web/src/api/materials.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useMaterialsStore` 已有的 loading/error 模式
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，不自定义 CSS 主题
6. **代码注释使用英文**
7. **编辑状态隔离：** 编辑副本与 store 中的 `materialDetail` 分离，避免直接修改原始数据

### 已有后端 PATCH 接口说明

**端点：** `PATCH /api/v1/materials/{material_id}`

**请求体（MaterialUpdate）：**
```json
{
  "content_translated": "修改后的翻译文本",
  "seo_titles": ["修改后的标题1", "修改后的标题2"],
  "personal_comment": "个人备注"
}
```
- 所有字段可选，只传需要更新的字段
- `null` 值视为"未提供"而非"清空"（后端使用 `model_dump(exclude_none=True)`）
- 返回更新后的完整 `MaterialDetail`

**响应（MaterialDetail）：** 完整素材详情，与 GET 响应一致

**错误情况：**
- 404: Material not found
- 422: Validation error（Pydantic schema 验证失败）

### 编辑状态管理设计

**状态机：**
```
初始状态 → 点击"编辑"按钮 → startEditing()
         → isEditing = true
         → editingContent = materialDetail.content_translated（复制）
         → editingTitles = [...materialDetail.seo_titles]（复制）

编辑中 → 修改 editingContent / editingTitles
       → hasUnsavedChanges 自动计算（比较编辑副本与原始数据）
       → 显示"保存修改"/"取消"按钮

点击"保存" → saveChanges()
           → saving = true
           → PATCH API 调用
           → 成功 → materialDetail = 响应数据，退出编辑，message.success
           → 失败 → message.error，保留编辑状态

点击"取消" → cancelEditing()
           → 丢弃编辑副本
           → isEditing = false

离开页面 → hasUnsavedChanges ? confirm 提示 : 直接离开
```

**关键决策：**
- 翻译内容和候选标题共用一个编辑开关（`isEditing`），点击"编辑"同时进入两者的编辑模式
- 不做单独的标题"编辑"按钮——翻译内容的"编辑"按钮控制整体编辑模式
- `editingTitles` 使用展开拷贝 `[...seo_titles]` 确保深拷贝（string 数组一层即可）
- `hasUnsavedChanges` 使用 `JSON.stringify` 比较标题数组，因为需要对比数组每个元素

### 前端代码模式参照（已建立的模式）

**API 调用层模式：** `web/src/api/materials.ts`
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/materials.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T | null>(null)` 数据、`ref(false)` loading、`ref<string | null>(null)` error
- `catch (e: unknown)` + `e instanceof Error ? e.message : 'fallback'`

**TypeScript 类型模式：** `web/src/types/material.ts`
- export interface，字段名 snake_case
- 可选字段用 `?` 标记

**页面组件模式：** `web/src/views/MaterialDetailView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `onUnmounted` 中清理（停止轮询 + resetState）

**组件库使用：** Ant Design Vue 4.x
- Textarea (`a-textarea`)：`v-model:value`、`auto-size`
- Input (`a-input`)：`v-model:value`
- Button (`a-button`)：`type="primary"`、`:loading`
- message：`message.success()`、`message.error()` 全局提示

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Textarea, Input, Button, Card, message）
- vue-router（onBeforeRouteLeave）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证：编辑模式切换、内容修改、保存/取消、离开确认

### Project Structure Notes

本 Story 修改的文件：

```
web/src/
├── types/
│   └── material.ts                  # 修改：新增 MaterialUpdate 接口
├── api/
│   └── materials.ts                 # 修改：新增 updateMaterial 函数
├── stores/
│   └── materials.ts                 # 修改：新增编辑状态管理（isEditing, editingContent, editingTitles, hasUnsavedChanges, startEditing, cancelEditing, saveChanges）
├── views/
│   └── MaterialDetailView.vue       # 修改：翻译内容和候选标题支持内联编辑，保存/取消按钮，离开确认
```

不修改后端文件。不新增文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 4 > Story 4.4
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — 内联编辑模式、Experience Mechanics 第 5 步"打磨"
- Story 4.3：`_bmad-output/implementation-artifacts/4-3-material-detail-preview-and-generation.md` — MaterialDetailView 现有实现、Materials Store、轮询逻辑
- Story 4.1：`_bmad-output/implementation-artifacts/4-1-material-service-and-api.md` — PATCH API 定义、MaterialUpdate schema、update_material service
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack
- 现有代码参考：
  - `web/src/views/MaterialDetailView.vue` — 素材详情页（本 Story 添加编辑功能）
  - `web/src/stores/materials.ts` — Materials Store（本 Story 扩展编辑状态）
  - `web/src/api/materials.ts` — Materials API（本 Story 新增 updateMaterial）
  - `web/src/types/material.ts` — Material 类型（本 Story 新增 MaterialUpdate）
  - `src/api/routers/materials.py` — 后端 PATCH 端点实现
  - `src/schemas/material.py` — 后端 MaterialUpdate Pydantic schema
  - `src/services/material_service.py` — 后端 update_material service 函数
