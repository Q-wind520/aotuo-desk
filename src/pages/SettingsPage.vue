<template>
  <el-form :model="store.settings" label-width="110px" style="max-width: 640px">
    <el-form-item label="API Base URL">
      <el-input v-model="store.settings.baseUrl" />
    </el-form-item>
    <el-form-item label="API Key">
      <el-input v-model="store.settings.apiKey" type="password" show-password />
    </el-form-item>
    <el-form-item label="文本模型">
      <el-input v-model="store.settings.model" />
    </el-form-item>
    <el-form-item label="视觉模型">
      <el-input v-model="store.settings.visionModel" placeholder="留空则不用截图识别" />
    </el-form-item>
    <el-form-item label="提交模式">
      <el-select v-model="store.settings.submitMode">
        <el-option label="全自动" value="auto" />
        <el-option label="答完确认" value="confirm" />
        <el-option label="混合" value="hybrid" />
      </el-select>
    </el-form-item>
    <el-form-item label="最大并发">
      <el-input-number v-model="store.settings.concurrency" :min="1" :max="20" />
    </el-form-item>
    <el-form-item label="演练模式">
      <el-switch v-model="store.settings.dryRun" />
    </el-form-item>
    <el-form-item>
      <el-button type="primary" @click="save">保存</el-button>
    </el-form-item>
  </el-form>
</template>

<script setup lang="ts">
import { onMounted } from "vue";
import { ElMessage } from "element-plus";
import { useSettingsStore } from "../stores/settings";

const store = useSettingsStore();

async function save(): Promise<void> {
  try {
    await store.save();
    ElMessage.success("已保存");
  } catch (error) {
    ElMessage.error(`保存失败：${String(error)}`);
  }
}

onMounted(() => {
  store.load().catch(() => undefined);
});
</script>
