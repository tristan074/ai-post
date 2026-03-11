<template>
  <a-layout style="min-height: 100vh">
    <a-layout-sider :width="220" theme="light" style="border-right: 1px solid #E5E7EB">
      <div class="logo">ai-post</div>
      <a-menu
        mode="inline"
        :selected-keys="selectedKeys"
        @click="onMenuClick"
      >
        <a-menu-item v-for="item in menuItems" :key="item.path">
          <template #icon><component :is="item.icon" /></template>
          {{ item.label }}
        </a-menu-item>
      </a-menu>
    </a-layout-sider>
    <a-layout>
      <a-layout-content style="padding: 24px; background: #F9FAFB">
        <router-view />
      </a-layout-content>
    </a-layout>
  </a-layout>
</template>

<script setup lang="ts">
import { computed, type Component } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  DashboardOutlined,
  ThunderboltOutlined,
  FileSearchOutlined,
  EditOutlined,
  HistoryOutlined,
  CloudDownloadOutlined,
  DollarOutlined,
  SettingOutlined,
} from '@ant-design/icons-vue'

interface MenuItem {
  path: string
  label: string
  icon: Component
}

const router = useRouter()
const route = useRoute()

const menuItems: MenuItem[] = [
  { path: '/', label: 'Dashboard', icon: DashboardOutlined },
  { path: '/pipeline', label: '管道控制台', icon: ThunderboltOutlined },
  { path: '/topics', label: '候选话题', icon: FileSearchOutlined },
  { path: '/materials', label: '素材管理', icon: EditOutlined },
  { path: '/history', label: '历史记录', icon: HistoryOutlined },
  { path: '/sources', label: '消息源', icon: CloudDownloadOutlined },
  { path: '/costs', label: '成本报告', icon: DollarOutlined },
  { path: '/settings', label: '系统配置', icon: SettingOutlined },
]

const selectedKeys = computed(() => [route.path])

const onMenuClick = ({ key }: { key: string }) => {
  router.push(key)
}
</script>

<style scoped>
.logo {
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 600;
  color: #0D9488;
  border-bottom: 1px solid #E5E7EB;
}
</style>
