<template>
  <div class="trace-timeline">
    <a-timeline mode="left">
      <a-timeline-item
        v-for="stage in trace.stages"
        :key="stage.stage"
        :color="stageColor(stage.stage)"
      >
        <template #dot>
          <component :is="stageIcon(stage.stage)" style="font-size: 16px" />
        </template>

        <!-- Stage header -->
        <div class="stage-header">
          <a-typography-text strong>{{ stageLabel(stage.stage) }}</a-typography-text>
          <a-typography-text v-if="stage.timestamp" type="secondary" style="margin-left: 8px; font-size: 12px">
            {{ formatTime(stage.timestamp) }}
          </a-typography-text>
        </div>

        <!-- Fetch stage: source list -->
        <div v-if="stage.stage === 'fetch'" class="stage-content">
          <a-typography-text type="secondary">
            {{ stage.summary.source_count }} 个来源抓取
          </a-typography-text>
          <div
            v-for="rc in trace.raw_contents"
            :key="rc.id"
            class="rc-item"
          >
            <div style="display: flex; justify-content: space-between; align-items: center">
              <div>
                <a-tag size="small">{{ rc.source_name }}</a-tag>
                <a :href="rc.url" target="_blank" rel="noopener noreferrer">
                  {{ rc.title }}
                </a>
              </div>
              <a-button
                type="link"
                size="small"
                :loading="historyStore.rcTraceLoading[rc.id] || false"
                @click="toggleRcTrace(rc.id)"
              >
                {{ expandedRcIds.includes(rc.id) ? '收起' : '追溯' }}
              </a-button>
            </div>
            <a-typography-text type="secondary" style="font-size: 12px">
              抓取时间：{{ formatTime(rc.fetched_at) }}
            </a-typography-text>
            <!-- Expanded raw content trace -->
            <div v-if="expandedRcIds.includes(rc.id)" class="rc-trace-detail">
              <a-spin v-if="historyStore.rcTraceLoading[rc.id]" size="small" />
              <template v-else-if="historyStore.rcTraceCache[rc.id]">
                <a-descriptions :column="2" size="small" bordered>
                  <a-descriptions-item label="来源">
                    {{ historyStore.rcTraceCache[rc.id]!.source_name }}
                    ({{ historyStore.rcTraceCache[rc.id]!.source_type }})
                  </a-descriptions-item>
                  <a-descriptions-item label="状态">
                    <a-tag>{{ historyStore.rcTraceCache[rc.id]!.status }}</a-tag>
                  </a-descriptions-item>
                  <a-descriptions-item label="归属话题">
                    {{ historyStore.rcTraceCache[rc.id]!.topic_title || '未聚类' }}
                  </a-descriptions-item>
                  <a-descriptions-item label="去重 Canonical ID">
                    {{ historyStore.rcTraceCache[rc.id]!.dedup_canonical_id ?? '无' }}
                  </a-descriptions-item>
                </a-descriptions>
                <!-- Raw content events mini timeline -->
                <div v-if="historyStore.rcTraceCache[rc.id]!.events.length > 0" style="margin-top: 8px">
                  <a-typography-text strong style="font-size: 12px">事件链：</a-typography-text>
                  <div
                    v-for="evt in historyStore.rcTraceCache[rc.id]!.events"
                    :key="evt.id"
                    style="font-size: 12px; padding: 2px 0; color: #6b7280"
                  >
                    {{ evt.from_status || '(new)' }} → {{ evt.to_status }}
                    <span style="margin-left: 8px">{{ formatTime(evt.timestamp) }}</span>
                  </div>
                </div>
              </template>
            </div>
          </div>
        </div>

        <!-- Dedup stage -->
        <div v-else-if="stage.stage === 'dedup'" class="stage-content">
          <a-typography-text type="secondary">
            去重 {{ stage.summary.deduplicated_count }} 条
          </a-typography-text>
          <div v-if="stage.summary.reasons" style="margin-top: 4px">
            <a-tag v-for="reason in (stage.summary.reasons as string[])" :key="reason" size="small">
              {{ reason }}
            </a-tag>
          </div>
          <!-- Dedup events detail -->
          <div
            v-for="evt in stage.events"
            :key="evt.id"
            style="font-size: 12px; padding: 4px 0; color: #6b7280"
          >
            raw_content #{{ evt.entity_id }}:
            {{ (evt.metadata as Record<string, unknown>).reason }}
            <template v-if="(evt.metadata as Record<string, unknown>).canonical_id">
              → canonical #{{ (evt.metadata as Record<string, unknown>).canonical_id }}
            </template>
            <template v-if="(evt.metadata as Record<string, unknown>).similarity_score">
              (相似度: {{ ((evt.metadata as Record<string, unknown>).similarity_score as number).toFixed(2) }})
            </template>
          </div>
        </div>

        <!-- Cluster stage -->
        <div v-else-if="stage.stage === 'cluster'" class="stage-content">
          <a-typography-text type="secondary">
            聚类 {{ stage.summary.raw_content_count }} 条原始内容
          </a-typography-text>
          <div v-if="(stage.summary.cluster_batch_ids as string[])?.length" style="margin-top: 4px">
            <a-typography-text style="font-size: 12px" type="secondary">
              批次：{{ (stage.summary.cluster_batch_ids as string[]).join(', ') }}
            </a-typography-text>
          </div>
        </div>

        <!-- Score stage -->
        <div v-else-if="stage.stage === 'score'" class="stage-content">
          <a-descriptions :column="3" size="small" bordered>
            <a-descriptions-item label="综合评分">
              <a-typography-text strong>
                {{ (stage.summary.consensus_score as number)?.toFixed(1) }}
              </a-typography-text>
            </a-descriptions-item>
            <a-descriptions-item label="评分事件数">
              {{ stage.summary.score_event_count }}
            </a-descriptions-item>
          </a-descriptions>
          <!-- Heat signals detail -->
          <div v-if="stage.summary.heat_signals" style="margin-top: 8px">
            <a-descriptions :column="3" size="small" bordered>
              <a-descriptions-item
                v-for="(value, key) in (stage.summary.heat_signals as Record<string, number>)"
                :key="key"
                :label="signalLabel(key as string)"
              >
                <a-typography-text strong>
                  {{ typeof value === 'number' ? value.toFixed(2) : value }}
                </a-typography-text>
              </a-descriptions-item>
            </a-descriptions>
          </div>
        </div>

        <!-- Classify stage -->
        <div v-else-if="stage.stage === 'classify'" class="stage-content">
          <a-space>
            <a-typography-text type="secondary">分类结果：</a-typography-text>
            <a-tag :color="classificationColor(stage.summary.classification as string)">
              {{ stage.summary.classification }}
            </a-tag>
            <a-typography-text type="secondary">
              评分：{{ (stage.summary.consensus_score as number)?.toFixed(1) }}
            </a-typography-text>
          </a-space>
        </div>

        <!-- Material stage -->
        <div v-else-if="stage.stage === 'material'" class="stage-content">
          <a-typography-text type="secondary">
            {{ stage.summary.material_count }} 个素材
          </a-typography-text>
          <div v-if="trace.materials.length > 0" style="margin-top: 4px">
            <div
              v-for="mat in trace.materials"
              :key="mat.id"
              style="padding: 4px 0"
            >
              <a-space>
                <a-typography-text>素材 #{{ mat.id }}</a-typography-text>
                <a-tag>{{ mat.platform }}</a-tag>
                <a-tag :color="materialStatusColor(mat.status)">{{ materialStatusLabel(mat.status) }}</a-tag>
                <a-typography-text type="secondary" style="font-size: 12px">
                  {{ formatTime(mat.created_at) }}
                </a-typography-text>
              </a-space>
            </div>
          </div>
        </div>
      </a-timeline-item>
    </a-timeline>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import {
  CloudDownloadOutlined,
  CopyOutlined,
  ClusterOutlined,
  StarOutlined,
  TagOutlined,
  FileTextOutlined,
} from '@ant-design/icons-vue'
import type { TopicTrace } from '@/types/topic'
import { useHistoryStore } from '@/stores/history'

interface Props {
  trace: TopicTrace
}

defineProps<Props>()

const historyStore = useHistoryStore()

// Track expanded raw content IDs for trace drill-down
const expandedRcIds = ref<number[]>([])

function toggleRcTrace(rcId: number) {
  const idx = expandedRcIds.value.indexOf(rcId)
  if (idx >= 0) {
    expandedRcIds.value.splice(idx, 1)
  } else {
    expandedRcIds.value.push(rcId)
    historyStore.loadRawContentTrace(rcId)
  }
}

// Stage display config
function stageLabel(stage: string): string {
  const map: Record<string, string> = {
    fetch: '抓取',
    dedup: '去重',
    cluster: '聚类',
    score: '评分',
    classify: '分类',
    material: '素材生成',
  }
  return map[stage] || stage
}

function stageColor(stage: string): string {
  const map: Record<string, string> = {
    fetch: 'blue',
    dedup: 'cyan',
    cluster: 'purple',
    score: 'orange',
    classify: 'green',
    material: '#1677ff',
  }
  return map[stage] || 'gray'
}

function stageIcon(stage: string) {
  const map: Record<string, unknown> = {
    fetch: CloudDownloadOutlined,
    dedup: CopyOutlined,
    cluster: ClusterOutlined,
    score: StarOutlined,
    classify: TagOutlined,
    material: FileTextOutlined,
  }
  return map[stage] || CloudDownloadOutlined
}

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

function classificationColor(classification: string): string {
  const map: Record<string, string> = { hot: 'red', warm: 'orange', unknown: 'default' }
  return map[classification] || 'default'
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
</script>

<style scoped>
.trace-timeline {
  padding: 8px 0;
}
.stage-header {
  margin-bottom: 8px;
}
.stage-content {
  padding: 8px 0;
}
.rc-item {
  padding: 8px;
  margin-top: 8px;
  background: #f9fafb;
  border-radius: 4px;
}
.rc-trace-detail {
  margin-top: 8px;
  padding: 8px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 4px;
}
</style>
