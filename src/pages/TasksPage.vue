<template>
  <div>
    <div class="toolbar">
      <el-select v-model="form.account_id" placeholder="选择账号" style="width: 160px">
        <el-option v-for="a in accounts" :key="a.id" :label="a.name" :value="a.id" />
      </el-select>
      <el-input v-model="form.url" placeholder="作业链接" style="width: 300px" />
      <el-select v-model="form.mode" style="width: 120px">
        <el-option label="答完确认" value="confirm" />
        <el-option label="全自动" value="auto" />
        <el-option label="混合" value="hybrid" />
      </el-select>
      <el-button type="primary" @click="create">新建任务</el-button>
    </div>

    <el-table :data="tasks" style="width: 100%" @row-click="select">
      <el-table-column prop="url" label="链接" />
      <el-table-column prop="status" label="状态" width="130" />
      <el-table-column prop="progress" label="进度" width="70" />
      <el-table-column label="操作" width="300">
        <template #default="{ row }">
          <el-button size="small" type="primary" @click.stop="start(row)">开始</el-button>
          <el-button size="small" @click.stop="pause(row.id)">暂停</el-button>
          <el-button size="small" @click.stop="confirm(row.id)">确认交卷</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-card v-if="logs.length" class="logs" header="运行日志">
      <div v-for="(line, i) in logs" :key="i" class="log-line">
        <span class="log-step">{{ line.step }}</span>
        <span :class="['log-level', line.level]">{{ line.level }}</span>
        <span>{{ line.detail }}</span>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { createApi, type Task } from "../api";

const tasks = ref<Task[]>([]);
const accounts = ref<{ id: string; name: string }[]>([]);
const logs = ref<{ step: string; level: string; detail: string }[]>([]);
const selected = ref<number | null>(null);
const form = reactive({ account_id: "", url: "", mode: "confirm" });
let timer: number | undefined;

async function api() {
  const info = await (window as any).examConsole?.getSidecarInfo?.();
  if (!info) throw new Error("sidecar not ready");
  return createApi(`http://127.0.0.1:${info.port}`, info.token);
}

async function refresh(): Promise<void> {
  const client = await api();
  tasks.value = await client.listTasks();
  accounts.value = await (window as any).examConsole.listAccounts();
  if (selected.value) logs.value = await client.getTaskEvents(selected.value);
}

function select(row: Task): void {
  selected.value = row.id;
  refresh().catch(() => undefined);
}

async function create(): Promise<void> {
  if (!form.account_id || !form.url) {
    ElMessage.warning("先选择账号并填写链接");
    return;
  }
  const created = await (await api()).createTask({ ...form });
  form.url = "";
  selected.value = created.id;
  await refresh();
}

async function start(row: Task): Promise<void> {
  selected.value = row.id;
  try {
    await (window as any).examConsole.startTask({ id: row.id, account_id: row.account_id, url: row.url });
    ElMessage.success("任务已启动，右侧浏览器会打开作业页");
  } catch (error) {
    ElMessage.error(`启动失败：${String(error)}`);
  }
  await refresh();
}

async function pause(id: number): Promise<void> {
  await (await api()).pauseTask(id);
  await refresh();
}

async function confirm(id: number): Promise<void> {
  await (await api()).confirmTask(id);
  await refresh();
}

onMounted(() => {
  refresh().catch(() => undefined);
  timer = window.setInterval(() => {
    refresh().catch(() => undefined);
  }, 2000);
});

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer);
});
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
.logs {
  margin-top: 16px;
}
.log-line {
  font-family: ui-monospace, monospace;
  font-size: 12px;
  line-height: 1.8;
}
.log-step {
  display: inline-block;
  width: 70px;
  color: #909399;
}
.log-level {
  display: inline-block;
  width: 64px;
  text-transform: uppercase;
}
.log-level.error {
  color: #f56c6c;
}
.log-level.warning {
  color: #e6a23c;
}
</style>
