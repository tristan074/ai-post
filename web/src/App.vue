<template>
  <a-config-provider :theme="themeConfig">
    <AppLayout />
  </a-config-provider>
</template>

<script setup lang="ts">
import { theme } from 'ant-design-vue'
import AppLayout from './components/AppLayout.vue'

const themeConfig = {
  token: {
    colorPrimary: '#0D9488',
  },
  algorithm: theme.compactAlgorithm,
}
</script>
