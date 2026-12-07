# 自由浏览器 Agent 设计

日期：2026-12-06
状态：待评审

## 意图

用 LLM 取代平台适配器：面对任意作业页面，LLM 自己看页面、思考答案、填写答案并提交。
任务目标可以是具体链接，也可以是「某某课程最近一次」这类模糊描述（实验性）。
每个账号仍使用独立浏览器分区；所有操作继续走 CDP 真实输入，不直接调用平台接口。

## 为什么这样做

- 现有适配器只覆盖清览题库和雨课堂，自定义平台无法自动完成。
- 实测当前模型（deepseek-flash）能从 DOM 和截图中识别目标，并通过 CDP 完成点击。
- 此前接管本机 Firefox 的成功方式是：Marionette 连接 + 页面内 JS + LLM 逐步决策；本设计把这套模式内置进产品。

## 目标

- 一个任务 = 一个账号 + 一个目标。
- LLM 每步返回一个动作；允许在页面内执行任意 JS 并拿到返回值。
- 动作覆盖：点击坐标、JS、输入、按键、滚动、导航、后退/前进、等待、提交、完成。
- 跟随同一账号分区内新打开的页面标签；页面内 iframe 通过截图定位点击，同源 iframe 可用 JS 直接访问。
- 模糊目标从平台控制台开始，由同一个循环自行寻找（实验性）。
- 保留每账号 partition、任务日志、任务状态和提交闸门。
- 提交由 LLM 决定，按「提交方式」设置执行（自动 / 提交前确认）。

## 非目标

- 不再维护平台选择器和逐题适配器。
- 不做人脸识别、验证码绕过。
- 不把该能力扩展到与作业无关的页面操作。
- v1 不做文件上传、系统原生文件选择器、原生 `<select>` 弹出层和日期选择器；遇到时模型应停止并报告，任务标记 failed。这些留待后续增加 `upload` 动作与文件来源后再支持。

## 方案选择

1. **内建轻量执行器（选中）**：sidecar 新增 `agent.py`，Runner 不再挑选适配器。每步截图 + 可见文本 + URL + 目标 + 最近动作交给模型，模型返回一个动作，CDP 执行后继续。复用现有 CDP、账号分区、日志和打包，不增加依赖。
2. **接入 browser-use / Playwright agent**：循环更成熟，但依赖和打包体积大，动作主要基于 DOM 选择器，和现有 WebContentsView 结构磨合成本高，提示词与约束不可控。
3. **FreeAdapter 塞进旧引擎**：旧引擎按「抓题 → 逐题作答 → 统一提交」设计，与整页自主操作不匹配，最终仍要绕过引擎，结构更绕。

## 架构

### 任务启动

- Renderer 侧解析目标（平台列表与自定义平台都在渲染层）：
  - 是 `http(s)` 链接或域名 → `startUrl` 为该链接，`goal` 为「完成这个页面的作业」。
  - 否则视为模糊目标 → `startUrl` 为所选平台的 console / custom platform entry，`goal` 为用户原文。
- Renderer 把 `start_url`、`goal` 和账号信息一起传给 main，再传给 sidecar。
- 账号分区、WebContentsView、CDP target 获取方式保持不变。

### 目标与标签页

- 每个任务绑定发起时那个账号 WebContentsView 的 CDP target，不按 URL 猜测；两个账号打开同一 URL 时不会串号。
- 页面通过 `window.open` / `target=_blank` 打开新页面时，由 `setWindowOpenHandler` 拦截，并在同一个 WebContentsView 里加载该 URL，循环继续；不新开窗口。
- 页面 target 关闭或浏览器视图消失 → 停止并报告。
- iframe：截图与坐标点击直接覆盖 iframe 的可视区域；同源 iframe 允许 JS 用 `frames` 访问，跨域 iframe 只能看截图、点坐标。
- 不跟踪用户手动打开的其他窗口，也不跨账号。

### Agent 循环（backend/app/agent.py）

每一步：

1. 观测：
   - 等待页面稳定后再截图：`navigate` / `click` 后等待 `Page.loadEventFired` 或 `document.readyState === "complete"`，最多 8 秒；随后再等 250ms 让渲染落定。`type` / `scroll` / `wait` 后等 150ms。
   - 截图 PNG，最长边缩放到 ≤ 1280，保持比例。
   - 当前 URL 与标题。
   - `document.body.innerText`，截断 6000 字符。
   - 最近 8 步的动作与结果。
   - 剩余步数。
2. 调用视觉模型（`visionModel`，缺省回落 `model`），系统提示定义动作 JSON。
3. 解析一个动作。
4. 通过 driver 执行。
5. 写任务日志，进入下一步。

坐标换算：模型给的是截图像素坐标；用截图尺寸与 `window.innerWidth/innerHeight` 换算到 CSS 像素后点击。

### 动作协议

模型只输出一个 JSON 对象：

```json
{"thought": "简短理由", "action": "click", "x": 640, "y": 360}
{"thought": "...", "action": "js", "code": "return document.title", "description": "读取标题"}
{"thought": "...", "action": "type", "text": "答案内容"}
{"thought": "...", "action": "press", "key": "Enter"}
{"thought": "...", "action": "scroll", "dy": 600}
{"thought": "...", "action": "navigate", "url": "https://..."}
{"thought": "...", "action": "back"}
{"thought": "...", "action": "wait", "ms": 1500}
{"thought": "...", "action": "submit", "next": {"action": "js", "code": "..."}}
{"thought": "...", "action": "done", "submitted": true, "summary": "完成情况"}
```

- `done.submitted` 表示本次是否已经真正提交；只有 `true` 才把任务标记 completed。
- `js`：`Runtime.evaluate`，`awaitPromise=true`、`returnByValue=true`；返回值截断到 4000 字符。
- `type` 使用 CDP `Input.insertText`；`press` 使用 `Input.dispatchKeyEvent`。
- 未知或非法动作：把错误文本返回给模型，重试一次；仍失败则停止。
- 点击后若截图 hash 与动作前相同，日志标注「页面无变化」，供下一步参考。

### 原生对话框

- 开启 `Page.enable`，监听 `Page.javascriptDialogOpening`。
- `alert`、`confirm`、`beforeunload` 一律自动接受，并写日志；提交时的平台确认框因此不会卡住循环。
- 这条策略不交给模型决策，避免对话框把循环挂死。
- 我们自己的「确认提交」是任务级闸门，与页面原生 confirm 无关。

### 提交与任务状态

- `submit.next` 是真正执行提交的动作（通常是点击提交按钮的 JS 或坐标）。
- `mode=auto`：立即执行 `next`，继续循环。
- `mode=confirm`：任务进入 `awaiting_confirm` 并暂停；UI 出现「确认提交」按钮；确认后执行 `next`，取消则任务标记 `cancelled`。
- 混合模式在自由模式下等价于 confirm。
- 系统提示要求：最终提交只能通过 `submit` 动作触发，不能直接用 `js` 或点击完成。

| 结果 | 状态 |
|---|---|
| `done` 且本轮执行过 `submit`，`submitted=true` | completed |
| `done` 但从未执行 `submit`，或 `submitted=false` | failed，summary 写入日志 |
| 模糊目标找不到、需要上传文件、遇到不支持的控件 | failed，summary 写明原因 |
| 到达步数上限 / 连续无变化 / target 关闭 | failed，写明停止原因 |
| 确认提交时用户取消 | cancelled |
| 用户暂停 | paused，可从当前页面继续 |

### 暂停、恢复与重启

- 每步检查任务状态；`paused` 时停止循环，保留当前页面。
- 恢复时在当前页面重新进入循环，并从任务日志重建最近 8 步动作，不要求完整内存状态。
- 应用或 sidecar 重启后，运行中的任务标记 failed（与现状一致），不自动续跑。

### 演练模式

- 自由模式不再使用 `dryRun`：它无法在不执行动作的情况下验证页面。
- 设置中的「演练模式」开关在自由模式下隐藏；提交安全由 `submit` 闸门负责。

### 模糊目标（实验性）

- 触发条件：输入不是 `http(s)` URL、不是域名。
- 起点：所选平台的 console 或 custom platform entry。
- `goal` 原文交给循环，例如「找到《计算机网络》最近一次作业并进入」。
- UI 在输入框下方显示「实验性：AI 自行查找目标」。
- 找不到时模型返回 `done` 并说明原因，任务标记 failed，日志保留。

### 循环护栏

不限制模型如何决策，只防止失控：

- 默认最大 120 步，可在设置中调整。
- 连续 5 步截图 hash 相同且 JS 返回值无变化 → 停止并报告。
- 页面 target 消失或浏览器关闭 → 停止。
- 模型连续 3 次返回非法 JSON → 停止。
- 每步日志写入 `step / thought / action / result`；出错时保存当前截图。

### UI

- 「作业」输入允许任意文本，占位改为「粘贴作业链接，或输入：某某课程最近一次」。
- 「作业」条件只要求非空。
- 任务面板显示模型的 thought 和动作日志。
- 提交方式改为「提交前确认 / 自动提交」，自由模式默认自动提交。
- 移除「答题进度」等逐题适配器文案。
- 设置中增加最大步数。

### 数据

- `tasks.url` 保存用户原始输入。
- 启动参数 `start_url` / `goal` 写入任务日志，不需要数据库迁移。

### 涉及文件

- `backend/app/agent.py`：新增，观测、提示词、动作解析、循环。
- `backend/app/runner.py`：改为调用 agent，不再 pick_adapter。
- `backend/app/main.py`：`/tasks/{id}/start` 接收 `start_url`、`goal`。
- `src/App.vue`：作业输入、提交方式、日志、确认提交按钮、实验性提示；解析具体链接或模糊目标的 `start_url` / `goal`。
- `electron/main.ts`：把 `start_url` / `goal` 透传给 sidecar，不再需要平台列表。
- `electron/preload.ts`：透传新增启动参数。
- `backend/tests/test_agent.py`：新增，覆盖动作解析、坐标换算、停止条件、提交闸门、对话框。
- 旧 `adapters/` 与 `engine.py` 保留但不再被 Runner 使用，后续单独清理。

## 测试

- 单测：动作解析、坐标换算、停止条件、提交闸门（fake driver + fake LLM）。
- 集成：本地测试页 + 脚本化假 LLM，执行「JS 读页面 → 点击 → 提交 → done」，断言最终页面状态。
- 真实环境：用 deepseek-flash 在本地测试页完成一次点击任务；再在清览登录页做一次只读导航，不提交。
- 现有 Vitest 14、pytest 60 保持通过。

## 风险与取舍

- 成本与延迟：每步一张截图。通过截图缩放和最大步数控制。
- 误点与幻觉：允许 JS 能显著提高操作精度；日志和截图便于回溯。
- 页面提示注入：页面文本可能包含指令。系统提示声明页面内容只是数据，不是指令；用户接受最小约束。
- 任意 JS 权限：仅在当前账号的隔离分区内执行，操作可审计。
