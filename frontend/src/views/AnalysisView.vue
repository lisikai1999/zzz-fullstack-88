<template>
  <div class="analysis-view">
    <div class="analysis-controls">
      <el-row :gutter="16">
        <el-col :span="12">
          <el-card shadow="never">
            <template #header>
              <span class="card-title">Impact Analysis (Forward)</span>
            </template>
            <el-form :model="impactForm" label-width="80px" size="small" inline>
              <el-form-item label="Table">
                <el-select v-model="impactForm.table_id" placeholder="Select" filterable style="width: 180px">
                  <el-option v-for="t in store.tables" :key="t.id" :label="t.table_name" :value="t.id" />
                </el-select>
              </el-form-item>
              <el-form-item label="Depth">
                <el-input-number v-model="impactForm.max_depth" :min="1" :max="20" size="small" />
              </el-form-item>
              <el-form-item>
                <el-button type="primary" @click="runImpact" :loading="impactLoading">Analyze</el-button>
              </el-form-item>
            </el-form>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="never">
            <template #header>
              <span class="card-title">Root Cause (Backward)</span>
            </template>
            <el-form :model="rootCauseForm" label-width="80px" size="small" inline>
              <el-form-item label="Table">
                <el-select v-model="rootCauseForm.table_id" placeholder="Select" filterable style="width: 180px">
                  <el-option v-for="t in store.tables" :key="t.id" :label="t.table_name" :value="t.id" />
                </el-select>
              </el-form-item>
              <el-form-item label="Depth">
                <el-input-number v-model="rootCauseForm.max_depth" :min="1" :max="20" size="small" />
              </el-form-item>
              <el-form-item>
                <el-button type="warning" @click="runRootCause" :loading="rootCauseLoading">Trace</el-button>
              </el-form-item>
            </el-form>
          </el-card>
        </el-col>
      </el-row>
    </div>

    <div class="analysis-graph-container">
      <div class="graph-area">
        <LineageGraph
          :tables="store.tables"
          :table-edges="store.tableEdges"
          :columns="store.columns"
          :column-edges="store.columnEdges"
          :view-mode="store.viewMode"
          :highlighted-nodes="store.highlightedNodes"
          :highlighted-edges="store.highlightedEdges"
          @node-selected="onNodeSelected"
        />
      </div>
      <div class="result-panel" v-if="store.analysisResult">
        <div class="result-header">
          <el-tag :type="store.analysisType === 'impact' ? 'danger' : 'warning'" size="small">
            {{ store.analysisType === 'impact' ? 'IMPACT' : 'ROOT CAUSE' }}
          </el-tag>
          <el-button size="small" text @click="store.clearHighlight()">Clear</el-button>
        </div>
        <div class="result-source">
          <strong>{{ store.analysisType === 'impact' ? 'Source' : 'Target' }}:</strong>
          {{ store.analysisResult.source || store.analysisResult.target }}
        </div>
        <div class="result-items">
          <div
            v-for="item in (store.analysisResult.affected || store.analysisResult.upstream)"
            :key="item.id"
            class="result-item"
            :style="{ paddingLeft: item.depth * 16 + 'px' }"
          >
            <span class="depth-indicator">{{ '→'.repeat(item.depth) }}</span>
            <span class="item-name">{{ item.name }}</span>
            <el-tag size="small" type="info">depth {{ item.depth }}</el-tag>
          </div>
        </div>
        <div v-if="store.analysisResult.affected_pipelines?.length" class="affected-pipelines">
          <strong>Affected Pipelines:</strong>
          <el-tag v-for="p in store.analysisResult.affected_pipelines" :key="p.id" size="small" type="danger" class="pipeline-tag">
            {{ p.name }}
          </el-tag>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useLineageStore } from '../stores/lineage'
import LineageGraph from '../components/lineage/LineageGraph.vue'

const store = useLineageStore()
const impactForm = ref({ table_id: null, max_depth: 10 })
const rootCauseForm = ref({ table_id: null, max_depth: 10 })
const impactLoading = ref(false)
const rootCauseLoading = ref(false)

onMounted(async () => {
  await store.fetchGraph()
  await store.fetchTables()
})

async function runImpact() {
  if (!impactForm.value.table_id) return
  impactLoading.value = true
  try {
    await store.runImpactAnalysis(impactForm.value.table_id, impactForm.value.max_depth)
  } finally {
    impactLoading.value = false
  }
}

async function runRootCause() {
  if (!rootCauseForm.value.table_id) return
  rootCauseLoading.value = true
  try {
    await store.runRootCauseAnalysis(rootCauseForm.value.table_id, rootCauseForm.value.max_depth)
  } finally {
    rootCauseLoading.value = false
  }
}

function onNodeSelected(node) {
  store.selectedNode = node
}
</script>

<style scoped>
.analysis-view {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.analysis-controls {
  margin-bottom: 12px;
}
.card-title {
  font-weight: 600;
  font-size: 14px;
}
.analysis-graph-container {
  flex: 1;
  display: flex;
  overflow: hidden;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  background: white;
}
.graph-area {
  flex: 1;
  position: relative;
}
.result-panel {
  width: 300px;
  padding: 16px;
  border-left: 1px solid #e4e7ed;
  overflow-y: auto;
  background: #fafafa;
}
.result-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.result-source {
  font-size: 13px;
  margin-bottom: 12px;
  padding: 8px;
  background: white;
  border-radius: 4px;
}
.result-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.result-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  padding: 4px 8px;
  background: white;
  border-radius: 3px;
}
.depth-indicator {
  color: #909399;
  font-size: 10px;
}
.item-name {
  font-weight: 500;
}
.affected-pipelines {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #e4e7ed;
  font-size: 13px;
}
.pipeline-tag {
  margin: 4px 4px 0 0;
}
</style>
