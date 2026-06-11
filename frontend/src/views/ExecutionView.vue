<template>
  <div class="execution-view">
    <div class="exec-header">
      <h2>Pipeline Runs</h2>
      <el-button size="small" @click="refresh">Refresh</el-button>
    </div>

    <el-table :data="store.runs" stripe style="width: 100%" @row-click="selectRun" highlight-current-row>
      <el-table-column prop="id" label="Run ID" width="80" />
      <el-table-column prop="pipeline_id" label="Pipeline" width="100" />
      <el-table-column prop="status" label="Status" width="120">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small" :class="{ 'status-pulse': row.status === 'running' }">
            {{ row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="triggered_by" label="Trigger" width="100" />
      <el-table-column prop="started_at" label="Started" />
      <el-table-column prop="finished_at" label="Finished" />
      <el-table-column label="Actions" width="120">
        <template #default="{ row }">
          <el-button v-if="row.status === 'running'" size="small" type="danger" @click.stop="cancel(row.id)">Cancel</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div v-if="store.currentRun" class="run-detail">
      <div class="run-detail-header">
        <h3>
          Run #{{ store.currentRun.id }}
          <el-tag :type="statusType(store.currentRun.status)" size="small" :class="{ 'status-pulse': store.currentRun.status === 'running' }">
            {{ store.currentRun.status }}
          </el-tag>
        </h3>
        <el-tag v-if="sseConnected" type="success" size="small">LIVE</el-tag>
      </div>
      <div class="node-executions">
        <div v-for="ne in store.currentRun.node_executions" :key="ne.id" class="node-exec-item" :class="ne.status">
          <span class="node-label">{{ ne.label || ne.node_key }}</span>
          <el-tag :type="statusType(ne.status)" size="small" :class="{ 'status-pulse': ne.status === 'running' }">
            {{ ne.status }}
          </el-tag>
          <span v-if="ne.started_at" class="time-info">{{ ne.started_at }}</span>
          <span v-if="ne.error_message" class="error-msg">{{ ne.error_message }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useExecutionStore } from '../stores/execution'
import { cancelRun } from '../api/executions'

const store = useExecutionStore()
const sseConnected = ref(false)

onMounted(() => { store.fetchRuns() })
onUnmounted(() => { store.disconnectSSE() })

function refresh() { store.fetchRuns() }

async function selectRun(row) {
  await store.fetchRun(row.id)
  if (row.status === 'running') {
    store.connectSSE(row.id)
    sseConnected.value = true
  } else {
    store.disconnectSSE()
    sseConnected.value = false
  }
}

async function cancel(runId) {
  await cancelRun(runId)
  store.disconnectSSE()
  sseConnected.value = false
  store.fetchRuns()
}

function statusType(status) {
  const map = { success: 'success', failed: 'danger', running: 'primary', pending: 'info', skipped: 'warning', cancelled: 'warning' }
  return map[status] || 'info'
}
</script>

<style scoped>
.execution-view { padding: 0; }
.exec-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.exec-header h2 { font-size: 18px; }
.run-detail {
  margin-top: 24px;
  padding: 16px;
  background: white;
  border-radius: 4px;
  border: 1px solid #e4e7ed;
}
.run-detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.run-detail-header h3 {
  font-size: 15px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.node-executions { display: flex; flex-direction: column; gap: 8px; }
.node-exec-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  background: #f5f7fa;
  border-radius: 4px;
  border-left: 3px solid #909399;
  transition: border-color 0.3s, background 0.3s;
}
.node-exec-item.running { border-left-color: #409eff; background: #ecf5ff; }
.node-exec-item.success { border-left-color: #67c23a; }
.node-exec-item.failed { border-left-color: #f56c6c; background: #fef0f0; }
.node-exec-item.skipped { border-left-color: #e6a23c; }
.node-label { font-weight: 500; min-width: 120px; }
.time-info { font-size: 12px; color: #909399; }
.error-msg { color: #f56c6c; font-size: 12px; }

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.6; }
}
.status-pulse { animation: pulse 1.5s infinite; }
</style>
