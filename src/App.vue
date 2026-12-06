<template>
  <el-config-provider>
    <div class="app-shell">
      <header class="app-header">
        <h1>账号</h1>
      </header>
      <main class="app-body">
        <AccountsPage />
      </main>
    </div>
  </el-config-provider>
</template>

<script setup lang="ts">
import AccountsPage from "./pages/AccountsPage.vue";
</script>

<style>
body {
  margin: 0;
  font-family: system-ui, sans-serif;
  background: #f5f7fa;
}
.app-header {
  padding: 16px 24px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
}
.app-header h1 {
  margin: 0;
  font-size: 18px;
}
.app-body {
  padding: 24px;
}
</style>
