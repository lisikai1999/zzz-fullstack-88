<template>
  <div class="lineage-toolbar">
    <el-button-group>
      <el-button :type="viewMode === 'table' ? 'primary' : ''" size="small" @click="$emit('toggle-level', 'table')">
        Table Level
      </el-button>
      <el-button :type="viewMode === 'column' ? 'primary' : ''" size="small" @click="$emit('toggle-level', 'column')">
        Column Level
      </el-button>
    </el-button-group>
    <el-button size="small" type="success" @click="$emit('parse-sql')">Parse SQL</el-button>
    <el-button size="small" @click="$emit('refresh')">Refresh</el-button>
  </div>
</template>

<script setup>
defineProps({ viewMode: String })
defineEmits(['toggle-level', 'parse-sql', 'refresh'])
</script>

<style scoped>
.lineage-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
}
</style>
