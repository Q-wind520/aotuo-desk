<template>
  <div>
    <div class="toolbar">
      <el-button type="primary" @click="dialogVisible = true">添加账号</el-button>
    </div>
    <el-table :data="accounts" style="width: 100%">
      <el-table-column prop="name" label="名称" />
      <el-table-column prop="platform" label="平台" width="160" />
      <el-table-column prop="url" label="入口" />
    </el-table>

    <el-dialog v-model="dialogVisible" title="添加账号" width="420px">
      <el-form label-width="64px">
        <el-form-item label="名称">
          <el-input v-model="form.name" placeholder="例如：示例用户" />
        </el-form-item>
        <el-form-item label="平台">
          <el-select v-model="form.platform">
            <el-option label="清览题库" value="qingline" />
            <el-option label="雨课堂" value="yuketang" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="add">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";

type Account = { id: string; name: string; platform: string; url: string };

const PLATFORM_URL: Record<string, string> = {
  qingline: "https://app.qingline.net/",
  yuketang: "https://changjiang.yuketang.cn/",
};

const accounts = ref<Account[]>([]);
const dialogVisible = ref(false);
const form = reactive({ name: "", platform: "qingline" });

async function refresh(): Promise<void> {
  const api = (window as any).examConsole;
  if (!api?.listAccounts) return;
  const rows: Account[] = await api.listAccounts();
  accounts.value = rows.map((row) => ({ ...row, url: PLATFORM_URL[row.platform] ?? "" }));
}

async function add(): Promise<void> {
  const api = (window as any).examConsole;
  if (!api?.addAccount) return;
  const account = await api.addAccount({
    name: form.name,
    platform: form.platform,
    url: PLATFORM_URL[form.platform],
  });
  accounts.value.push(account);
  dialogVisible.value = false;
  form.name = "";
}

onMounted(refresh);
</script>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}
</style>
