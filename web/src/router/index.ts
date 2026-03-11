import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'dashboard', component: () => import('@/views/DashboardView.vue') },
    { path: '/pipeline', name: 'pipeline', component: () => import('@/views/PipelineView.vue') },
    { path: '/topics', name: 'topics', component: () => import('@/views/TopicsView.vue') },
    { path: '/materials', name: 'materials', component: () => import('@/views/MaterialsView.vue') },
    {
      path: '/materials/:id',
      name: 'material-detail',
      component: () => import('@/views/MaterialDetailView.vue'),
      props: true,
    },
    { path: '/history', name: 'history', component: () => import('@/views/HistoryView.vue') },
    {
      path: '/history/trace/:id',
      name: 'trace-detail',
      component: () => import('@/views/TraceDetailView.vue'),
      props: true,
    },
    { path: '/sources', name: 'sources', component: () => import('@/views/SourcesView.vue') },
    { path: '/costs', name: 'costs', component: () => import('@/views/CostsView.vue') },
    { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue') },
  ],
})

export default router
