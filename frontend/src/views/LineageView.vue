<template>
  <div class="lineage-view">
    <LineageToolbar
      @parse-sql="showSqlDialog = true"
      @toggle-level="toggleLevel"
      @refresh="refresh"
      :view-mode="store.viewMode"
    />
    <div class="lineage-content">
      <div class="graph-panel">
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
      <div class="side-panel" v-if="store.selectedNode || store.analysisResult">
        <NodeDetail
          v-if="store.selectedNode"
          :node="store.selectedNode"
          @show-upstream="showUpstream"
          @show-downstream="showDownstream"
          @impact="runImpact"
          @root-cause="runRootCause"
          @close="closePanel"
        />
        <div v-if="store.analysisResult" class="analysis-inline">
          <div class="analysis-header">
            <el-tag :type="store.analysisType === 'impact' ? 'danger' : 'warning'" size="small">
              {{ store.analysisType === 'impact' ? 'IMPACT' : 'ROOT CAUSE' }}
            </el-tag>
            <el-button size="small" text @click="store.clearHighlight()">Clear</el-button>
          </div>
          <div class="analysis-items">
            <div
              v-for="item in (store.analysisResult.affected || store.analysisResult.upstream)"
              :key="item.id"
              class="analysis-item"
            >
              <span class="depth-bar" :style="{ width: item.depth * 8 + 'px' }"></span>
              <span>{{ item.name }}</span>
              <el-tag size="small" type="info">{{ item.depth }}</el-tag>
            </div>
          </div>
          <div v-if="store.analysisResult.affected_pipelines?.length" class="affected-pipelines">
            <strong>Affected Pipelines:</strong>
            <div class="pipeline-tags">
              <el-tag v-for="p in store.analysisResult.affected_pipelines" :key="p.id" size="small" type="danger">{{ p.name }}</el-tag>
            </div>
          </div>
        </div>
      </div>
    </div>
    <SqlInputDialog v-model="showSqlDialog" @submitted="refresh" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useLineageStore } from '../stores/lineage'
import LineageGraph from '../components/lineage/LineageGraph.vue'
import LineageToolbar from '../components/lineage/LineageToolbar.vue'
import NodeDetail from '../components/lineage/NodeDetail.vue'
import SqlInputDialog from '../components/lineage/SqlInputDialog.vue'

const store = useLineageStore()
const showSqlDialog = ref(false)

onMounted(() => { store.fetchGraph() })

function toggleLevel(level) {
  store.viewMode = level
  store.clearHighlight()
  store.fetchGraph()
}

function refresh() {
  store.fetchGraph()
}

function onNodeSelected(node) {
  store.selectedNode = node
}

async function showUpstream() {
  if (store.selectedNode) {
    await store.highlightUpstream(store.selectedNode.id)
  }
}

async function showDownstream() {
  if (store.selectedNode) {
    await store.highlightDownstream(store.selectedNode.id)
  }
}

async function runImpact() {
  if (store.selectedNode) {
    await store.runImpactAnalysis(store.selectedNode.id)
  }
}

async function runRootCause() {
  if (store.selectedNode) {
    await store.runRootCauseAnalysis(store.selectedNode.id)
  }
}

function closePanel() {
  store.selectedNode = null
  store.clearHighlight()
}
</script>

<style scoped>
.lineage-view {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.lineage-content {
  flex: 1;
  display: flex;
  overflow: hidden;
}
.graph-panel {
  flex: 1;
  position: relative;
}
.side-panel {
  width: 300px;
  display: flex;
  flex-direction: column;
  border-left: 1px solid #e4e7ed;
  overflow-y: auto;
  background: white;
}
.analysis-inline {
  padding: 12px 16px;
  border-top: 1px solid #e4e7ed;
}
.analysis-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.analysis-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 300px;
  overflow-y: auto;
}
.analysis-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  padding: 4px 0;
}
.depth-bar {
  height: 3px;
  background: #f56c6c;
  border-radius: 2px;
  min-width: 4px;
}
.affected-pipelines {
  margin-top: 12px;
  font-size: 12px;
}
.pipeline-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 4px;
}
</style>
