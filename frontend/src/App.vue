<template>
  <el-container class="app-container">
    <el-header class="app-header">
      <h1 class="app-title">Data Lineage & Pipeline</h1>
      <el-menu mode="horizontal" :router="true" :default-active="$route.path" class="nav-menu">
        <el-menu-item index="/lineage">Lineage</el-menu-item>
        <el-menu-item index="/pipelines">Pipelines</el-menu-item>
        <el-menu-item index="/executions">Executions</el-menu-item>
        <el-menu-item index="/analysis">Analysis</el-menu-item>
      </el-menu>
    </el-header>
    <el-main class="app-main">
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup>
</script>
