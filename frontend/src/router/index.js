import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/lineage' },
  { path: '/lineage', component: () => import('../views/LineageView.vue') },
  { path: '/pipelines', component: () => import('../views/PipelineView.vue') },
  { path: '/executions', component: () => import('../views/ExecutionView.vue') },
  { path: '/analysis', component: () => import('../views/AnalysisView.vue') },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
