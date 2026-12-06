<template>
  <el-config-provider>
    <div class="app-shell">
      <header class="app-header">
        <h1>考试工作台</h1>
      </header>
      <div class="app-main">
        <aside class="app-side">
          <el-alert
            v-if="showGuide"
            title="三步开始"
            type="info"
            :closable="true"
            class="guide"
            @close="dismissGuide"
          >
            1. 「设置」填 API 地址、Key 和模型并保存；2. 「账号」添加账号并扫码登录；
            3. 「任务」选账号、粘贴链接，点「开始」。
          </el-alert>
          <el-tabs v-model="tab">
            <el-tab-pane label="账号" name="accounts">
              <AccountsPage />
            </el-tab-pane>
            <el-tab-pane label="任务" name="tasks">
              <TasksPage />
            </el-tab-pane>
            <el-tab-pane label="设置" name="settings">
              <SettingsPage />
            </el-tab-pane>
          </el-tabs>
        </aside>
        <section ref="browserHost" class="app-browser">
          <span class="hint">浏览器区域</span>
        </section>
      </div>
    </div>
  </el-config-provider>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import AccountsPage from "./pages/AccountsPage.vue";
import SettingsPage from "./pages/SettingsPage.vue";
import TasksPage from "./pages/TasksPage.vue";

const tab = ref("accounts");
const showGuide = ref(localStorage.getItem("exam-console-guided") !== "1");

function dismissGuide(): void {
  localStorage.setItem("exam-console-guided", "1");
  showGuide.value = false;
}
const browserHost = ref<HTMLElement | null>(null);
let observer: ResizeObserver | null = null;

function reportBounds(): void {
  const el = browserHost.value;
  if (!el) return;
  const rect = el.getBoundingClientRect();
  (window as any).examConsole?.setBrowserBounds?.({
    x: Math.round(rect.left),
    y: Math.round(rect.top),
    width: Math.round(rect.width),
    height: Math.round(rect.height),
  });
}

onMounted(() => {
  reportBounds();
  observer = new ResizeObserver(reportBounds);
  if (browserHost.value) observer.observe(browserHost.value);
  window.addEventListener("resize", reportBounds);
});

onBeforeUnmount(() => {
  observer?.disconnect();
  window.removeEventListener("resize", reportBounds);
});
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
.app-main {
  display: flex;
  height: calc(100vh - 57px);
}
.guide {
  margin-bottom: 12px;
}
.app-side {
  width: 400px;
  flex: none;
  overflow: auto;
  padding: 16px;
  box-sizing: border-box;
  background: #f5f7fa;
}
.app-browser {
  flex: 1;
  background: #1f1f1f;
  display: flex;
  align-items: center;
  justify-content: center;
}
.app-browser .hint {
  color: #888;
  font-size: 12px;
}
</style>
