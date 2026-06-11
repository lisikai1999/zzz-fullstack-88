<template>
  <div class="node-palette">
    <h4>Node Types</h4>
    <div
      v-for="type in nodeTypes"
      :key="type.key"
      class="palette-item"
      draggable="true"
      @dragstart="onDragStart($event, type.key)"
    >
      <el-icon><component :is="type.icon" /></el-icon>
      <span>{{ type.label }}</span>
    </div>
  </div>
</template>

<script setup>
import { Document, Monitor, Timer } from '@element-plus/icons-vue'

const emit = defineEmits(['drag-start'])

const nodeTypes = [
  { key: 'sql_task', label: 'SQL Task', icon: Document },
  { key: 'python_task', label: 'Python Task', icon: Monitor },
  { key: 'sensor', label: 'Sensor', icon: Timer },
]

function onDragStart(event, nodeType) {
  event.dataTransfer.setData('node-type', nodeType)
  emit('drag-start', nodeType)
}
</script>

<style scoped>
.node-palette {
  width: 160px;
  padding: 12px;
  background: white;
  border-right: 1px solid #e4e7ed;
}
.node-palette h4 {
  font-size: 13px;
  margin-bottom: 12px;
  color: #606266;
}
.palette-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 8px;
  background: #f5f7fa;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  cursor: grab;
  font-size: 13px;
}
.palette-item:hover {
  border-color: #409eff;
  background: #ecf5ff;
}
</style>
