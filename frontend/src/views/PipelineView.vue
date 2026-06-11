<template>
  <div class="pipeline-view">
    <div class="pipeline-header">
      <el-select v-model="selectedPipelineId" placeholder="Select Pipeline" @change="loadPipeline" style="width: 240px">
        <el-option v-for="p in store.pipelines" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-button size="small" type="primary" @click="showCreateDialog = true">New Pipeline</el-button>
      <el-button size="small" @click="save" :disabled="!selectedPipelineId">Save Layout</el-button>
      <el-button size="small" type="warning" @click="validateDag" :disabled="!selectedPipelineId">Validate DAG</el-button>
      <el-button size="small" type="success" @click="runPipeline" :disabled="!selectedPipelineId">Run</el-button>
    </div>
    <div class="pipeline-workspace">
      <NodePalette @drag-start="onDragStart" />
      <PipelineCanvas
        :nodes="store.nodes"
        :edges="store.edges"
        @node-added="onNodeAdded"
        @edge-added="onEdgeAdded"
        @node-selected="onNodeSelected"
        @node-moved="onNodeMoved"
        @drop="onCanvasDrop"
        ref="canvasRef"
      />
      <NodeConfigDrawer
        v-model="showDrawer"
        :node="store.selectedNode"
        @save="onNodeConfigSave"
        @delete="onNodeDelete"
      />
    </div>

    <el-dialog v-model="showCreateDialog" title="Create Pipeline" width="400px">
      <el-form :model="newPipeline" label-width="80px">
        <el-form-item label="Name"><el-input v-model="newPipeline.name" /></el-form-item>
        <el-form-item label="Schedule"><el-input v-model="newPipeline.schedule" placeholder="cron expression (optional)" /></el-form-item>
        <el-form-item label="Desc"><el-input v-model="newPipeline.description" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">Cancel</el-button>
        <el-button type="primary" @click="createNew">Create</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { usePipelineStore } from '../stores/pipeline'
import { createPipeline } from '../api/pipelines'
import { triggerRun } from '../api/executions'
import NodePalette from '../components/pipeline/NodePalette.vue'
import PipelineCanvas from '../components/pipeline/PipelineCanvas.vue'
import NodeConfigDrawer from '../components/pipeline/NodeConfigDrawer.vue'

const store = usePipelineStore()
const selectedPipelineId = ref(null)
const showCreateDialog = ref(false)
const showDrawer = ref(false)
const canvasRef = ref(null)
const dragNodeType = ref(null)
const newPipeline = ref({ name: '', description: '', schedule: '' })

onMounted(() => { store.fetchPipelines() })

async function loadPipeline(id) {
  await store.fetchPipeline(id)
}

async function save() {
  await store.saveCurrentLayout(selectedPipelineId.value)
  ElMessage.success('Layout saved')
}

async function validateDag() {
  const result = await store.validate(selectedPipelineId.value)
  if (result.valid) {
    ElMessage.success('DAG is valid - no cycles detected')
  } else {
    ElMessage.error(`Cycle detected: ${result.cycle_nodes.join(', ')}`)
  }
}

async function runPipeline() {
  const { data } = await triggerRun(selectedPipelineId.value)
  ElMessage.success(`Run started: #${data.run_id}`)
}

async function createNew() {
  await createPipeline(newPipeline.value)
  await store.fetchPipelines()
  showCreateDialog.value = false
  newPipeline.value = { name: '', description: '', schedule: '' }
  ElMessage.success('Pipeline created')
}

function onDragStart(nodeType) {
  dragNodeType.value = nodeType
}

function onCanvasDrop(event) {
  if (!dragNodeType.value) return
  const key = `node_${Date.now()}`
  store.addNode({
    node_key: key,
    node_type: dragNodeType.value,
    label: `${dragNodeType.value} (${key.slice(-4)})`,
    config: {},
    position_x: event.x,
    position_y: event.y,
  })
  dragNodeType.value = null
}

function onNodeAdded(node) {
  store.addNode(node)
}

function onEdgeAdded(edge) {
  store.addEdge(edge)
}

function onNodeSelected(node) {
  store.selectedNode = node
  showDrawer.value = true
}

function onNodeMoved(nodeKey, x, y) {
  store.updateNodePosition(nodeKey, x, y)
}

function onNodeConfigSave(updatedNode) {
  const idx = store.nodes.findIndex(n => n.node_key === updatedNode.node_key)
  if (idx >= 0) store.nodes[idx] = { ...store.nodes[idx], ...updatedNode }
  showDrawer.value = false
}

function onNodeDelete(nodeKey) {
  store.removeNode(nodeKey)
  showDrawer.value = false
}
</script>

<style scoped>
.pipeline-view {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.pipeline-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
}
.pipeline-workspace {
  flex: 1;
  display: flex;
  overflow: hidden;
}
</style>
