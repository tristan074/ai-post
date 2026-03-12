<template>
  <div class="page-container">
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
              <a-select-option
                v-for="name in settingsStore.modelNames"
                :key="name"
                :value="name"
              >
                {{ name }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="Fallback Chain">
            <template v-if="settingsStore.fallbackChain.length > 0">
              <a-tag
                v-for="(provider, idx) in settingsStore.fallbackChain"
                :key="provider"
                color="blue"
              >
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
        <div
          v-for="item in settingsStore.apiKeySettings"
          :key="item.key"
          style="margin-bottom: 12px"
        >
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
                  <a-button size="small" type="primary" @click="confirmEditApiKey(item.key)">
                    确认
                  </a-button>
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
  settingsStore.pricingSettings.map((s) => {
    const pending = settingsStore.pendingUpdates.get(s.key)
    const parsed = parsePricing(pending ?? s.value)
    return { key: s.key, ...parsed }
  }),
)

// Handle pricing input change
function onPricingChange(key: string, field: 'input' | 'output', val: number | null) {
  const current = pricingData.value.find((p) => p.key === key)
  if (!current) return
  const updated = { input: current.input, output: current.output, [field]: val ?? 0 }
  settingsStore.setPendingUpdate(
    key,
    JSON.stringify({ input: updated.input, output: updated.output }),
  )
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
    try {
      return JSON.parse(pending) as string
    } catch {
      return null
    }
  }
  return settingsStore.defaultModel
})

onMounted(() => {
  settingsStore.loadSettings()
})
</script>

<style scoped>
.page-container {
  padding: 24px;
}
</style>
