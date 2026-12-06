<template>
  <div>
    <div class="toolbar">
      <el-select v-model="form.account_id" placeholder="选择账号" style="width: 160px">
        <el-option v-for="a in accounts" :key="a.id" :label="a.name" :value="a.id" />
      </el-select>
      <el-input v-model="form.url" placeholder="作业链接" style="width: 320px" />
      <el-select v-model="form.mode" style="width: 120px">
        <el-option label="答完确认" value="confirm" />
        <el-option label="全自动" value="auto" />
        <el-option label="混合" value="hybrid" />
      </el-select>
      <el-button type="primary" @click="create">新建任务</el-button>
    </div>

    <el-table :data="tasks" style="width: 100%">
      <el-table-column prop="url" label="链接" />
      <el-table-column prop="status" label="状态" width="140" />
      <el-table-column prop="progress" label="进度" width="80" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" @click="pause(row.id)">暂停</el-button>
          <el-button size="small" @click="resume(row.id)">恢复</el-button>
          <el-button size="small" type="primary" @click="confirm(row.id)">确认</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { createApi, type Task } from "../api";

const tasks = ref<Task[]>([]);
const accounts = ref<{ id: string; name: string }[]>([]);
const form = reactive({ account_id: "", url: "", mode: "confirm" });

async function api() {
  const info = await (window as any).examConsole?.getSidecarInfo?.();
  if (!info) throw new Error("sidecar not ready");
  return createApi(`http://127.0.0.1:${info.port}`, info.token);
}

async function refresh(): Promise<void> {
  const client = await api();
  tasks.value = await client.listTasks();
  accounts.value = await (window as any).examConsole.listAccounts();
}

async function create(): Promise<void> {
  await (await api()).createTask({ ...form });
  form.url = "";
  await refresh();
}

async function pause(id: number): Promise<void> {
  await (await api()).pauseTask(id);
  await refresh();
}

async function resume(id: number): Promise<void> {
  await (await api()).resumeTask(id);
  await refresh();
}

async function confirm(id: number): Promise<void> {
  await (await api()).confirmTask(id);
  await refresh();
}

onMounted(() => {
  refresh().catch(() => undefined);
});
</script>

<style scoped>
.toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
</style>
