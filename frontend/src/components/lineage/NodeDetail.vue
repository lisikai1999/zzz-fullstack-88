<template>
  <div class="node-detail">
    <div class="detail-header">
      <h3>{{ node.table_name || node.label }}</h3>
      <el-button size="small" text @click="$emit('close')">Close</el-button>
    </div>
    <el-divider />
    <div class="detail-info" v-if="node">
      <p><strong>Schema:</strong> {{ node.schema_name || 'default' }}</p>
      <p><strong>Type:</strong> {{ node.table_type || 'table' }}</p>
    </div>
    <el-divider />
    <div class="detail-actions">
      <el-button size="small" @click="$emit('show-upstream')">Highlight Upstream</el-button>
      <el-button size="small" @click="$emit('show-downstream')">Highlight Downstream</el-button>
    </div>
    <el-divider />
    <div class="detail-actions">
      <el-button size="small" type="danger" @click="$emit('impact')">Impact Analysis</el-button>
      <el-button size="small" type="warning" @click="$emit('root-cause')">Root Cause</el-button>
    </div>
  </div>
</template>

<script setup>
defineProps({ node: Object })
defineEmits(['show-upstream', 'show-downstream', 'impact', 'root-cause', 'close'])
</script>

<style scoped>
.node-detail {
  padding: 16px;
}
.detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.detail-header h3 {
  font-size: 14px;
  margin: 0;
}
.detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.detail-info p {
  font-size: 13px;
  color: #606266;
  margin: 6px 0;
}
</style>
