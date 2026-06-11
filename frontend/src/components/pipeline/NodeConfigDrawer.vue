<template>
  <el-drawer v-model="visible" title="Node Configuration" direction="rtl" size="320px" @close="$emit('update:modelValue', false)">
    <template v-if="node">
      <el-form label-width="70px" size="small">
        <el-form-item label="Key">
          <el-input :model-value="node.node_key" disabled />
        </el-form-item>
        <el-form-item label="Label">
          <el-input v-model="editNode.label" />
        </el-form-item>
        <el-form-item label="Type">
          <el-select v-model="editNode.node_type" style="width: 100%">
            <el-option value="sql_task" label="SQL Task" />
            <el-option value="python_task" label="Python Task" />
            <el-option value="sensor" label="Sensor" />
          </el-select>
        </el-form-item>
        <el-form-item label="SQL" v-if="editNode.node_type === 'sql_task'">
          <el-input v-model="editNode.config.sql" type="textarea" :rows="4" placeholder="SELECT ..." />
        </el-form-item>
        <el-form-item label="Timeout">
          <el-input-number v-model="editNode.config.timeout" :min="1" :max="3600" />
        </el-form-item>
        <el-form-item label="Retries">
          <el-input-number v-model="editNode.config.retries" :min="0" :max="10" />
        </el-form-item>
      </el-form>
      <div class="drawer-actions">
        <el-button type="primary" size="small" @click="save">Save</el-button>
        <el-button type="danger" size="small" @click="$emit('delete', node.node_key)">Delete Node</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({ modelValue: Boolean, node: Object })
const emit = defineEmits(['update:modelValue', 'save', 'delete'])

const visible = ref(props.modelValue)
const editNode = ref({})

watch(() => props.modelValue, v => { visible.value = v })
watch(visible, v => { if (!v) emit('update:modelValue', false) })
watch(() => props.node, (n) => {
  if (n) {
    editNode.value = { ...n, config: { ...n.config } }
  }
}, { immediate: true })

function save() {
  emit('save', { ...editNode.value })
}
</script>

<style scoped>
.drawer-actions {
  display: flex;
  gap: 8px;
  margin-top: 16px;
  padding: 0 20px;
}
</style>
