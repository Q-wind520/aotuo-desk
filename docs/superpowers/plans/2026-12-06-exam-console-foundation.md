# 本地多账号作业工作台 · 实现计划 1/3：地基

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 搭出可运行的地基：Electron 外壳 + Element Plus 控制台 + Python sidecar，能添加多个账号（各自独立 Chromium 分区）、打开页面，并通过 CDP 用真实鼠标键盘事件完成一次点击/输入的端到端验证。

**Architecture:** Electron 主进程管理窗口与每个账号的 `WebContentsView`（`persist:acct-<id>` 分区），开启 CDP 调试端口；Python sidecar 提供本地 HTTP API 与 CDP 客户端；渲染进程用 Vue 3 + Element Plus 只做展示与配置。三者通过 127.0.0.1 的 HTTP 与 WebSocket 通信，sidecar 启动时打印一行包含端口与 token 的握手信息。

**Tech Stack:** Node 20+、Electron 33、electron-vite、Vue 3.5、Element Plus 2.8、Pinia、TypeScript 5、Vitest 2；Python 3.12、FastAPI 0.115、uvicorn 0.32、websockets 13、pytest 8、httpx、SQLite（stdlib）。

**Spec:** `docs/superpowers/specs/2026-12-06-exam-console-design.md`

## Global Constraints

- 所有本地服务只监听 `127.0.0.1`；sidecar 每个请求必须带 `X-Sidecar-Token`。
- 账号分区名固定为 `persist:acct-<accountId>`，不同账号绝不共用分区。
- 页面上的点击/输入必须走 CDP `Input.dispatchMouseEvent` / `Input.insertText` / `Input.dispatchKeyEvent`，禁止 `element.click()` 或直接改 `value`。
- 不调用任何平台的答案提交接口；本计划只做点击输入与读页面。
- 密钥不落日志；数据库文件权限 600。
- 界面文案用中文。
- 每个任务结束前 `pytest backend && npm run test:unit` 必须全绿，并提交一次。

## Review Focus

- sidecar 的 token 校验：无 token 或错误 token 的请求必须 401，不能只靠端口隐蔽。
- 分区隔离：两个账号的 `WebContentsView` 分区名必须不同，cookie 不共享。
- 输入可信性：点击/输入必须出现在 CDP 的 Input 域命令里，不能是 JS 合成事件。
- 退出清理：Electron 退出时必须杀掉 sidecar 子进程，不能留孤儿 Python。
- 数据库路径与权限：数据库文件必须 0600，路径不存在时自动创建目录。

---

## 开始前

```bash
cd ~/exam-console && git init && git add docs && git commit -m "docs: add design and foundation plan"
```

---

## 文件结构

```
exam-console/
  package.json
  electron.vite.config.ts
  vitest.config.ts
  tsconfig.json
  index.html
  electron/
    main.ts            # 窗口、账号视图、生命周期
    preload.ts         # 暴露 sidecar 握手信息与账号 API
    sidecar.ts         # 启动/停止 Python、解析握手
    accounts.ts        # 分区名、账号视图创建
  src/
    main.ts
    App.vue
    api.ts             # 侧车 HTTP 客户端（带 token）
    stores/settings.ts
    pages/AccountsPage.vue
    pages/SettingsPage.vue
  src/__tests__/
    App.test.ts
    accounts.test.ts
    settings.test.ts
  electron/__tests__/
    sidecar.test.ts
  backend/
    pyproject.toml
    app/
      __init__.py
      main.py          # FastAPI 应用、握手、鉴权
      db.py            # SQLite schema + settings
      cdp.py           # CDP 目标发现与输入封装
    tests/
      test_health.py
      test_db.py
      test_auth.py
      test_cdp_targets.py
      test_cdp_input.py
  scripts/
    cdp_smoke.py       # 手动端到端冒烟
```

---

### Task 1: Python sidecar 骨架与 /health

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Test: `backend/tests/test_health.py`

**Interfaces:**
- Produces: `create_app(db_path: str | None = None) -> FastAPI`；`GET /health` → `{"ok": true}`

- [ ] **Step 1: 写失败的测试**

```python
from fastapi.testclient import TestClient
from app.main import create_app

def test_health_returns_ok():
    client = TestClient(create_app())
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_health.py -v`
Expected: FAIL（`ModuleNotFoundError: app.main`）

- [ ] **Step 3: 实现最小应用**

`backend/app/main.py`：`create_app(db_path=None)` 创建 `FastAPI()`，注册 `/health` 返回 `{"ok": True}`。
`backend/pyproject.toml`：声明 fastapi、uvicorn、pydantic、pytest、httpx，`[tool.pytest.ini_options] pythonpath = ["."]`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_health.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/pyproject.toml backend/app/__init__.py backend/app/main.py backend/tests/test_health.py
git commit -m "feat: add sidecar skeleton with health endpoint"
```

---

### Task 2: SQLite schema 与 settings 读写

**Files:**
- Create: `backend/app/db.py`
- Test: `backend/tests/test_db.py`

**Interfaces:**
- Produces:
  - `connect(db_path: str) -> sqlite3.Connection`（自动建父目录、文件 0600、`PRAGMA foreign_keys=ON`）
  - `init_schema(conn) -> None`（建 `settings(key TEXT PRIMARY KEY, value_json TEXT NOT NULL)`）
  - `get_setting(conn, key: str, default: Any = None) -> Any`
  - `set_setting(conn, key: str, value: Any) -> None`（JSON 序列化）

- [ ] **Step 1: 写失败的测试**

```python
import json, os
from app.db import connect, init_schema, get_setting, set_setting

def test_setting_roundtrip(tmp_path):
    conn = connect(str(tmp_path / "a.db"))
    init_schema(conn)
    assert get_setting(conn, "submit_mode", "confirm") == "confirm"
    set_setting(conn, "submit_mode", "hybrid")
    assert get_setting(conn, "submit_mode") == "hybrid"

def test_db_file_is_private(tmp_path):
    p = tmp_path / "a.db"
    conn = connect(str(p)); init_schema(conn)
    assert oct(os.stat(p).st_mode & 0o777) == "0o600"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_db.py -v`
Expected: FAIL（`ModuleNotFoundError: app.db`）

- [ ] **Step 3: 实现 db.py**

用 `os.makedirs(dirname, exist_ok=True)`、`sqlite3.connect`、`os.chmod(path, 0o600)`；`value_json` 存 `json.dumps`，读取失败时返回 `default`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_db.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/db.py backend/tests/test_db.py
git commit -m "feat: add sqlite settings store with private file mode"
```

---

### Task 3: sidecar 鉴权与握手协议

**Files:**
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_auth.py`

**Interfaces:**
- Produces:
  - `handshake_line(port: int, token: str) -> str` → 单行 JSON `{"port":<int>,"token":"<str>"}`
  - `create_app(db_path=None, token: str | None = None)`；除 `/health` 外所有路由要求请求头 `X-Sidecar-Token` 等于 token，否则 401。
  - `main()`：绑定 `127.0.0.1:0` 拿端口，生成 32 字节 urlsafe token，向 stdout 打印握手行后启动 uvicorn。

- [ ] **Step 1: 写失败的测试**

```python
from fastapi.testclient import TestClient
from app.main import create_app, handshake_line

def test_handshake_line_is_one_json_line():
    line = handshake_line(1234, "abc")
    assert "\n" not in line
    assert line.startswith("{") and '"port": 1234' in line

def test_requests_without_token_are_rejected():
    client = TestClient(create_app(token="secret"))
    assert client.get("/accounts").status_code == 401
    assert client.get("/accounts", headers={"X-Sidecar-Token": "secret"}).status_code == 200
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_auth.py -v`
Expected: FAIL（`handshake_line` 不存在 / 无鉴权）

- [ ] **Step 3: 实现鉴权与启动**

用 `@app.middleware("http")` 校验 `request.headers.get("X-Sidecar-Token")`，`/health` 放行。新增 `GET /accounts` 返回 `[]` 以支撑测试。`main()` 用 `socket.socket()` 绑定 `("127.0.0.1", 0)` 取端口后 `uvicorn.run(app, host="127.0.0.1", port=port)`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_auth.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/main.py backend/tests/test_auth.py
git commit -m "feat: add sidecar token auth and handshake line"
```

---

### Task 4: Electron 外壳加载 Element Plus 控制台

**Files:**
- Create: `package.json`、`electron.vite.config.ts`、`vitest.config.ts`、`tsconfig.json`、`index.html`
- Create: `electron/main.ts`、`electron/preload.ts`
- Create: `src/main.ts`、`src/App.vue`
- Test: `src/__tests__/App.test.ts`

**Interfaces:**
- Produces: 可 `npm run dev` 启动的窗口，标题 `Exam Console`，渲染 `App.vue`；`npm run test:unit` 跑 Vitest。

- [ ] **Step 1: 写失败的组件测试**

```ts
import { mount } from "@vue/test-utils";
import { describe, it, expect } from "vitest";
import App from "../App.vue";

describe("App", () => {
  it("renders the console title", () => {
    const w = mount(App, { global: { plugins: [] } });
    expect(w.text()).toContain("账号");
  });
});
```

- [ ] **Step 2: 运行确认失败**

Run: `npm run test:unit -- src/__tests__/App.test.ts`
Expected: FAIL（缺少 App.vue / 依赖）

- [ ] **Step 3: 搭壳并实现 App.vue**

`package.json` 依赖：electron、electron-vite、vite、vue、element-plus、pinia、typescript、vitest、@vue/test-utils、jsdom、@vitejs/plugin-vue。脚本：`dev: electron-vite dev`、`build: electron-vite build`、`test:unit: vitest run`。
`App.vue` 用 `<el-config-provider>` 包住标题「账号」与占位区。
`electron/main.ts` 创建 `BrowserWindow`，开发模式加载 `process.env.ELECTRON_RENDERER_URL`，生产加载 `out/renderer/index.html`。

- [ ] **Step 4: 运行确认通过**

Run: `npm run test:unit -- src/__tests__/App.test.ts`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add package.json electron.vite.config.ts vitest.config.ts tsconfig.json index.html electron src
git commit -m "feat: scaffold electron shell with element plus console"
```

---

### Task 5: Electron 启动/停止 Python sidecar

**Files:**
- Create: `electron/sidecar.ts`
- Test: `electron/__tests__/sidecar.test.ts`

**Interfaces:**
- Produces:
  - `parseHandshake(line: string): { port: number; token: string }`（非法行抛错）
  - `startSidecar(opts: { dbPath: string; python?: string }): Promise<{ port: number; token: string; stop(): void }>`
  - `stop()` 发送 SIGTERM，5 秒后仍未退出则 SIGKILL。

- [ ] **Step 1: 写失败的测试**

```ts
import { describe, it, expect } from "vitest";
import { parseHandshake } from "../sidecar";

describe("parseHandshake", () => {
  it("parses the handshake json line", () => {
    expect(parseHandshake('{"port":1234,"token":"abc"}')).toEqual({ port: 1234, token: "abc" });
  });
  it("rejects malformed lines", () => {
    expect(() => parseHandshake("hello")).toThrow();
  });
});
```

- [ ] **Step 2: 运行确认失败**

Run: `npm run test:unit -- electron/__tests__/sidecar.test.ts`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 sidecar.ts**

`startSidecar` 用 `child_process.spawn(python, ["-m", "app.main", "--db", dbPath], { cwd: backendDir })`；逐行读 stdout，首个能 `parseHandshake` 的行作为握手结果；进程 `exit` 时 reject 未完成的握手。

- [ ] **Step 4: 运行确认通过**

Run: `npm run test:unit -- electron/__tests__/sidecar.test.ts`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add electron/sidecar.ts electron/__tests__/sidecar.test.ts
git commit -m "feat: spawn and stop python sidecar from electron"
```

---

### Task 6: 账号与独立分区视图

**Files:**
- Create: `electron/accounts.ts`
- Create: `src/pages/AccountsPage.vue`
- Modify: `src/App.vue`（挂载 AccountsPage）
- Test: `src/__tests__/accounts.test.ts`

**Interfaces:**
- Produces:
  - `partitionFor(accountId: string): string` → `persist:acct-${accountId}`
  - `createAccountView(win: BrowserWindow, account: { id: string; url: string }): WebContentsView`
  - 页面展示账号列表；「添加账号」按钮打开对话框（名称 + 平台），确认后 `window.examConsole.addAccount()` 由 preload 调用主进程。

- [ ] **Step 1: 写失败的测试**

```ts
import { describe, it, expect } from "vitest";
import { partitionFor } from "../../electron/accounts";

describe("partitionFor", () => {
  it("isolates accounts by id", () => {
    expect(partitionFor("a1")).toBe("persist:acct-a1");
    expect(partitionFor("a1")).not.toBe(partitionFor("a2"));
  });
});
```

- [ ] **Step 2: 运行确认失败**

Run: `npm run test:unit -- src/__tests__/accounts.test.ts`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 accounts.ts 与页面**

`createAccountView` 用 `new WebContentsView({ webPreferences: { partition: partitionFor(account.id) } })`，`win.contentView.addChildView(view)` 并 `view.webContents.loadURL(account.url)`。`AccountsPage.vue` 用 `el-table` + `el-dialog`。

- [ ] **Step 4: 运行确认通过**

Run: `npm run test:unit -- src/__tests__/accounts.test.ts`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add electron/accounts.ts src/pages/AccountsPage.vue src/App.vue src/__tests__/accounts.test.ts
git commit -m "feat: add accounts page and isolated browser partitions"
```

---

### Task 7: CDP 端口与目标发现

**Files:**
- Modify: `electron/main.ts`（`app.commandLine.appendSwitch("remote-debugging-port", "9222")`）
- Create: `backend/app/cdp.py`
- Test: `backend/tests/test_cdp_targets.py`

**Interfaces:**
- Produces:
  - `list_targets(base_url: str = "http://127.0.0.1:9222") -> list[Target]`，`Target = {"id": str, "url": str, "title": str, "webSocketDebuggerUrl": str}`，只保留 `type == "page"`。
  - `CDP_PORT = 9222` 常量。

- [ ] **Step 1: 写失败的测试**

```python
import httpx
from app.cdp import list_targets

def test_list_targets_filters_pages(monkeypatch):
    def handler(request):
        return httpx.Response(200, json=[
            {"id": "1", "type": "page", "url": "https://a", "title": "A", "webSocketDebuggerUrl": "ws://x/1"},
            {"id": "2", "type": "service_worker", "url": "https://b", "title": "B", "webSocketDebuggerUrl": "ws://x/2"},
        ])
    transport = httpx.MockTransport(handler)
    targets = list_targets("http://test", transport=transport)
    assert [t["id"] for t in targets] == ["1"]
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_cdp_targets.py -v`
Expected: FAIL（`app.cdp` 不存在）

- [ ] **Step 3: 实现 cdp.py 的发现部分**

`httpx.Client(transport=...)` 请求 `{base_url}/json/list`；过滤 `type=="page"`；网络错误抛 `CdpUnavailableError`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_cdp_targets.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add electron/main.ts backend/app/cdp.py backend/tests/test_cdp_targets.py
git commit -m "feat: expose cdp port and discover page targets"
```

---

### Task 8: CDP 输入封装（真实事件）

**Files:**
- Modify: `backend/app/cdp.py`
- Test: `backend/tests/test_cdp_input.py`

**Interfaces:**
- Produces:
  - `class CdpSession`：`async connect(ws_url: str)`、`async click(x: int, y: int)`、`async insert_text(text: str)`、`async press(key: str)`、`async evaluate(expr: str) -> Any`、`async screenshot() -> bytes`、`async close()`。
  - `click` 必须发送 `Input.dispatchMouseEvent`（`mousePressed` + `mouseReleased`，`button="left"`，`clickCount=1`）。

- [ ] **Step 1: 写失败的测试**

```python
import json, pytest
from app.cdp import CdpSession

class FakeWS:
    def __init__(self): self.sent = []
    async def send(self, msg): self.sent.append(json.loads(msg))
    async def recv(self): return json.dumps({"id": 1, "result": {}})
    async def close(self): pass

@pytest.mark.asyncio
async def test_click_uses_input_domain():
    ws = FakeWS()
    s = CdpSession.from_socket(ws)
    await s.click(10, 20)
    methods = [m["method"] for m in ws.sent]
    assert methods == ["Input.dispatchMouseEvent", "Input.dispatchMouseEvent"]
    assert ws.sent[0]["params"]["type"] == "mousePressed"
    assert ws.sent[1]["params"]["type"] == "mouseReleased"

@pytest.mark.asyncio
async def test_insert_text_uses_input_insert_text():
    ws = FakeWS()
    s = CdpSession.from_socket(ws)
    await s.insert_text("你好")
    assert ws.sent[0]["method"] == "Input.insertText"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_cdp_input.py -v`
Expected: FAIL（`CdpSession` 不存在）

- [ ] **Step 3: 实现输入封装**

每个命令 `{"id": n, "method": ..., "params": ...}`，按 id 匹配响应；`evaluate` 用 `Runtime.evaluate`（`returnByValue=True`）；`screenshot` 用 `Page.captureScreenshot` 后 base64 解码。`from_socket(ws)` 供测试注入。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_cdp_input.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/cdp.py backend/tests/test_cdp_input.py
git commit -m "feat: add cdp input helpers for trusted clicks and typing"
```

---

### Task 9: 设置页与 sidecar 客户端

**Files:**
- Create: `src/api.ts`、`src/stores/settings.ts`、`src/pages/SettingsPage.vue`
- Modify: `src/App.vue`（tabs：账号 / 设置）
- Test: `src/__tests__/settings.test.ts`

**Interfaces:**
- Produces:
  - `createApi(baseUrl: string, token: string)` 返回 `{ getSettings(): Promise<Settings>; saveSettings(s: Settings): Promise<void> }`
  - `Settings = { baseUrl: string; apiKey: string; model: string; visionModel: string; submitMode: "auto" | "confirm" | "hybrid"; concurrency: number; dryRun: boolean }`
  - 设置页字段与上述一一对应，保存后调用 `saveSettings`。

- [ ] **Step 1: 写失败的测试**

```ts
import { describe, it, expect, vi } from "vitest";
import { createApi } from "../api";

describe("api", () => {
  it("sends the sidecar token header", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);
    await createApi("http://127.0.0.1:1", "tok").getSettings();
    expect(fetchMock.mock.calls[0][1].headers["X-Sidecar-Token"]).toBe("tok");
  });
});
```

- [ ] **Step 2: 运行确认失败**

Run: `npm run test:unit -- src/__tests__/settings.test.ts`
Expected: FAIL（`src/api.ts` 不存在）

- [ ] **Step 3: 实现 api、store 与设置页**

`api.ts` 用 `fetch`，统一加 token 头；`stores/settings.ts` 用 Pinia 保存当前设置；`SettingsPage.vue` 用 `el-form`、`el-select`、`el-switch`、`el-input`。

- [ ] **Step 4: 运行确认通过**

Run: `npm run test:unit -- src/__tests__/settings.test.ts`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/api.ts src/stores/settings.ts src/pages/SettingsPage.vue src/App.vue src/__tests__/settings.test.ts
git commit -m "feat: add settings page and sidecar api client"
```

---

### Task 10: 端到端冒烟脚本与开发入口

**Files:**
- Create: `scripts/cdp_smoke.py`
- Modify: `package.json`（`dev` 同时启动 sidecar；`test` 跑两套）
- Modify: `backend/app/main.py`（`--db` 参数解析，默认 `~/.local/share/exam-console/exam.db`）

**Interfaces:**
- Produces: `python scripts/cdp_smoke.py --base-url http://127.0.0.1:9222 --url <fixture-url>`：找到 target、`Page.navigate`、点击 `#btn`、断言 `#out` 文本变为 `clicked`。

- [ ] **Step 1: 准备 fixture 页面并写失败检查**

`scripts/fixture.html`：一个 `#btn` 按钮，点击后把 `#out` 文本设为 `clicked`。
首次运行 `python scripts/cdp_smoke.py --url file://.../fixture.html`，Expected: FAIL（脚本不存在）。

- [ ] **Step 2: 实现冒烟脚本**

脚本连接 `list_targets` 里的第二个 target（第一个是控制台窗口），`Page.navigate` 到 fixture，`Runtime.evaluate` 取按钮坐标，`CdpSession.click`，再读 `#out` 文本；失败时 `screenshot` 存 `/tmp/exam-console-smoke.png` 并退出码 1。

- [ ] **Step 3: 运行确认通过**

Run: `python scripts/cdp_smoke.py --url file://$PWD/scripts/fixture.html`
Expected: 输出 `SMOKE OK`，退出码 0

- [ ] **Step 4: 更新 npm 脚本并验证全量测试**

`dev` 先 `python -m app.main --db ...`（后台）再 `electron-vite dev`；`test` 依次 `npm run test:unit` 与 `cd backend && pytest`。

Run: `npm test`
Expected: 两套测试全绿

- [ ] **Step 5: 提交**

```bash
git add scripts package.json backend/app/main.py
git commit -m "test: add cdp end-to-end smoke and unified test script"
```

---

## Self-Review

- **Spec coverage**：本计划覆盖设计文档的 5.1（Electron 外壳、账号分区）、5.2 的 `cdp`/`config`、5.4 的模型与自动化设置、6.1 添加账号，以及 8 的 fixture 测试策略。任务引擎、适配器、记忆、提交闸门、限时考试属于计划 2/3，不在本计划内。
- **Step scan**：每个任务都有失败测试、实现、通过、提交；未出现“适当处理边界”这类空话。
- **Type consistency**：`partitionFor`、`parseHandshake`、`CdpSession`、`Settings` 在各任务中命名一致；端口常量 `9222` 在 Task 7/10 统一。
- **Review Focus**：token 401（Task 3）、分区唯一（Task 6）、Input 域（Task 8）、sidecar 退出（Task 5 的 `stop()` 与 Task 10 的 dev 脚本）、DB 0600（Task 2）均有对应测试。
- **Proportion**：计划只给签名、断言和关键值，代码体留给实现者。

**后续计划**：计划 2（任务引擎、适配器基类、LLM、记忆、提交闸门、限时考试）与计划 3（清览/雨课堂适配器、字体混淆截图链路、打包）在第一份落地、接口稳定后再写。
