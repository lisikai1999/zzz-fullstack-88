<template>
  <el-dialog v-model="visible" title="Parse SQL" width="600px" @close="$emit('update:modelValue', false)">
    <el-input
      v-model="sqlText"
      type="textarea"
      :rows="10"
      placeholder="Paste your SQL here (SELECT, INSERT INTO...SELECT, CREATE TABLE AS...)"
    />
    <template #footer>
      <el-button @click="visible = false">Cancel</el-button>
      <el-button type="primary" :loading="loading" @click="submit">Parse & Store</el-button>
    </template>
    <div v-if="result" class="result-box">
      <p><strong>Tables created:</strong> {{ result.tables_created }}</p>
      <p><strong>Edges created:</strong> {{ result.edges_created }}</p>
      <div v-for="(stmt, idx) in result.statements" :key="idx" class="stmt-result">
        <p><strong>[{{ stmt.statement_type }}]</strong> {{ stmt.source_tables.join(', ') }} → {{ stmt.target_table || '(select only)' }}</p>
        <ul>
          <li v-for="(m, mi) in stmt.column_mappings" :key="mi">
            {{ m.source_table }}.{{ m.source_column }} → {{ m.target_table }}.{{ m.target_column }}
            <el-tag size="small" type="info">{{ m.transformation }}</el-tag>
          </li>
        </ul>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { parseSql } from '../../api/lineage'

const props = defineProps({ modelValue: Boolean })
const emit = defineEmits(['update:modelValue', 'submitted'])

const visible = ref(props.modelValue)
const sqlText = ref('')
const loading = ref(false)
const result = ref(null)

watch(() => props.modelValue, (v) => { visible.value = v })
watch(visible, (v) => { if (!v) emit('update:modelValue', false) })

async function submit() {
  if (!sqlText.value.trim()) return
  loading.value = true
  result.value = null
  try {
    const { data } = await parseSql(sqlText.value)
    result.value = data
    emit('submitted')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.result-box {
  margin-top: 16px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 4px;
  font-size: 13px;
}
.stmt-result {
  margin-top: 8px;
}
.stmt-result ul {
  padding-left: 16px;
  margin-top: 4px;
}
.stmt-result li {
  margin: 2px 0;
}
</style>
