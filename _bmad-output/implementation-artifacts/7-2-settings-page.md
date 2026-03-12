# Story 7.2: 系统配置页面

Status: done

## Story

As a 运营人员，
I want 在系统配置页查看和修改默认模型、价格参数、API 密钥，
So that 无需修改代码或 .env 文件即可调整系统配置。

## Acceptance Criteria

**AC-1: 页面三区块布局**
**Given** 运营人员访问系统配置页面 `/settings`
**When** 查看页面
**Then** 页面分为三个区块（使用 Ant Design Card）：默认模型配置、模型价格参数、API 密钥配置

**AC-2: 默认模型区块**
**Given** 页面加载完成，Settings API 返回 category=llm 的配置项
**When** 查看默认模型区块
**Then** 显示下拉选择框选择默认 LLM 模型（key=`llm.default_model`），选项从 pricing 类别的模型名称动态生成
**And** 显示当前 fallback chain 顺序（key=`llm.fallback_chain`），以 Tag 列表形式展示

**AC-3: 价格参数区块**
**Given** 页面加载完成，Settings API 返回 category=pricing 的配置项
**When** 查看价格参数区块
**Then** 以表格形式展示各模型的输入/输出价格（每 1M tokens，USD），列包含：模型名称、输入价格、输出价格
**And** 输入价格和输出价格列为可编辑的 InputNumber

**AC-4: API 密钥区块**
**Given** 页面加载完成，Settings API 返回 category=api_keys 的配置项
**When** 查看 API 密钥区块
**Then** 各提供商的 API Key 显示为脱敏值（后端 GET 自动脱敏）
**And** 每行有"修改"按钮，点击后显示 Input 输入框可输入新值
**And** 输入框有"确认"和"取消"按钮，取消时恢复脱敏显示

**AC-5: 保存配置**
**Given** 用户修改了任意配置项
**When** 点击页面底部"保存配置"按钮
**Then** 调用 `PUT /api/v1/settings`，提交所有已修改的配置项
**And** 保存成功后显示成功提示，数据刷新
**And** 保存失败时显示错误信息

**AC-6: 未修改时按钮禁用**
**Given** 页面加载完成
**When** 用户未做任何修改
**Then** "保存配置"按钮处于禁用状态

**AC-7: TypeScript 类型定义**
**Given** 前端需要类型安全
**When** 查看 `web/src/types/setting.ts`
**Then** 定义 SettingItem、SettingsResponse 类型，字段名与后端 snake_case 一致

**AC-8: Pinia Store 管理**
**Given** 前端需要管理配置数据和编辑状态
**When** 查看 `web/src/stores/settings.ts`
**Then** 定义 `useSettingsStore`，包含 loading/error/saving 状态管理、各 category 数据、修改追踪、loadSettings/saveSettings action

**AC-9: 前端 API 调用层**
**Given** 前端需要调用 Settings API
**When** 查看 `web/src/api/settings.ts`
**Then** 封装 `fetchSettings(category?)` 和 `updateSettings(updates)` 函数

**AC-10: 页面加载初始化**
**Given** 运营人员首次进入系统配置页面
**When** 页面 mounted
**Then** 自动调用 `GET /api/v1/settings`（不传 category，获取全部配置）

**AC-11: 空数据展示**
**Given** Settings 表中无配置数据
**When** 查看页面
**Then** 各区块显示空状态提示

## Tasks / Subtasks

### Task 1: 创建 Setting TypeScript 类型定义 [AC-7]

1.1. 创建 `web/src/types/setting.ts`：
  ```typescript
  export interface SettingItem {
    key: string
    value: string | null // JSON encoded string
    category: string
    updated_at: string
    description: string | null
  }

  export interface SettingsResponse {
    data: SettingItem[]
  }

  export interface SettingUpdate {
    key: string
    value: string // JSON encoded string
  }
  ```
  - 字段名与后端 `src/schemas/setting.py` 的 SettingItem / SettingsResponse 完全对应（snake_case）
  - value 为 JSON 编码字符串，前端需 `JSON.parse()` 解析实际值

**验证：** `cd web && npx vue-tsc --noEmit` 无报错

### Task 2: 创建 Settings API 调用函数 [AC-9]

2.1. 创建 `web/src/api/settings.ts`：
  ```typescript
  import apiClient from './client'
  import type { SettingsResponse, SettingUpdate } from '@/types/setting'

  export async function fetchSettings(category?: string): Promise<SettingsResponse> {
    const params = category ? { category } : {}
    const response = await apiClient.get<SettingsResponse>('/settings', { params })
    return response.data
  }

  export async function updateSettings(updates: SettingUpdate[]): Promise<SettingsResponse> {
    const response = await apiClient.put<SettingsResponse>('/settings', updates)
    return response.data
  }
  ```
  - 遵循 `web/src/api/costs.ts` 模式：import apiClient、返回 response.data
  - `fetchSettings()` 无参数时获取全部，有 category 时过滤
  - `updateSettings()` 发送 PUT 请求，body 为 `SettingUpdate[]`
  - 不在 API 层做错误处理（由 client.ts 拦截器统一处理）

**验证：** TypeScript 编译无报错

### Task 3: 创建 Pinia Settings Store [AC-8, AC-10]

3.1. 创建 `web/src/stores/settings.ts`：
  ```typescript
  import { ref, computed } from 'vue'
  import { defineStore } from 'pinia'
  import type { SettingItem, SettingUpdate } from '@/types/setting'
  import { fetchSettings, updateSettings } from '@/api/settings'

  export const useSettingsStore = defineStore('settings', () => {
    const allSettings = ref<SettingItem[]>([])
    const loading = ref(false)
    const saving = ref(false)
    const error = ref<string | null>(null)
    const pendingUpdates = ref<Map<string, string>>(new Map()) // key -> new JSON value

    // Computed: settings grouped by category
    const llmSettings = computed(() => allSettings.value.filter(s => s.category === 'llm'))
    const pricingSettings = computed(() => allSettings.value.filter(s => s.category === 'pricing'))
    const apiKeySettings = computed(() => allSettings.value.filter(s => s.category === 'api_keys'))

    // Computed: whether there are pending changes
    const hasChanges = computed(() => pendingUpdates.value.size > 0)

    // Computed: default model value (parsed from JSON)
    const defaultModel = computed(() => {
      const item = llmSettings.value.find(s => s.key === 'llm.default_model')
      if (!item?.value) return null
      try { return JSON.parse(item.value) as string } catch { return null }
    })

    // Computed: fallback chain (parsed from JSON)
    const fallbackChain = computed(() => {
      const item = llmSettings.value.find(s => s.key === 'llm.fallback_chain')
      if (!item?.value) return []
      try { return JSON.parse(item.value) as string[] } catch { return [] }
    })

    // Computed: model names from pricing keys (strip "pricing." prefix)
    const modelNames = computed(() =>
      pricingSettings.value.map(s => s.key.replace('pricing.', ''))
    )

    async function loadSettings() {
      loading.value = true
      error.value = null
      try {
        const res = await fetchSettings()
        allSettings.value = res.data
        pendingUpdates.value = new Map()
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to load settings'
      } finally {
        loading.value = false
      }
    }

    function setPendingUpdate(key: string, jsonValue: string) {
      pendingUpdates.value = new Map(pendingUpdates.value)
      pendingUpdates.value.set(key, jsonValue)
    }

    function clearPendingUpdate(key: string) {
      const next = new Map(pendingUpdates.value)
      next.delete(key)
      pendingUpdates.value = next
    }

    async function saveSettings() {
      if (!hasChanges.value) return
      saving.value = true
      error.value = null
      try {
        const updates: SettingUpdate[] = Array.from(pendingUpdates.value.entries()).map(
          ([key, value]) => ({ key, value })
        )
        await updateSettings(updates)
        // Reload all settings to get fresh data (including re-masked api keys)
        await loadSettings()
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : 'Failed to save settings'
      } finally {
        saving.value = false
      }
    }

    return {
      allSettings, loading, saving, error, pendingUpdates, hasChanges,
      llmSettings, pricingSettings, apiKeySettings,
      defaultModel, fallbackChain, modelNames,
      loadSettings, saveSettings, setPendingUpdate, clearPendingUpdate,
    }
  })
  ```

**关键设计要点：**
- 遵循 `useDashboardStore` / `useCostsStore` 的 loading/error 模式
- `pendingUpdates` 使用 `Map<string, string>` 追踪所有修改，key 为 setting key，value 为新的 JSON 编码字符串
- `hasChanges` computed 用于控制保存按钮禁用状态
- `saveSettings` 提交后重新 `loadSettings()` 刷新数据，确保 api_keys 显示为新的脱敏值
- `setPendingUpdate` 每次创建新 Map 以触发 Vue 响应式更新
- `defaultModel`、`fallbackChain`、`modelNames` 从 JSON 字符串解析为实际值

**验证：** TypeScript 编译无报错

### Task 4: 实现 SettingsView 页面 [AC-1 ~ AC-6, AC-10, AC-11]

4.1. 替换 `web/src/views/SettingsView.vue` 占位内容为完整实现：

**页面结构：**
- 页面标题"系统配置"
- 错误提示（a-alert）
- 三个 a-card 区块：默认模型配置、模型价格参数、API 密钥配置
- 页面底部固定"保存配置"按钮

**默认模型区块：**
- `a-card title="默认模型配置"`
- `a-form-item label="默认模型"`：`a-select` 下拉框，选项从 `settingsStore.modelNames` 生成，当前值绑定 `settingsStore.defaultModel`
- `a-form-item label="Fallback Chain"`：`a-tag` 列表展示 `settingsStore.fallbackChain`，每个 tag 带序号

**价格参数区块：**
- `a-card title="模型价格参数"`
- `a-table`，数据源为 `settingsStore.pricingSettings` 经过解析
- 列定义：模型名称（从 key 去掉 "pricing." 前缀）、输入价格（InputNumber）、输出价格（InputNumber）、单位说明
- InputNumber onChange 时调用 `settingsStore.setPendingUpdate(key, JSON.stringify({input, output}))`

**API 密钥区块：**
- `a-card title="API 密钥配置"`
- 每个 api_key 配置项一行：
  - 默认状态：显示提供商名称 + 脱敏值（来自后端） + "修改"按钮
  - 编辑状态：显示 Input 输入框 + "确认"+"取消"按钮
  - 点击"修改"进入编辑状态（组件内部 ref 控制）
  - 点击"确认"将新值写入 `settingsStore.setPendingUpdate(key, JSON.stringify(newValue))`，退出编辑状态
  - 点击"取消"丢弃输入，退出编辑状态

**保存按钮：**
- `a-button type="primary" :disabled="!settingsStore.hasChanges" :loading="settingsStore.saving" @click="settingsStore.saveSettings()"`
- 文本："保存配置"

**页面完整 script：**
```typescript
<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { message } from 'ant-design-vue'
import { useSettingsStore } from '@/stores/settings'

const settingsStore = useSettingsStore()

// API key editing state: which key is being edited
const editingApiKey = ref<string | null>(null)
const editingApiKeyValue = ref('')

// Parse pricing value from JSON string to {input, output}
function parsePricing(value: string | null): { input: number; output: number } {
  if (!value) return { input: 0, output: 0 }
  try {
    return JSON.parse(value) as { input: number; output: number }
  } catch {
    return { input: 0, output: 0 }
  }
}

// Get display model name from pricing key
function modelNameFromKey(key: string): string {
  return key.replace('pricing.', '')
}

// Get display provider name from api_key key
function providerNameFromKey(key: string): string {
  return key.replace('api_keys.', '')
}

// Get display value for api key (masked or pending update indicator)
function apiKeyDisplayValue(item: { key: string; value: string | null }): string {
  if (settingsStore.pendingUpdates.has(item.key)) {
    return '(已修改，待保存)'
  }
  if (!item.value) return '(未设置)'
  try {
    const parsed = JSON.parse(item.value) as string
    return parsed || '(未设置)'
  } catch {
    return item.value || '(未设置)'
  }
}

// Pricing table columns
const pricingColumns = [
  { title: '模型', dataIndex: 'key', width: 200 },
  { title: '输入价格 (USD/1M tokens)', dataIndex: 'input', width: 220, align: 'right' as const },
  { title: '输出价格 (USD/1M tokens)', dataIndex: 'output', width: 220, align: 'right' as const },
]

// Pricing table data source (parsed)
const pricingData = computed(() =>
  settingsStore.pricingSettings.map(s => {
    const pending = settingsStore.pendingUpdates.get(s.key)
    const parsed = parsePricing(pending ?? s.value)
    return { key: s.key, ...parsed }
  })
)

// Handle pricing input change
function onPricingChange(key: string, field: 'input' | 'output', val: number | null) {
  const current = pricingData.value.find(p => p.key === key)
  if (!current) return
  const updated = { input: current.input, output: current.output, [field]: val ?? 0 }
  settingsStore.setPendingUpdate(key, JSON.stringify({ input: updated.input, output: updated.output }))
}

// Handle default model change
function onDefaultModelChange(modelName: string) {
  settingsStore.setPendingUpdate('llm.default_model', JSON.stringify(modelName))
}

// Start editing an API key
function startEditApiKey(key: string) {
  editingApiKey.value = key
  editingApiKeyValue.value = ''
}

// Confirm API key edit
function confirmEditApiKey(key: string) {
  if (editingApiKeyValue.value) {
    settingsStore.setPendingUpdate(key, JSON.stringify(editingApiKeyValue.value))
  }
  editingApiKey.value = null
  editingApiKeyValue.value = ''
}

// Cancel API key edit
function cancelEditApiKey() {
  editingApiKey.value = null
  editingApiKeyValue.value = ''
}

// Handle save with success message
async function handleSave() {
  await settingsStore.saveSettings()
  if (!settingsStore.error) {
    message.success('配置已保存')
  }
}

// Computed: effective default model (including pending change)
const effectiveDefaultModel = computed(() => {
  const pending = settingsStore.pendingUpdates.get('llm.default_model')
  if (pending) {
    try { return JSON.parse(pending) as string } catch { return null }
  }
  return settingsStore.defaultModel
})

onMounted(() => {
  settingsStore.loadSettings()
})
</script>
```

**页面完整模板：**
```vue
<template>
  <div>
    <a-typography-title :level="3">系统配置</a-typography-title>

    <!-- Error alert -->
    <a-alert
      v-if="settingsStore.error"
      type="error"
      :message="settingsStore.error"
      show-icon
      style="margin-bottom: 16px"
    >
      <template #action>
        <a-button size="small" @click="settingsStore.loadSettings()">重试</a-button>
      </template>
    </a-alert>

    <a-spin :spinning="settingsStore.loading">
      <!-- Section 1: Default Model -->
      <a-card title="默认模型配置" style="margin-bottom: 16px">
        <a-form layout="vertical">
          <a-form-item label="默认模型">
            <a-select
              :value="effectiveDefaultModel"
              style="width: 300px"
              placeholder="选择默认模型"
              @change="onDefaultModelChange"
            >
              <a-select-option v-for="name in settingsStore.modelNames" :key="name" :value="name">
                {{ name }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="Fallback Chain">
            <template v-if="settingsStore.fallbackChain.length > 0">
              <a-tag v-for="(provider, idx) in settingsStore.fallbackChain" :key="provider" color="blue">
                {{ idx + 1 }}. {{ provider }}
              </a-tag>
            </template>
            <a-typography-text v-else type="secondary">未设置</a-typography-text>
          </a-form-item>
        </a-form>
      </a-card>

      <!-- Section 2: Pricing -->
      <a-card title="模型价格参数" style="margin-bottom: 16px">
        <a-table
          :columns="pricingColumns"
          :data-source="pricingData"
          :pagination="false"
          row-key="key"
          size="small"
        >
          <template #bodyCell="{ column, record }">
            <template v-if="column.dataIndex === 'key'">
              {{ modelNameFromKey(record.key) }}
            </template>
            <template v-else-if="column.dataIndex === 'input'">
              <a-input-number
                :value="record.input"
                :min="0"
                :step="0.01"
                :precision="2"
                style="width: 140px"
                @change="(val: number | null) => onPricingChange(record.key, 'input', val)"
              />
            </template>
            <template v-else-if="column.dataIndex === 'output'">
              <a-input-number
                :value="record.output"
                :min="0"
                :step="0.01"
                :precision="2"
                style="width: 140px"
                @change="(val: number | null) => onPricingChange(record.key, 'output', val)"
              />
            </template>
          </template>
        </a-table>
      </a-card>

      <!-- Section 3: API Keys -->
      <a-card title="API 密钥配置" style="margin-bottom: 16px">
        <div v-if="settingsStore.apiKeySettings.length === 0">
          <a-typography-text type="secondary">暂无 API 密钥配置</a-typography-text>
        </div>
        <div v-for="item in settingsStore.apiKeySettings" :key="item.key" style="margin-bottom: 12px">
          <a-row :gutter="12" align="middle">
            <a-col :span="4">
              <a-typography-text strong>{{ providerNameFromKey(item.key) }}</a-typography-text>
            </a-col>
            <a-col :span="16">
              <template v-if="editingApiKey === item.key">
                <a-space>
                  <a-input
                    v-model:value="editingApiKeyValue"
                    placeholder="输入新的 API Key"
                    style="width: 400px"
                    @press-enter="confirmEditApiKey(item.key)"
                  />
                  <a-button size="small" type="primary" @click="confirmEditApiKey(item.key)">确认</a-button>
                  <a-button size="small" @click="cancelEditApiKey()">取消</a-button>
                </a-space>
              </template>
              <template v-else>
                <a-typography-text code>{{ apiKeyDisplayValue(item) }}</a-typography-text>
              </template>
            </a-col>
            <a-col :span="4">
              <a-button
                v-if="editingApiKey !== item.key"
                size="small"
                @click="startEditApiKey(item.key)"
              >
                修改
              </a-button>
            </a-col>
          </a-row>
        </div>
      </a-card>
    </a-spin>

    <!-- Save button -->
    <div style="margin-top: 16px">
      <a-button
        type="primary"
        :disabled="!settingsStore.hasChanges"
        :loading="settingsStore.saving"
        @click="handleSave"
      >
        保存配置
      </a-button>
    </div>
  </div>
</template>
```

**关键设计要点：**
- 三个 Card 区块垂直排列，间距 16px
- 价格表格使用 `a-table` + `#bodyCell` slot 内嵌 `a-input-number`，与 CostsView 表格渲染模式一致
- API Key 编辑使用组件内 ref（`editingApiKey`、`editingApiKeyValue`）管理编辑状态，不依赖 store
- 默认模型下拉选项从 pricing 配置的模型名称动态生成（`settingsStore.modelNames`）
- 所有修改先写入 `pendingUpdates`，点击"保存配置"时统一提交
- `a-spin` 包裹整个内容区，加载时显示 loading 效果
- `effectiveDefaultModel` computed 合并了 pending 修改和原始值

**验证：**
- TypeScript 编译无报错（`cd web && npx vue-tsc --noEmit`）
- `npm run build` 成功

### Task 5: 端到端验证 [pending-manual]

5.1. 启动前后端开发服务器：
  - Terminal 1: `make dev-api`
  - Terminal 2: `make dev-web`

5.2. 浏览器访问 `http://localhost:5173/settings`，验证：
  - 页面显示"系统配置"标题
  - 三个 Card 区块正确展示
  - 默认模型区块：下拉框显示当前模型，fallback chain 显示 tag 列表
  - 价格参数区块：表格显示各模型价格，InputNumber 可编辑
  - API 密钥区块：显示脱敏值，点击"修改"可输入新值，点击"确认"/"取消"正常
  - 未修改时保存按钮禁用
  - 修改任意配置后保存按钮可用
  - 点击保存后成功提示，数据刷新
  - 保存后 API Key 显示新的脱敏值

5.3. 验证后端不受影响：
  - `make test` 通过
  - `make lint` 通过

5.4. 验证前端构建：
  - `cd web && npm run build` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **纯前端 Story：** 不创建或修改任何后端文件，完全依赖 Story 7.1 提供的 Settings API
2. **前端 API 层隔离：** 通过 `web/src/api/settings.ts` 调用 API，不在组件中直接调用 axios
3. **Pinia store 模式：** 遵循 `useDashboardStore` 的 loading/error 模式（`catch (e: unknown)` + `e instanceof Error`）
4. **全链路 snake_case：** TypeScript 类型字段名与后端 Pydantic schema 一致（snake_case）
5. **不做过度定制：** 使用 Ant Design Vue 默认样式，Card / Table / Select / InputNumber / Input / Button / Tag / Form / Spin 直接使用
6. **代码注释使用英文**
7. **Vue 命名规范：** 组件文件 PascalCase，变量/函数 camelCase，store 命名 `use{Domain}Store`

### 已有后端 API 接口（Story 7.1 已实现）

| 端点 | 方法 | 说明 | 响应类型 |
|------|------|------|---------|
| `/api/v1/settings` | GET | 获取配置列表（可按 category 过滤） | `SettingsResponse` |
| `/api/v1/settings` | PUT | 批量更新配置项 | `SettingsResponse` |

**GET Query 参数：**
- `category` (string, optional) — 类别过滤：`llm`、`pricing`、`api_keys`，不传则返回全部

**PUT Body：**
- `SettingUpdate[]` — `[{key: string, value: string}, ...]`，value 为 JSON 编码字符串
- 空值跳过不覆盖

**SettingsResponse 响应字段（后端 `src/schemas/setting.py`）：**
- `data` (list[SettingItem]) — 配置项列表

**SettingItem 字段：**
- `key` (string) — 配置键名，如 `llm.default_model`、`pricing.gpt-4o-mini`、`api_keys.openai`
- `value` (string | null) — JSON 编码的值，如 `"\"MiniMax-M2.5\""`, `"{\"input\": 0.15, \"output\": 0.60}"`
- `category` (string) — 类别：`llm` / `pricing` / `api_keys`
- `updated_at` (datetime) — 更新时间
- `description` (string | null) — 描述

**脱敏规则：** GET 请求返回的 api_keys 类别的 value 自动脱敏（后端处理），如 `"\"sk-proj-****abcd\""`. 前端无需自行脱敏。

### Settings 数据结构（Seed 默认值参照）

**llm 类别：**
| key | value（JSON 编码） | 说明 |
|-----|---------------------|------|
| `llm.default_model` | `"MiniMax-M2.5"` | 默认 LLM 模型名 |
| `llm.fallback_chain` | `["minimax", "openai", "claude"]` | 提供商降级顺序 |

**pricing 类别：**
| key | value（JSON 编码） | 说明 |
|-----|---------------------|------|
| `pricing.MiniMax-M2.5` | `{"input": 0.30, "output": 1.10}` | 每 1M tokens 价格 (USD) |
| `pricing.gpt-4o-mini` | `{"input": 0.15, "output": 0.60}` | 每 1M tokens 价格 (USD) |
| `pricing.claude-opus-4.6` | `{"input": 5.00, "output": 25.00}` | 每 1M tokens 价格 (USD) |

**api_keys 类别：**
| key | value（JSON 编码） | 说明 |
|-----|---------------------|------|
| `api_keys.minimax` | `""` | MiniMax API key（GET 返回脱敏值） |
| `api_keys.openai` | `""` | OpenAI API key |
| `api_keys.anthropic` | `""` | Anthropic API key |

### API Key 编辑交互详细说明

1. **默认状态：** 显示脱敏值（后端返回的 value，如 `sk-proj-****abcd`）或 `(未设置)`
2. **点击"修改"：** 切换为输入框模式，输入框为空（不预填脱敏值，因为脱敏值不是真实值）
3. **输入新值 + 点击"确认"：** 将新值写入 `pendingUpdates`，切换回显示模式，显示 `(已修改，待保存)`
4. **点击"取消"：** 丢弃输入，切换回显示脱敏值
5. **保存成功后：** 重新加载数据，显示新的脱敏值
6. **空值提交：** 如果确认时输入框为空，不写入 `pendingUpdates`（后端也会跳过空值）

### 前端代码模式参照（已建立的模式）

**API 调用层模式：** `web/src/api/costs.ts`
- import apiClient from './client'
- export async function，返回 response.data
- 不做额外错误处理

**Pinia store 模式：** `web/src/stores/costs.ts`
- `defineStore('name', () => { ... })` setup store 风格
- `ref<T | null>(null)` 数据、`ref(false)` loading、`ref<string | null>(null)` error
- `catch (e: unknown)` + `e instanceof Error ? e.message : 'fallback'`
- 返回所有 ref 和 function

**TypeScript 类型模式：** `web/src/types/cost.ts`
- export interface，字段名 snake_case
- 日期时间字段用 `string`

**页面组件模式：** `web/src/views/CostsView.vue`
- `<script setup lang="ts">`
- `onMounted` 中调用 store 方法
- `a-alert v-if error` 错误展示 + 重试按钮
- `a-table` 列渲染通过 `#bodyCell` slot

**组件库使用：** Ant Design Vue 4.x
- Table, Card, Select, InputNumber, Input, Button, Tag, Form, Spin, Alert, Typography, Row, Col, Space
- ConfigProvider 已启用 `compactAlgorithm` 紧凑模式 + `colorPrimary: '#0D9488'` Teal 主色

### 技术栈版本要求

- Vue 3 (Composition API, `<script setup>`)
- TypeScript
- Pinia (Setup Store)
- ant-design-vue@4（Table, Card, Select, InputNumber, Input, Button, Tag, Form, FormItem, Spin, Alert, Typography, Row, Col, Space）
- axios（通过 apiClient 封装）

### 测试标准

- 本 Story 为纯前端，不涉及 pytest 后端测试
- 验证方式：
  - `cd web && npx vue-tsc --noEmit` TypeScript 编译无报错
  - `cd web && npm run build` 构建成功
  - 后端 `make test` 仍通过（确保未破坏现有后端）
  - 后端 `make lint` 通过
  - 浏览器手动验证：三个区块展示、默认模型下拉选择、价格编辑、API 密钥脱敏与修改、保存按钮禁用/启用

### Project Structure Notes

本 Story 创建/修改的文件：

```
web/src/
├── types/
│   └── setting.ts                     # 新增：Setting TypeScript 类型
├── api/
│   └── settings.ts                    # 新增：Settings API 调用函数
├── stores/
│   └── settings.ts                    # 新增：useSettingsStore（配置数据管理）
├── views/
│   └── SettingsView.vue               # 修改：从占位页面替换为完整实现
```

不修改后端文件。不修改其他前端文件。

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 7 > Story 7.2
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — Journey 4（系统配置页）
- Story 7.1：`_bmad-output/implementation-artifacts/7-1-settings-service-and-api.md` — Settings API 接口定义、schema 定义、脱敏规则
- Story 6.4：`_bmad-output/implementation-artifacts/6-4-cost-report-page.md` — 前端页面模式参照（TypeScript 类型、API 层、Pinia store、Table 列渲染）
- 现有代码参考：
  - `src/api/routers/settings.py` — 后端 Settings API 实现（GET/PUT /api/v1/settings）
  - `src/schemas/setting.py` — 后端 Pydantic schema 定义（SettingItem、SettingUpdate、SettingsResponse 类型对照）
  - `src/services/settings_service.py` — 后端 Settings Service（脱敏逻辑、更新逻辑）
  - `src/db/seed_settings.py` — 默认配置数据结构参照
  - `web/src/api/client.ts` — axios 实例模式
  - `web/src/api/costs.ts` — API 调用函数模式
  - `web/src/stores/costs.ts` — Pinia store 模式
  - `web/src/types/cost.ts` — TypeScript 类型模式
  - `web/src/views/CostsView.vue` — 表格页面模式参照（列渲染、#bodyCell slot）
  - `web/src/router/index.ts` — 路由已有 `/settings` 路由指向 SettingsView
