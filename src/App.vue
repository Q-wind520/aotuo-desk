<template>
  <el-config-provider>
    <div class="window">
      <div class="titlebar" :class="{ dark: isDark }">
        <span class="tb-title">奥托作业台</span>
        <div class="tb-controls">
          <button class="tb-btn" @click="windowControl('minimize')" title="最小化">
            <Icon name="minus" :size="13" />
          </button>
          <button class="tb-btn" @click="windowControl('maximize')" title="最大化">
            <Icon name="square" :size="11" />
          </button>
          <button class="tb-btn danger" @click="windowControl('close')" title="关闭">
            <Icon name="close" :size="13" />
          </button>
        </div>
      </div>
    <div class="shell">
      <aside class="sidebar">
        <div class="section">
          <div class="section-title">平台</div>
          <div
            v-for="platform in allPlatforms"
            :key="platform.id"
            class="row"
            :class="{ active: selectedPlatform === platform.id, muted: !platform.supported }"
            @click="platform.supported && selectPlatform(platform.id)"
          >
            <Icon :name="platformIcon(platform.id)" :size="15" class="row-icon" />
            <span class="row-name">{{ platform.name }}</span>
            <span class="row-sub">{{ platform.note || (platform.custom ? "自定义" : "") }}</span>
          </div>
          <div class="add" @click="requestAddPlatform">
            <Icon :name="settings.supporter ? 'plus' : 'lock'" :size="13" /> 添加平台
          </div>
        </div>

        <div class="section">
          <div class="section-title">账号</div>
          <div class="search">
            <Icon name="search" :size="13" />
            <input v-model="accountQuery" placeholder="搜索账号" />
          </div>
          <div
            v-for="account in visibleAccounts"
            :key="account.id"
            class="row"
            :class="{ active: selectedAccount === account.id }"
            @click="selectAccount(account.id)"
          >
            <Icon name="user" :size="14" class="row-icon" />
            <span class="row-name">{{ account.name }}</span>
            <span class="row-sub">{{ platformName(account.platform) }}</span>
            <span class="row-actions">
              <button class="mini" title="重命名" @click.stop="openRename(account)">
                <Icon name="pencil" :size="12" />
              </button>
              <button class="mini" title="删除" @click.stop="removeAccount(account)">
                <Icon name="trash" :size="12" />
              </button>
            </span>
          </div>
          <div v-if="!visibleAccounts.length" class="empty">还没有账号</div>
          <div class="add" @click="openAddAccount">
            <Icon :name="accountLocked(selectedPlatform) ? 'lock' : 'plus'" :size="13" /> 添加账号
          </div>
        </div>

        <div class="section" v-if="tasks.length">
          <div class="section-title">最近任务</div>
          <div
            v-for="task in tasks.slice(0, 5)"
            :key="task.id"
            class="row"
            :class="{ active: selectedTask === task.id }"
            @click="selectTask(task.id)"
          >
            <span class="dot" :class="{ on: task.status === 'completed' }"></span>
            <span class="row-name">{{ statusText(task.status) }}</span>
            <span class="row-sub">{{ shortUrl(task.url) }}</span>
          </div>
        </div>

        <div class="sidebar-footer">
          <span class="foot-btn" @click="showSettings = true"><Icon name="settings" :size="14" /> 设置</span>
          <span class="foot-btn" @click="showDonate = true"><Icon name="heart" :size="14" /> 捐款</span>
          <span class="foot-btn" @click="showAbout = true"><Icon name="info" :size="14" /> 关于</span>
        </div>
      </aside>

      <div class="main-col">
      <main class="studio">
        <section class="compose">
          <div class="compose-head">
            <div>
              <h1>新建任务</h1>
              <p class="lead">四项条件就绪即可开始，顺序随意。</p>
            </div>
            <button class="ghost" @click="toggleInspector">
              {{ inspectorHidden ? "显示任务" : "隐藏任务" }}
            </button>
          </div>

          <div class="reqs">
            <div class="req" :class="{ todo: !apiKeyReady }" @click="showApi = true">
              <span class="num" :class="{ done: apiKeyReady }">
                <Icon :name="apiKeyReady ? 'check' : 'key'" :size="14" />
              </span>
              <div class="txt">
                <div class="k">API Key</div>
                <div class="v">{{ apiKeyReady ? apiSummary : "尚未配置，点击填写" }}</div>
              </div>
              <span class="act">{{ apiKeyReady ? "更换" : "填写" }}</span>
            </div>

            <div class="req" :class="{ todo: !selectedPlatform }">
              <span class="num" :class="{ done: !!selectedPlatform }">
                <Icon :name="selectedPlatform ? 'check' : 'book'" :size="14" />
              </span>
              <div class="txt">
                <div class="k">平台</div>
                <div class="v">{{ selectedPlatform ? platformName(selectedPlatform) : "在左侧选择平台" }}</div>
              </div>
            </div>

            <div class="req" :class="{ todo: !selectedAccount }" @click="!selectedAccount && openAddAccount()">
              <span class="num" :class="{ done: !!selectedAccount }">
                <Icon :name="selectedAccount ? 'check' : 'user'" :size="14" />
              </span>
              <div class="txt">
                <div class="k">账号</div>
                <div class="v">{{ accountLabel || "在左侧选择或添加账号" }}</div>
              </div>
            </div>

            <div class="req" :class="{ todo: !link.trim() }">
              <span class="num" :class="{ done: !!link.trim() }">
                <Icon :name="link.trim() ? 'check' : 'link'" :size="14" />
              </span>
              <div class="txt link">
                <div class="k">作业</div>
                <input
                  v-model="link"
                  placeholder="粘贴作业链接，或输入：某某课程最近一次"
                />
              </div>
              <span class="act" @click="useCurrentPage">取当前页</span>
            </div>
          </div>

          <div class="startbar">
            <span class="mode">提交方式</span>
            <el-select v-model="mode" size="small" style="width: 118px">
              <el-option label="自动提交" value="auto" />
              <el-option label="提交前确认" value="confirm" />
            </el-select>
            <button class="start" :disabled="!ready" @click="start">开始</button>
          </div>
          <div class="hint error" v-if="needsLogin">当前浏览器停在登录页，请先扫码登录，再打开作业页</div>
          <div class="hint error" v-else-if="linkIssue">{{ linkIssue }}</div>
          <div class="hint" v-else-if="!ready">四项条件齐备后「开始」可用</div>
          <div class="hint error" v-if="targetIsFuzzy && !targetHasStart">该平台没有配置控制台地址，无法启动模糊目标</div>
          <div class="hint" v-else-if="targetIsFuzzy">实验性：AI 会从平台控制台自行寻找目标</div>
        </section>

        <aside class="inspector" v-if="!inspectorHidden">
          <div class="panel">
            <div class="panel-head">
              <span>当前任务</span>
              <span class="panel-state" v-if="selectedTask">{{ selectedTaskStatus }}</span>
            </div>
            <div class="panel-empty" v-if="!selectedTask">
              还没有任务。<br />填好左侧四项后点「开始」，AI 的操作步骤和日志会出现在这里。
            </div>
            <template v-else>
              <div class="panel-row"><span>状态</span><b>{{ selectedTaskStatus }}</b></div>
              <div class="panel-row"><span>步数</span><b>{{ selectedTaskProgress }}</b></div>
              <div class="logs" v-if="logs.length">
                <div v-for="(line, i) in logs" :key="i" class="log-line">
                  <span class="log-step">{{ line.step }}</span>
                  <span class="log-level" :class="line.level">{{ line.level }}</span>
                  <span class="log-detail">{{ line.detail }}</span>
                </div>
              </div>
              <div class="panel-empty small" v-else>暂无日志</div>
              <div class="panel-actions">
                <el-button
                  v-if="selectedTaskRawStatus === 'awaiting_confirm'"
                  size="small"
                  type="primary"
                  @click="confirmSubmit"
                >确认提交</el-button>
                <el-button
                  v-if="selectedTaskRawStatus === 'awaiting_confirm'"
                  size="small"
                  @click="cancelSubmit"
                >取消提交</el-button>
                <el-button
                  v-if="selectedTaskRawStatus === 'running'"
                  size="small"
                  @click="pauseCurrentTask"
                >暂停</el-button>
                <el-button
                  v-if="selectedTaskRawStatus === 'paused'"
                  size="small"
                  type="primary"
                  @click="resumeCurrentTask"
                >继续</el-button>
                <el-button
                  v-if="selectedTaskRawStatus !== 'completed' && selectedTaskRawStatus !== 'cancelled'"
                  size="small"
                  @click="abortCurrentTask"
                >终止</el-button>
              </div>
            </template>
          </div>
        </aside>
      </main>

      <div class="resizer" :class="{ hidden: collapsed }" @mousedown="startResize"></div>

      <section class="browser" :class="{ collapsed }" :style="{ width: collapsed ? '40px' : browserWidth + 'px' }">
        <div class="browser-bar">
          <template v-if="!collapsed">
            <button class="navbtn" @click="step('back')" title="后退">
              <Icon name="arrow-left" :size="14" />
            </button>
            <button class="navbtn" @click="step('forward')" title="前进">
              <Icon name="arrow-right" :size="14" />
            </button>
            <button class="navbtn" @click="step('reload')" title="刷新">
              <Icon name="reload" :size="13" />
            </button>
            <input
              class="addr"
              v-model="address"
              placeholder="输入网址"
              @keyup.enter="go"
            />
          </template>
          <button class="collapse" @click="toggleBrowser">
            <template v-if="collapsed"><Icon name="chevron-left" :size="14" /></template>
            <template v-else>收起 <Icon name="chevron-right" :size="13" /></template>
          </button>
        </div>
        <div v-if="!collapsed" class="browser-sub">
          <el-select
            :model-value="viewportMode"
            size="small"
            class="size-select"
            @change="onViewportChange"
          >
            <el-option label="自适应" value="fit" />
            <el-option
              v-for="preset in VIEWPORT_PRESETS"
              :key="preset.id"
              :label="preset.label"
              :value="preset.id"
            />
            <el-option :label="`自定义 ${viewportWidth}×${viewportHeight}`" value="custom" />
          </el-select>
          <button class="navbtn" title="切换横竖屏" @click="toggleOrientation">
            <Icon name="rotate" :size="13" />
          </button>
          <span class="size-label">
            {{ viewportLabel }}<template v-if="viewportSize()"> · {{ previewPercent }}%</template>
          </span>
          <div class="zoom">
            <button class="navbtn" title="缩小" @click="zoomStep(-1)">
              <Icon name="minus" :size="12" />
            </button>
            <button
              class="zoom-reset"
              :title="zoomLevel === 0 ? '页面缩放 100%' : '恢复 100%'"
              @click="resetZoom"
            >
              {{ pageZoomPercent }}%
            </button>
            <button class="navbtn" title="放大" @click="zoomStep(1)">
              <Icon name="plus" :size="12" />
            </button>
          </div>
        </div>
        <div v-show="!collapsed" ref="browserHost" class="browser-host">
          <span>账号页面在这里打开</span>
        </div>
      </section>
      </div>
    </div>
    </div>

    <el-dialog v-model="showApi" title="配置模型 API" width="520px" :close-on-click-modal="false">
      <div class="api-form">
        <label>API 地址</label>
        <el-input v-model="apiForm.baseUrl" placeholder="https://api.deepseek.com" />
        <div class="api-field">
          <div class="api-field-label">
            <span>API 密钥</span>
            <el-tooltip
              content="密钥保存在系统 keyring，不写入数据库。已配置时留空即可保留原密钥。"
              placement="top"
            >
              <span class="api-field-info"><Icon name="info" :size="13" /></span>
            </el-tooltip>
          </div>
          <el-input
            v-model="apiForm.apiKey"
            class="api-key-input"
            type="password"
            :placeholder="apiKeyReady ? '留空以保留现有密钥' : 'sk-...'"
          />
        </div>
        <label>模型</label>
        <el-input v-model="apiForm.model" placeholder="deepseek-flash" />
        <p class="api-hint">
          默认使用 DeepSeek，可在
          <a href="https://platform.deepseek.com/api_keys" target="_blank">platform.deepseek.com/api_keys</a>
          申请 Key。
        </p>
      </div>
      <template #footer>
        <el-button @click="testConnection" :loading="testing">测试连接</el-button>
        <el-button type="primary" @click="saveApi" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showAddAccount" title="添加账号" width="440px">
      <el-form label-width="60px">
        <el-form-item label="平台">
          <span>{{ platformName(selectedPlatform) }}</span>
        </el-form-item>
        <el-form-item label="名称" :error="accountError || ''">
          <el-input v-model="newAccountName" placeholder="例如：示例用户" @input="accountError = ''" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAddAccount = false">取消</el-button>
        <el-button type="primary" :disabled="!!accountError" @click="addAccount">添加并登录</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showRename" title="重命名账号" width="420px">
      <el-form label-width="60px">
        <el-form-item label="名称" :error="renameError || ''">
          <el-input v-model="renameName" @input="renameError = ''" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showRename = false">取消</el-button>
        <el-button type="primary" @click="saveRename">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showAddPlatform" title="添加平台" width="460px">
      <el-form label-width="70px">
        <el-form-item label="名称">
          <el-input v-model="newPlatform.name" placeholder="例如：某某课堂" />
        </el-form-item>
        <el-form-item label="入口地址">
          <el-input v-model="newPlatform.entry" placeholder="https://..." />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAddPlatform = false">取消</el-button>
        <el-button type="primary" @click="addPlatform">添加</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showDonate" title="支持作者" width="460px">
      <p class="donate-lead">
        奥托作业台是一个本地工具，不收集你的数据。如果它帮到了你，可以请作者喝杯咖啡。
        <br /><b>最低 6 元</b>，{{ payMethods.length > 1 ? "微信或支付宝都可以" : "微信扫码即可" }}。
      </p>
      <el-radio-group v-if="payMethods.length > 1" v-model="payMethod" class="pay-tabs">
        <el-radio-button v-for="method in payMethods" :key="method" :label="method">
          {{ method === "wechat" ? "微信" : "支付宝" }}
        </el-radio-button>
      </el-radio-group>
      <div class="qr-box">
        <img v-if="qrAvailable[payMethod]" :src="qrSrc" alt="收款码" @error="qrAvailable[payMethod] = false" />
        <div v-else class="qr-empty">
          该收款码暂未配置。<br />把图片放到 <code>public/donate/{{ payMethod }}.png</code> 即可显示。
        </div>
      </div>
      <el-divider />
      <div class="honor">
        <div>
          <div class="honor-title">我已捐款</div>
          <div class="honor-sub">打开后解锁「每平台多账号」和「自定义平台」。这是君子锁，不做校验。</div>
        </div>
        <el-switch v-model="settings.supporter" @change="saveSupporter" />
      </div>
    </el-dialog>

    <el-dialog v-model="showAbout" title="关于" width="460px">
      <div class="about">
        <div class="about-name">奥托作业台</div>
        <div class="about-version">版本 {{ version }}</div>
        <div class="about-row"><span>技术栈</span><b>Electron + Vue 3 / Element Plus + Python</b></div>
        <div class="about-row"><span>数据位置</span><b>本机 ~/.config/exam-console</b></div>
        <div class="about-row"><span>API Key</span><b>系统 keyring，不写数据库</b></div>
        <div class="about-row"><span>用途</span><b>个人学习辅助，请遵守平台规则</b></div>
        <p class="about-note">所有题目与作答只保存在本机；不会上传到作者的服务器。</p>
      </div>
    </el-dialog>

    <el-dialog v-model="showViewport" title="自定义浏览器尺寸" width="420px">
      <div class="viewport-form">
        <el-input-number v-model="draftWidth" :min="320" :max="2560" />
        <span>×</span>
        <el-input-number v-model="draftHeight" :min="240" :max="1600" />
      </div>
      <p class="api-hint">页面会按这个视口缩放显示，适合预览手机版或固定分辨率。</p>
      <template #footer>
        <el-button @click="showViewport = false">取消</el-button>
        <el-button type="primary" @click="applyCustomViewport">应用</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showSettings" title="设置" width="480px">
      <el-form label-width="100px">
        <el-form-item label="文本模型">
          <el-input v-model="settings.model" />
        </el-form-item>
        <el-form-item label="视觉模型">
          <el-input v-model="settings.visionModel" placeholder="用于看截图，留空沿用文本模型" />
        </el-form-item>
        <el-form-item label="主题">
          <el-select v-model="theme">
            <el-option label="跟随系统" value="system" />
            <el-option label="浅色" value="light" />
            <el-option label="深色" value="dark" />
          </el-select>
        </el-form-item>
        <el-form-item label="最大并发">
          <el-input-number v-model="settings.concurrency" :min="1" :max="20" />
        </el-form-item>
        <el-form-item label="最大步数">
          <el-input-number v-model="settings.maxAgentSteps" :min="10" :max="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" @click="saveSettings">保存</el-button>
      </template>
    </el-dialog>
  </el-config-provider>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { backend } from "./lib/backend";
import { accountNameError, canStart, PLATFORMS, type Platform } from "./lib/platforms";
import { linkError, normalizeUrl } from "./lib/validate";
import { hasStartTarget, resolveTaskTarget, type TaskTarget } from "./lib/target";
import Icon from "./components/Icon.vue";
import type { Task } from "./api";
import pkg from "../package.json";

type Account = { id: string; name: string; platform: string };

const accounts = ref<Account[]>([]);
const tasks = ref<Task[]>([]);
const logs = ref<{ step: string; level: string; detail: string }[]>([]);
const customPlatforms = ref<Platform[]>([]);
const selectedPlatform = ref("qingline");
const selectedAccount = ref("");
const accountQuery = ref("");
const link = ref("");
const mode = ref("auto");
const taskStartInfo = new Map<number, TaskTarget>();
const selectedTask = ref<number | null>(null);
const apiKeyReady = ref(false);
const apiSummary = ref("");
const saving = ref(false);
const testing = ref(false);
const inspectorHidden = ref(localStorage.getItem("exam-console-inspector") === "0");
const theme = ref<"system" | "light" | "dark">("system");
const systemDark = ref(window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false);
const isDark = computed(() => (theme.value === "system" ? systemDark.value : theme.value === "dark"));

const showApi = ref(false);
const showSettings = ref(false);
const showAddAccount = ref(false);
const showAddPlatform = ref(false);
const newAccountName = ref("");
const accountError = ref("");
const newPlatform = reactive({ name: "", entry: "" });
const showDonate = ref(false);
const showAbout = ref(false);
const payMethod = ref<"wechat" | "alipay">("wechat");
const qrAvailable = reactive({ wechat: false, alipay: false });
const payMethods = computed(() => (["wechat", "alipay"] as const).filter((m) => qrAvailable[m]));
const qrSrc = computed(() => `./donate/${payMethod.value}.png`);
const version = pkg.version;
const VIEWPORT_PRESETS = [
  { id: "landscape", label: "横屏 1280×720", width: 1280, height: 720 },
  { id: "iphone-se", label: "iPhone SE", width: 375, height: 667 },
  { id: "iphone-14", label: "iPhone 14", width: 390, height: 844 },
  { id: "iphone-14-pro-max", label: "iPhone 14 Pro Max", width: 430, height: 932 },
  { id: "pixel-7", label: "Pixel 7", width: 412, height: 915 },
  { id: "ipad-mini", label: "iPad mini", width: 744, height: 1133 },
  { id: "ipad-pro", label: "iPad Pro", width: 1024, height: 1366 },
  { id: "laptop", label: "Laptop", width: 1280, height: 800 },
  { id: "desktop", label: "Desktop", width: 1920, height: 1080 },
];
const viewportMode = ref(localStorage.getItem("exam-console-viewport-mode") || "landscape");
const viewportOrientation = ref(localStorage.getItem("exam-console-viewport-orientation") || "landscape");
const viewportWidth = ref(Number(localStorage.getItem("exam-console-viewport-w")) || 1280);
const viewportHeight = ref(Number(localStorage.getItem("exam-console-viewport-h")) || 720);
const showViewport = ref(false);
const draftWidth = ref(viewportWidth.value);
const draftHeight = ref(viewportHeight.value);
const showRename = ref(false);
const renameTarget = ref<Account | null>(null);
const renameName = ref("");
const renameError = ref("");
const collapsed = ref(false);
const browserWidth = ref(
  Number(localStorage.getItem("exam-console-browser-width")) ||
    Math.round(Math.min(720, Math.max(420, window.innerWidth * 0.45))),
);
const browserHost = ref<HTMLElement | null>(null);
const address = ref("");
const ZOOM_STEP = 0.5;
const ZOOM_MIN = -3;
const ZOOM_MAX = 4;
const storedZoomLevel = Number(localStorage.getItem("exam-console-zoom-level"));
const zoomLevel = ref(
  Number.isFinite(storedZoomLevel) ? Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, storedZoomLevel)) : 0,
);
const previewPercent = ref(100);
const pageZoom = computed(() => Math.pow(1.2, zoomLevel.value));
const pageZoomPercent = computed(() => Math.round(pageZoom.value * 100));
let removeUrlListener: (() => void) | undefined;
let removeZoomShortcut: (() => void) | undefined;

const settings = reactive({
  baseUrl: "https://api.deepseek.com",
  model: "deepseek-flash",
  visionModel: "deepseek-flash",
  concurrency: 3,
  dryRun: false,
  maxAgentSteps: 120,
  theme: "system",
  supporter: false,
});
const apiForm = reactive({ baseUrl: "https://api.deepseek.com", apiKey: "", model: "deepseek-flash" });

const allPlatforms = computed<Platform[]>(() => [
  ...PLATFORMS,
  ...(settings.supporter ? customPlatforms.value : []),
]);
const visibleAccounts = computed(() => {
  const query = accountQuery.value.trim().toLowerCase();
  if (query) {
    return accounts.value.filter((a) => a.name.toLowerCase().includes(query));
  }
  return accounts.value.filter((a) => a.platform === selectedPlatform.value);
});
const accountLabel = computed(() => {
  const account = accounts.value.find((a) => a.id === selectedAccount.value);
  return account ? `${account.name} · ${platformName(account.platform)}` : "";
});
const selectedTaskStatus = computed(() => {
  const task = tasks.value.find((t) => t.id === selectedTask.value);
  return task ? statusText(task.status) : "";
});
const selectedTaskRecord = computed(
  () => tasks.value.find((t) => t.id === selectedTask.value) ?? null,
);
const selectedTaskRawStatus = computed(() => selectedTaskRecord.value?.status ?? "");
const selectedTaskProgress = computed(() => {
  const task = selectedTaskRecord.value;
  return task ? `${task.progress}` : "";
});
const currentTarget = computed(() =>
  resolveTaskTarget(link.value, platformById(selectedPlatform.value)),
);
const targetIsFuzzy = computed(() => Boolean(link.value.trim()) && currentTarget.value.fuzzy);
const targetHasStart = computed(() => hasStartTarget(currentTarget.value));
const linkIssue = computed(() => linkError(link.value, platformById(selectedPlatform.value)));
const needsLogin = computed(() => /\/(login|signin|passport)(\/|$|\?)/i.test(address.value));
const ready = computed(
  () =>
    !linkIssue.value &&
    !needsLogin.value &&
    canStart({
      apiKeyReady: apiKeyReady.value,
      platformId: selectedPlatform.value,
      accountId: selectedAccount.value,
      link: link.value,
    }) &&
    hasStartTarget(resolveTaskTarget(link.value, platformById(selectedPlatform.value))),
);

const STATUS_TEXT: Record<string, string> = {
  queued: "等待开始",
  running: "运行中",
  paused: "已暂停",
  awaiting_confirm: "待确认",
  completed: "已完成",
  failed: "失败",
  dry_run: "演练完成",
  confirmed: "已确认",
  cancelled: "已取消",
};
function statusText(status: string): string {
  return STATUS_TEXT[status] ?? status;
}

function applyTheme(): void {
  (window as any).examConsole?.setTheme?.(theme.value);
}

function windowControl(action: "minimize" | "maximize" | "close"): void {
  (window as any).examConsole?.windowControl?.(action);
}

function platformById(id: string): Platform | undefined {
  return allPlatforms.value.find((platform) => platform.id === id);
}
function platformName(id: string): string {
  return platformById(id)?.name ?? id;
}
function platformIcon(id: string): string {
  if (id === "qingline") return "book";
  if (id.startsWith("custom-")) return "globe";
  return "monitor";
}
function shortUrl(url: string): string {
  return url.replace(/^https?:\/\//, "").slice(0, 18);
}

async function loadSettings(): Promise<void> {
  const saved: any = await (await backend()).getSettings();
  Object.assign(settings, saved);
  customPlatforms.value = Array.isArray(saved.customPlatforms) ? saved.customPlatforms : [];
  if (saved.theme) theme.value = saved.theme;
  settings.supporter = Boolean(saved.supporter);
  const legacy = ["deepseek-chat", "deepseek-reasoner", "gpt-4o-mini"];
  if (legacy.includes(saved.model)) {
    saved.model = "deepseek-flash";
    settings.model = "deepseek-flash";
    apiForm.model = "deepseek-flash";
    if (!saved.visionModel) {
      saved.visionModel = "deepseek-flash";
      settings.visionModel = "deepseek-flash";
    }
    await (await backend()).saveSettings(saved).catch(() => undefined);
  }
  apiKeyReady.value = saved.apiKey === "***";
  apiSummary.value = `${saved.model || "模型"} · ${(saved.baseUrl || "").replace(/^https?:\/\//, "")}`;
  if (saved.baseUrl) apiForm.baseUrl = saved.baseUrl;
  if (saved.model) apiForm.model = saved.model;
  if (!apiKeyReady.value) showApi.value = true;
}

async function saveApi(): Promise<void> {
  if (!apiKeyReady.value && !apiForm.apiKey.trim()) {
    ElMessage.warning("请先填写 API Key");
    return;
  }
  saving.value = true;
  try {
    const current: any = await (await backend()).getSettings();
    await (await backend()).saveSettings({
      ...current,
      baseUrl: apiForm.baseUrl,
      apiKey: apiForm.apiKey || "***",
      model: apiForm.model,
    } as any);
    apiKeyReady.value = true;
    apiSummary.value = `${apiForm.model} · ${apiForm.baseUrl.replace(/^https?:\/\//, "")}`;
    settings.baseUrl = apiForm.baseUrl;
    settings.model = apiForm.model;
    apiForm.apiKey = "";
    showApi.value = false;
    ElMessage.success("已保存");
  } finally {
    saving.value = false;
  }
}

async function testConnection(): Promise<void> {
  testing.value = true;
  try {
    const result = await (await backend()).validateConnection({
      baseUrl: apiForm.baseUrl,
      apiKey: apiForm.apiKey,
    });
    if (result.ok) ElMessage.success("连接成功");
    else ElMessage.error(result.error || "连接失败");
  } catch (error) {
    ElMessage.error(`连接失败：${String(error)}`);
  } finally {
    testing.value = false;
  }
}

function probeQr(): void {
  (["wechat", "alipay"] as const).forEach((method) => {
    const image = new Image();
    image.onload = () => { qrAvailable[method] = true; };
    image.src = `./donate/${method}.png`;
  });
}

function toggleInspector(): void {
  inspectorHidden.value = !inspectorHidden.value;
  localStorage.setItem("exam-console-inspector", inspectorHidden.value ? "0" : "1");
}

watch(theme, () => applyTheme());

const anyDialog = computed(() =>
  showApi.value || showSettings.value || showAbout.value || showDonate.value ||
  showAddAccount.value || showAddPlatform.value || showRename.value || showViewport.value,
);
function overlayOpen(): boolean {
  return [...document.querySelectorAll(".el-overlay")].some(
    (el) => getComputedStyle(el).display !== "none",
  );
}

// Element Plus teleports dropdowns/popovers to <body>. The native browser
// view is an OS layer above the DOM, so any visible floating panel would be
// covered by it. Hide the view while such a panel is open.
function floatingOpen(): boolean {
  const selectors = [
    ".el-select__popper",
    ".el-dropdown__popper",
    ".el-cascader__dropdown",
    ".el-popover",
    ".el-date-picker",
    ".el-time-picker",
    ".el-color-picker__panel",
  ].join(",");
  return [...document.querySelectorAll(selectors)].some((el) => {
    const style = getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0";
  });
}

function updateBrowserVisibility(): void {
  const hidden = anyDialog.value || overlayOpen() || floatingOpen();
  (window as any).examConsole?.setBrowserVisible?.(!hidden);
  if (!hidden) setTimeout(reportBounds, 0);
}

watch(anyDialog, () => updateBrowserVisibility());
watch(showApi, (open) => {
  if (open && apiKeyReady.value) apiForm.apiKey = "";
});
watch(showDonate, (open) => { if (open) probeQr(); });
watch(payMethods, (list) => {
  if (list.length && !list.includes(payMethod.value)) payMethod.value = list[0];
});
watch(isDark, (dark) => document.documentElement.classList.toggle("dark", dark), { immediate: true });

async function saveSettings(): Promise<void> {
  const current: any = await (await backend()).getSettings();
  await (await backend()).saveSettings({ ...current, ...settings } as any);
  showSettings.value = false;
  ElMessage.success("已保存");
}

async function loadAccounts(): Promise<void> {
  accounts.value = await (window as any).examConsole.listAccounts();
  if (!selectedAccount.value) {
    const first = accounts.value.find((a) => a.platform === selectedPlatform.value);
    if (first) selectedAccount.value = first.id;
  }
}

function accountLocked(platformId: string): boolean {
  return !settings.supporter && accounts.value.some((a) => a.platform === platformId);
}

function requestAddPlatform(): void {
  if (!settings.supporter) {
    ElMessage.warning("自定义平台需要先解锁：在「捐款」里打开「我已捐款」");
    showDonate.value = true;
    return;
  }
  showAddPlatform.value = true;
}

async function saveSupporter(): Promise<void> {
  const current: any = await (await backend()).getSettings();
  await (await backend()).saveSettings({ ...current, supporter: settings.supporter } as any);
  if (!settings.supporter && selectedPlatform.value.startsWith("custom-")) {
    selectedPlatform.value = "qingline";
    selectedAccount.value = "";
  }
}

function openAddAccount(): void {
  if (!selectedPlatform.value) {
    ElMessage.warning("先在左侧选择平台");
    return;
  }
  if (accountLocked(selectedPlatform.value)) {
    ElMessage.warning("免费版每个平台仅 1 个账号；捐款后可解锁多账号");
    showDonate.value = true;
    return;
  }
  accountError.value = "";
  showAddAccount.value = true;
}

async function addAccount(): Promise<void> {
  const error = accountNameError(newAccountName.value, accounts.value, selectedPlatform.value);
  accountError.value = error || "";
  if (error) return;
  const entry = platformById(selectedPlatform.value)?.entry || "";
  try {
    const account = await (window as any).examConsole.addAccount({
      name: newAccountName.value.trim(),
      platform: selectedPlatform.value,
      url: entry,
    });
    newAccountName.value = "";
    showAddAccount.value = false;
    collapsed.value = false;
    await loadAccounts();
    selectedAccount.value = account.id;
  } catch (error) {
    const text = String(error);
    if (text.includes("already")) accountError.value = "该平台下已有同名账号";
    else if (text.includes("403")) accountError.value = "免费版每平台仅 1 个账号，捐款后可解锁";
    else accountError.value = "添加失败";
  }
}

function openRename(account: Account): void {
  renameTarget.value = account;
  renameName.value = account.name;
  renameError.value = "";
  showRename.value = true;
}

async function saveRename(): Promise<void> {
  const target = renameTarget.value;
  if (!target) return;
  const error = accountNameError(renameName.value, accounts.value, target.platform, target.id);
  renameError.value = error || "";
  if (error) return;
  try {
    await (window as any).examConsole.renameAccount({ id: target.id, name: renameName.value.trim() });
    showRename.value = false;
    await loadAccounts();
  } catch {
    renameError.value = "重命名失败";
  }
}

async function removeAccount(account: Account): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `删除「${account.name}」会同时删除它在本地保存的题目、记忆和任务记录，且无法恢复。`,
      "删除账号",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
  } catch {
    return;
  }
  await (window as any).examConsole.removeAccount(account.id);
  if (selectedAccount.value === account.id) {
    const next = accounts.value.find((a) => a.id !== account.id && a.platform === account.platform);
    selectedAccount.value = next ? next.id : "";
  }
  await loadAccounts();
  await loadTasks();
}

async function addPlatform(): Promise<void> {
  const name = newPlatform.name.trim();
  const entry = newPlatform.entry.trim();
  if (!name || !entry) {
    ElMessage.warning("请填写平台名称和入口地址");
    return;
  }
  if (allPlatforms.value.some((p) => p.name.toLowerCase() === name.toLowerCase())) {
    ElMessage.warning("平台名称重复");
    return;
  }
  const platform: Platform = {
    id: `custom-${Date.now()}`,
    name,
    entry,
    supported: true,
    custom: true,
  };
  customPlatforms.value.push(platform);
  const current: any = await (await backend()).getSettings();
  await (await backend()).saveSettings({ ...current, customPlatforms: customPlatforms.value } as any);
  newPlatform.name = "";
  newPlatform.entry = "";
  showAddPlatform.value = false;
  selectedPlatform.value = platform.id;
  selectedAccount.value = "";
}

async function loadTasks(): Promise<void> {
  tasks.value = await (await backend()).listTasks();
  if (selectedTask.value) logs.value = await (await backend()).getTaskEvents(selectedTask.value);
}

async function selectTask(id: number): Promise<void> {
  selectedTask.value = id;
  logs.value = await (await backend()).getTaskEvents(id);
}

function selectPlatform(id: string): void {
  selectedPlatform.value = id;
  const first = accounts.value.find((a) => a.platform === id);
  selectedAccount.value = first ? first.id : "";
}

function selectAccount(id: string): void {
  selectedAccount.value = id;
  const account = accounts.value.find((a) => a.id === id);
  if (account) selectedPlatform.value = account.platform;
}

async function start(): Promise<void> {
  if (linkIssue.value) {
    ElMessage.error(linkIssue.value);
    return;
  }
  if (!ready.value) return;
  const target = resolveTaskTarget(link.value, platformById(selectedPlatform.value));
  if (!target.startUrl) {
    ElMessage.error("该平台没有配置控制台地址");
    return;
  }
  const raw = link.value.trim();
  let created: { id: number } | undefined;
  try {
    created = await (await backend()).createTask({
      account_id: selectedAccount.value,
      url: raw,
      mode: mode.value,
    });
    selectedTask.value = created.id;
    taskStartInfo.set(created.id, target);
    collapsed.value = false;
    await (window as any).examConsole.startTask({
      id: created.id,
      account_id: selectedAccount.value,
      url: raw,
      start_url: target.startUrl,
      goal: target.goal,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    ElMessage.error(`启动失败：${message}`);
    if (created) await (await backend()).abortTask(created.id, message).catch(() => undefined);
  }
  await loadTasks();
}

async function confirmSubmit(): Promise<void> {
  if (!selectedTask.value) return;
  await (await backend()).confirmTask(selectedTask.value);
  await loadTasks();
}

async function cancelSubmit(): Promise<void> {
  if (!selectedTask.value) return;
  await (await backend()).cancelTask(selectedTask.value);
  await loadTasks();
}

async function pauseCurrentTask(): Promise<void> {
  if (!selectedTask.value) return;
  await (await backend()).pauseTask(selectedTask.value);
  await loadTasks();
}

async function abortCurrentTask(): Promise<void> {
  if (!selectedTask.value) return;
  await (await backend()).abortTask(selectedTask.value, "用户终止");
  await loadTasks();
}

async function resumeCurrentTask(): Promise<void> {
  const task = selectedTaskRecord.value;
  if (!task) return;
  const account = accounts.value.find((item) => item.id === task.account_id);
  const platform = account
    ? platformById(account.platform)
    : platformById(selectedPlatform.value);
  const target = taskStartInfo.get(task.id) ?? resolveTaskTarget(task.url, platform);
  if (!target.startUrl) {
    ElMessage.error("该平台没有配置控制台地址");
    return;
  }
  await (window as any).examConsole.startTask({
    id: task.id,
    account_id: task.account_id,
    url: task.url,
    start_url: target.startUrl,
    goal: target.goal,
    resume: true,
  });
  await loadTasks();
}

function useCurrentPage(): void {
  if (needsLogin.value) {
    ElMessage.warning("当前是登录页，请先扫码登录并打开作业页");
    return;
  }
  if (address.value) link.value = address.value;
}

function go(): void {
  const url = normalizeUrl(address.value);
  if (!url) return;
  (window as any).examConsole?.navigateBrowser?.(url);
}

function step(action: "back" | "forward" | "reload"): void {
  (window as any).examConsole?.browserStep?.(action);
}

function zoomStep(delta: number): void {
  zoomLevel.value = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoomLevel.value + delta * ZOOM_STEP));
  localStorage.setItem("exam-console-zoom-level", String(zoomLevel.value));
  applyViewport();
}

function resetZoom(): void {
  if (zoomLevel.value === 0) return;
  zoomLevel.value = 0;
  localStorage.setItem("exam-console-zoom-level", "0");
  applyViewport();
}

function handleZoomKeys(event: KeyboardEvent): void {
  if (!(event.ctrlKey || event.metaKey) || event.altKey) return;
  if (event.key === "=" || event.key === "+") {
    event.preventDefault();
    zoomStep(1);
  } else if (event.key === "-" || event.key === "_") {
    event.preventDefault();
    zoomStep(-1);
  } else if (event.key === "0") {
    event.preventDefault();
    resetZoom();
  }
}

function startResize(event: MouseEvent): void {
  event.preventDefault();
  const move = (e: MouseEvent) => {
    const width = Math.min(640, Math.max(260, window.innerWidth - e.clientX));
    browserWidth.value = Math.round(width);
    reportBounds();
  };
  const up = () => {
    localStorage.setItem("exam-console-browser-width", String(browserWidth.value));
    window.removeEventListener("mousemove", move);
    window.removeEventListener("mouseup", up);
    reportBounds();
  };
  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", up);
}

function baseViewportSize(): [number, number] | null {
  const preset = VIEWPORT_PRESETS.find((p) => p.id === viewportMode.value);
  if (preset) return [preset.width, preset.height];
  if (viewportMode.value === "custom") return [viewportWidth.value, viewportHeight.value];
  return null;
}

function viewportSize(): [number, number] | null {
  if (viewportMode.value === "custom") return [viewportWidth.value, viewportHeight.value];
  const base = baseViewportSize();
  if (!base) return null;
  return viewportOrientation.value === "portrait" ? [base[0], base[1]] : [Math.max(base[0], base[1]), Math.min(base[0], base[1])];
}

const viewportLabel = computed(() => {
  const size = viewportSize();
  if (!size) {
    const rect = browserHost.value?.getBoundingClientRect();
    return rect ? `${Math.round(rect.width)} × ${Math.round(rect.height)}` : "";
  }
  return `${size[0]} × ${size[1]}`;
});

function toggleOrientation(): void {
  if (viewportMode.value === "custom") {
    const width = viewportWidth.value;
    viewportWidth.value = viewportHeight.value;
    viewportHeight.value = width;
    localStorage.setItem("exam-console-viewport-w", String(viewportWidth.value));
    localStorage.setItem("exam-console-viewport-h", String(viewportHeight.value));
  } else {
    viewportOrientation.value = viewportOrientation.value === "portrait" ? "landscape" : "portrait";
    localStorage.setItem("exam-console-viewport-orientation", viewportOrientation.value);
  }
  refreshViewport();
}

function applyViewport(): void {
  const el = browserHost.value;
  if (collapsed.value || !el) {
    (window as any).examConsole?.setBrowserBounds?.({ x: 0, y: 0, width: 0, height: 0 });
    return;
  }
  const rect = el.getBoundingClientRect();
  if (rect.width < 2 || rect.height < 2) return;

  const size = viewportSize();
  let x = rect.left;
  let y = rect.top;
  let width = rect.width;
  let height = rect.height;
  let zoom = pageZoom.value;

  if (size) {
    // Lay the page out at the chosen size: shrink the native view to the
    // scaled size and center it, leaving the stage's blank area around it.
    const scale = Math.min(1, rect.width / size[0], rect.height / size[1]);
    width = size[0] * scale;
    height = size[1] * scale;
    x = rect.left + (rect.width - width) / 2;
    y = rect.top + (rect.height - height) / 2;
    // Page zoom composes with the fit scale: the frame keeps its size while
    // the page reflows as a real browser would.
    zoom = scale * pageZoom.value;
    previewPercent.value = Math.round(scale * 100);
  } else {
    previewPercent.value = 100;
  }

  (window as any).examConsole?.setBrowserZoom?.(zoom);
  (window as any).examConsole?.setBrowserBounds?.({
    x: Math.round(x),
    y: Math.round(y),
    width: Math.round(width),
    height: Math.round(height),
  });
}

function refreshViewport(): void {
  setTimeout(applyViewport, 0);
}

function onViewportChange(value: string): void {
  if (value === "custom") {
    draftWidth.value = viewportWidth.value;
    draftHeight.value = viewportHeight.value;
    showViewport.value = true;
    return;
  }
  viewportMode.value = value;
  const preset = VIEWPORT_PRESETS.find((p) => p.id === value);
  if (preset) {
    viewportOrientation.value = value.includes("iphone") || value.includes("pixel") || value.includes("ipad") ? "portrait" : "landscape";
    localStorage.setItem("exam-console-viewport-orientation", viewportOrientation.value);
  }
  localStorage.setItem("exam-console-viewport-mode", value);
  refreshViewport();
}

function applyCustomViewport(): void {
  viewportWidth.value = Math.round(draftWidth.value);
  viewportHeight.value = Math.round(draftHeight.value);
  viewportMode.value = "custom";
  localStorage.setItem("exam-console-viewport-mode", "custom");
  localStorage.setItem("exam-console-viewport-w", String(viewportWidth.value));
  localStorage.setItem("exam-console-viewport-h", String(viewportHeight.value));
  showViewport.value = false;
  refreshViewport();
}

function toggleBrowser(): void {
  collapsed.value = !collapsed.value;
  refreshViewport();
}

function reportBounds(): void {
  applyViewport();
}

watch([selectedAccount, selectedPlatform], async ([accountId]) => {
  if (!accountId) return;
  const account = accounts.value.find((a) => a.id === accountId);
  if (!account) return;
  const platform = platformById(account.platform);
  const url = platform?.console || platform?.entry;
  if (!url) return;
  collapsed.value = false;
  await (window as any).examConsole?.openAccount?.({ id: account.id, url });
});

let timer: number | undefined;
onMounted(async () => {
  updateBrowserVisibility();
  const overlays = new MutationObserver(() => updateBrowserVisibility());
  overlays.observe(document.body, { childList: true, subtree: true, attributes: true });
  await loadSettings().catch(() => undefined);
  await loadAccounts().catch(() => undefined);
  await loadTasks().catch(() => undefined);
  reportBounds();
  const observer = new ResizeObserver(reportBounds);
  if (browserHost.value) observer.observe(browserHost.value);
  window.addEventListener("resize", reportBounds);
  const query = window.matchMedia?.("(prefers-color-scheme: dark)");
  query?.addEventListener?.("change", (event) => {
    systemDark.value = event.matches;
  });
  removeUrlListener = (window as any).examConsole?.onBrowserUrl?.((url: string) => {
    address.value = url;
  });
  removeZoomShortcut = (window as any).examConsole?.onZoomShortcut?.(
    (action: "in" | "out" | "reset") => {
      if (action === "in") zoomStep(1);
      else if (action === "out") zoomStep(-1);
      else resetZoom();
    },
  );
  window.addEventListener("keydown", handleZoomKeys);
  applyTheme();
  const state = await (window as any).examConsole?.getBrowserState?.();
  if (state?.url) address.value = state.url;
  applyViewport();
  timer = window.setInterval(() => {
    loadTasks().catch(() => undefined);
  }, 2000);
});

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer);
  window.removeEventListener("resize", reportBounds);
  window.removeEventListener("keydown", handleZoomKeys);
  removeUrlListener?.();
  removeZoomShortcut?.();
});
</script>

<style>
:root {
  --bg: #f5f5f7;
  --panel: #ffffff;
  --sidebar: #f2f2f4;
  --text: #1d1d1f;
  --muted: #6e6e73;
  --border: #e2e2e6;
  --hover: #e8e8ec;
  --active: #e2e2e7;
  --input: #ffffff;
  --browser-bg: #f5f5f7;
  --browser-text: #3a3a3c;
  --browser-border: #d2d2d7;
}
html.dark {
  --bg: #1c1c1e;
  --panel: #2c2c2e;
  --sidebar: #242426;
  --text: #f2f2f7;
  --muted: #a1a1a6;
  --border: #3a3a3c;
  --hover: #3a3a3c;
  --active: #3a3a3c;
  --input: #2c2c2e;
  --browser-bg: #1c1c1e;
  --browser-text: #d1d1d6;
  --browser-border: #333336;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, "SF Pro Text", "Helvetica Neue", system-ui, sans-serif;
}
.window { display: flex; flex-direction: column; height: 100vh; overflow: hidden; background: var(--bg); }
.titlebar {
  height: 38px; flex: none; display: flex; align-items: center; padding: 0 10px 0 14px;
  background: var(--sidebar); border-bottom: 1px solid var(--border);
  -webkit-app-region: drag; user-select: none;
}
.tb-title { font-size: 12.5px; color: var(--muted); }
.tb-controls { margin-left: auto; display: flex; gap: 2px; -webkit-app-region: no-drag; }
.tb-btn {
  width: 30px; height: 24px; border: none; background: transparent; color: var(--muted);
  border-radius: 6px; display: grid; place-items: center;
}
.tb-btn:hover { background: var(--hover); }
.tb-btn.danger:hover { background: #ff3b30; color: #fff; }
.shell { display: flex; flex: 1; min-height: 0; overflow: hidden; }
.main-col { flex: 1; min-width: 0; display: flex; overflow: hidden; }
@media (max-width: 1100px) {
  .main-col { flex-direction: column; }
  .studio { flex: 1 1 auto; }
  .browser { width: 100% !important; height: 46%; border-left: none; border-top: 1px solid var(--browser-border); }
  .browser.collapsed { height: 40px; }
  .resizer { display: none; }
}
.sidebar {
  width: 230px; flex: none; background: var(--sidebar); border-right: 1px solid var(--border);
  padding: 14px 10px; display: flex; flex-direction: column; gap: 4px; overflow: auto;
}
.section { margin-bottom: 6px; }
.section-title { font-size: 11px; letter-spacing: .04em; color: var(--muted); font-weight: 600; padding: 8px 8px 4px; }
.row { display: flex; align-items: center; gap: 8px; padding: 7px 8px; border-radius: 8px; font-size: 13px; cursor: default; }
.row:hover { background: var(--hover); }
.row.active { background: var(--active); }
.row.muted { color: #b0b0b5; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: #c7c7cc; flex: none; }
.dot.on { background: #34c759; }
.row-icon { color: var(--muted); }
.row.active .row-icon { color: #0071e3; }
.row-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row-sub { margin-left: auto; font-size: 11px; color: var(--muted); }
.row-actions { display: none; gap: 2px; }
.row:hover .row-actions { display: flex; }
.mini { background: transparent; border: none; padding: 2px; color: var(--muted); display: grid; place-items: center; }
.mini:hover { color: #0071e3; }
.search { display: flex; align-items: center; gap: 6px; margin: 4px 6px 8px; padding: 5px 8px; background: var(--input); border: 1px solid var(--border); border-radius: 8px; font-size: 12px; color: var(--muted); }
.search input { border: none; outline: none; background: transparent; font-size: 12.5px; width: 100%; color: var(--text); }
.empty { font-size: 12px; color: var(--muted); padding: 4px 10px; }
.add { font-size: 12.5px; color: #0071e3; padding: 7px 8px; cursor: default; display: flex; align-items: center; gap: 5px; }
.sidebar-footer { margin-top: auto; padding: 10px 8px; font-size: 12.5px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 10px; }
.foot-btn { display: flex; align-items: center; gap: 4px; cursor: default; }
.foot-btn:hover { color: #0071e3; }
.donate-lead { font-size: 13px; line-height: 1.8; color: var(--muted); margin: 0 0 12px; }
.donate-lead b { color: var(--text); }
.pay-tabs { margin-bottom: 12px; }
.qr-box { height: 220px; display: grid; place-items: center; background: var(--bg); border: 1px dashed var(--border); border-radius: 10px; }
.qr-box img { max-width: 200px; max-height: 200px; }
.qr-empty { font-size: 12px; color: var(--muted); text-align: center; line-height: 1.8; }
.qr-empty code { font-size: 11px; }
.honor { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.honor-title { font-size: 13px; }
.honor-sub { font-size: 11.5px; color: var(--muted); margin-top: 3px; }
.about-name { font-size: 18px; font-weight: 650; }
.about-version { font-size: 12px; color: var(--muted); margin: 4px 0 14px; }
.about-row { display: flex; justify-content: space-between; gap: 12px; font-size: 12.5px; padding: 7px 0; border-bottom: 1px solid var(--border); }
.about-row span { color: var(--muted); }
.about-row b { font-weight: 500; text-align: right; }
.about-note { font-size: 11.5px; color: var(--muted); margin: 12px 0 0; }

.studio { flex: 1; padding: 26px 30px; overflow: auto; min-width: 0; display: flex; flex-wrap: wrap; gap: 22px; align-items: flex-start; }
.compose { flex: 1 1 420px; min-width: 280px; max-width: 680px; }
.compose-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.ghost { background: transparent; border: 1px solid var(--border); color: var(--muted); border-radius: 8px; font-size: 12px; padding: 5px 10px; white-space: nowrap; }
.inspector { flex: 1 1 320px; min-width: 260px; }
.panel { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }
.panel-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: var(--muted); margin-bottom: 10px; }
.panel-state { color: #0071e3; }
.panel-empty { font-size: 12.5px; line-height: 1.8; color: var(--muted); }
.panel-empty.small { font-size: 12px; }
.panel-row { display: flex; justify-content: space-between; font-size: 13px; padding: 5px 0; border-bottom: 1px solid var(--border); }
.panel-row b { font-weight: 500; }
.studio h1 { margin: 0; font-size: 22px; font-weight: 650; letter-spacing: -.01em; }
.lead { margin: 6px 0 20px; font-size: 13px; color: var(--muted); }
.reqs { display: flex; flex-direction: column; gap: 10px; max-width: 620px; }
.req { display: flex; align-items: center; gap: 12px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 13px 14px; }
.req.todo { border-style: dashed; background: transparent; }
.num { width: 24px; height: 24px; border-radius: 50%; display: grid; place-items: center; font-size: 12px; font-weight: 600; background: var(--hover); color: var(--muted); flex: none; }
.num.done { background: #e8f8ec; color: #1a7f37; }
.txt { flex: 1; min-width: 0; }
.k { font-size: 11px; color: var(--muted); margin-bottom: 2px; }
.v { font-size: 13.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.txt.link input { border: none; outline: none; font-size: 13.5px; width: 100%; background: transparent; color: var(--text); }
.act { font-size: 12.5px; color: #0071e3; cursor: default; }
.startbar { display: flex; align-items: center; gap: 12px; margin-top: 18px; max-width: 620px; }
.mode { font-size: 12.5px; color: var(--muted); }
.start { margin-left: auto; background: #0071e3; color: #fff; border: none; border-radius: 10px; padding: 10px 22px; font-size: 14px; font-weight: 600; }
.start:disabled { background: #b9b9bf; }
.hint { margin-top: 8px; max-width: 620px; text-align: right; font-size: 11.5px; color: var(--muted); }
.hint.error { color: #ff3b30; }
.logs { margin-top: 10px; max-height: 340px; overflow: auto; }
.logs-title { font-size: 12px; color: var(--muted); margin-bottom: 6px; }
.log-line { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 11.5px; line-height: 1.8; }
.log-step { display: inline-block; width: 66px; color: var(--muted); }
.log-level { display: inline-block; width: 58px; color: #34c759; }
.log-level.error { color: #ff3b30; }
.log-level.warning { color: #ff9500; }
.log-detail { color: var(--text); }

.browser { flex: none; background: var(--browser-bg); color: var(--browser-text); display: flex; flex-direction: column; border-left: 1px solid var(--browser-border); transition: width .18s ease; }
.browser.collapsed { width: 40px; }
.browser-bar { height: 38px; display: flex; align-items: center; gap: 4px; padding: 0 8px; border-bottom: 1px solid var(--browser-border); }
.navbtn { background: transparent; border: none; color: var(--browser-text); padding: 2px; display: grid; place-items: center; }
.navbtn:disabled { color: #85858a; }
.addr { flex: 1; min-width: 0; background: var(--input); border: 1px solid var(--browser-border); border-radius: 6px; color: var(--text); font-size: 11.5px; padding: 4px 7px; outline: none; }
.zoom { display: flex; align-items: center; gap: 2px; margin-left: auto; }
.zoom-reset {
  background: transparent; border: none; color: var(--browser-text);
  font-size: 10.5px; min-width: 38px; padding: 2px 4px; border-radius: 4px;
}
.zoom-reset:hover { background: var(--hover); }
.zoom-label { font-size: 10.5px; color: var(--muted); width: 32px; text-align: center; }
.collapse { margin-left: auto; background: transparent; border: none; color: #0a84ff; font-size: 12px; display: flex; align-items: center; gap: 2px; }
.browser-sub { display: flex; align-items: center; gap: 6px; padding: 4px 8px; border-bottom: 1px solid var(--browser-border); }
.size-select { width: 130px; }
.size-label { font-size: 10.5px; color: var(--muted); white-space: nowrap; }
.viewport-form { display: flex; align-items: center; gap: 8px; }
.browser-host { flex: 1; display: grid; place-items: center; font-size: 12px; color: var(--muted); }
.resizer { width: 5px; flex: none; cursor: col-resize; background: transparent; }
.resizer:hover { background: var(--hover); }
.resizer.hidden { display: none; }
.api-form { display: flex; flex-direction: column; gap: 8px; }
.api-form label { font-size: 12px; color: var(--muted); }
.api-field { display: flex; flex-direction: column; gap: 8px; margin: 2px 0; }
.api-field-label {
  display: flex; align-items: center; gap: 6px;
  font-size: 13px; font-weight: 500; color: var(--text);
}
.api-field-info { display: inline-flex; color: var(--muted); cursor: help; }
.api-key-input .el-input__wrapper {
  min-height: 44px; border-radius: 10px; padding: 4px 14px;
  background: var(--panel);
  box-shadow: 0 0 0 1px var(--border) inset;
}
html.dark .api-key-input .el-input__wrapper {
  background: rgba(255, 255, 255, 0.05);
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.08) inset;
}
.api-key-input .el-input__wrapper.is-focus {
  box-shadow: 0 0 0 1px var(--el-color-primary) inset;
}
html.dark .api-key-input .el-input__wrapper.is-focus {
  box-shadow: 0 0 0 1px var(--el-color-primary) inset;
}
.api-key-input .el-input__inner { font-size: 13.5px; }
.api-hint { font-size: 12px; color: var(--muted); margin: 4px 0 0; }
</style>
