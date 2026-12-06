# 本地多账号作业工作台 · 实现计划 2/3：自动化核心

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不接真实平台的前提下，做出可运行的自动化核心：任务持久化、题目指纹与记忆、OpenAI 兼容求解器、限时预算、适配器接口、任务引擎与提交闸门、任务 API 与界面，并用本地 fixture 页面端到端跑通一次“作答→交卷”。

**Architecture:** sidecar 仍是不变的核心：`store` 落库，`memory` 复用答案，`solver` 调模型，`engine` 串起适配器与 CDP 驱动，`api` 暴露任务操作。适配器只通过 `PageDriver`（CDP 封装）读写页面，fixture 适配器跑本地页面验证整条链路。

**Tech Stack:** 沿用计划 1：FastAPI、SQLite、httpx、pytest、Vue 3 + Element Plus、Vitest；新增无第三方依赖的实现。

**Spec:** `docs/superpowers/specs/2026-12-06-exam-console-design.md`

## Global Constraints

- 所有点击/输入仍走 CDP Input 域；适配器不得直接改 DOM 提交。
- 交卷必须经过 `submit_mode` 闸门；`dry-run` 不写入、不提交。
- 限时考试以平台截止时间为准，预留 90 秒交卷窗口。
- 记忆按账号隔离为默认；只有可验证的逐题结果才更新正确性。
- 密钥只走 keyring；数据库只存非敏感设置。
- 每个任务结束前 `npm test` 全绿并提交一次。

## Review Focus

- 引擎在 `paused`/`awaiting_confirm` 时不得继续写页面或提交。
- 截止时间已过时必须停止作答并尝试交卷，不得继续循环。
- `dry-run` 下不得产生任何 `answer_problem` 类写操作。
- 记忆命中但置信度低时不得跳过模型复核（阈值可配）。
- 求解器返回非法 JSON 时必须降级为失败题目，不得崩溃整卷。

---

## 文件结构

```
backend/app/
  store.py        # 账号/任务/题目/记忆/日志仓储
  memory.py       # 指纹、命中、正确性更新
  solver.py       # OpenAI 兼容客户端与答案解析
  deadline.py     # 倒计时预算与强制交卷判定
  adapters/
    base.py       # PageDriver/Adapter 协议与数据类型
    fixture.py    # 本地 fixture 页面适配器
  engine.py       # 任务循环、闸门、暂停/恢复
  api_tasks.py    # 任务 REST + 事件
backend/tests/
  test_store.py test_memory.py test_solver.py test_deadline.py
  test_adapter_fixture.py test_engine.py test_tasks_api.py
backend/fixtures/exam.html
src/pages/TasksPage.vue
src/__tests__/tasks.test.ts
scripts/fixture_exam.html
scripts/e2e_fixture.py
```

---

### Task 1: 持久化（账号 / 任务 / 题目 / 记忆 / 日志）

**Files:**
- Create: `backend/app/store.py`
- Modify: `backend/app/main.py`（启动时 `store.init_schema`）
- Test: `backend/tests/test_store.py`

**Interfaces:**
- Produces（`conn` 均为 `sqlite3.Connection`）:
  - `init_schema(conn) -> None`
  - `create_account(conn, name, platform) -> str`（返回 uuid）
  - `create_task(conn, account_id, url, mode, deadline_at: str | None) -> int`
  - `get_task(conn, task_id) -> dict | None`，字段 `id, account_id, url, mode, status, progress, deadline_at, error, created_at`
  - `set_task_status(conn, task_id, status, error=None) -> None`
  - `add_question(conn, task_id, account_id, platform, external_id, qtype, stem, options_json, answer_json, confidence, source) -> int`
  - `upsert_memory(conn, platform, stem_hash, stem, answer_json, correct: bool | None) -> None`
  - `find_memory(conn, platform, stem_hash, account_id) -> dict | None`（账号隔离由 `account_id` 落在 memories 表）
  - `add_log(conn, task_id, step, level, detail) -> None`

- [ ] **Step 1: 写失败的测试**

```python
from app import db, store

def test_task_roundtrip(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "示例用户", "qingline")
    tid = store.create_task(conn, aid, "https://x", "confirm", None)
    t = store.get_task(conn, tid)
    assert t["status"] == "queued" and t["account_id"] == aid
    store.set_task_status(conn, tid, "running")
    assert store.get_task(conn, tid)["status"] == "running"

def test_memory_is_account_scoped(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    a = store.create_account(conn, "A", "qingline"); b = store.create_account(conn, "B", "qingline")
    store.upsert_memory(conn, "qingline", "h1", "题目", '["A"]', True, a)
    assert store.find_memory(conn, "qingline", "h1", a) is not None
    assert store.find_memory(conn, "qingline", "h1", b) is None
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_store.py -v`
Expected: FAIL（`app.store` 不存在）

- [ ] **Step 3: 实现 store.py**

建表：`accounts(id, name, platform, created_at)`、`tasks(...)`、`questions(...)`、`memories(id, account_id, platform, stem_hash, stem, answer_json, times_used, times_correct, updated_at)`、`logs(...)`；`upsert_memory` 用 `(account_id, platform, stem_hash)` 唯一键累加计数。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_store.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/store.py backend/app/main.py backend/tests/test_store.py
git commit -m "feat: add persistence for accounts, tasks, questions, memory"
```

---

### Task 2: 题目指纹与记忆复用

**Files:**
- Create: `backend/app/memory.py`
- Test: `backend/tests/test_memory.py`

**Interfaces:**
- Produces:
  - `fingerprint(stem: str) -> str`（去空白/标点、全角转半角后 sha256）
  - `decide(memory: dict | None, confidence: float, threshold: float) -> str` → `"reuse" | "verify" | "solve"`

- [ ] **Step 1: 写失败的测试**

```python
from app.memory import fingerprint, decide

def test_fingerprint_ignores_whitespace_and_punctuation():
    assert fingerprint(" 内存空间是（）。 ") == fingerprint("内存空间是()")

def test_reuse_only_when_confident():
    assert decide({"answer_json": '["A"]', "times_correct": 3}, 0.9, 0.6) == "reuse"
    assert decide({"answer_json": '["A"]', "times_correct": 3}, 0.3, 0.6) == "verify"
    assert decide(None, 0.9, 0.6) == "solve"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_memory.py -v`
Expected: FAIL（`app.memory` 不存在）

- [ ] **Step 3: 实现 memory.py**

用 `unicodedata.normalize("NFKC", stem)`、去掉 `\s` 与 `string.punctuation`/中文标点，`hashlib.sha256`.

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_memory.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/memory.py backend/tests/test_memory.py
git commit -m "feat: add question fingerprint and memory reuse policy"
```

---

### Task 3: OpenAI 兼容求解器

**Files:**
- Create: `backend/app/solver.py`
- Test: `backend/tests/test_solver.py`

**Interfaces:**
- Produces:
  - `class SolveError(Exception)`
  - `async solve(settings: dict, question: dict, transport=None) -> dict`，返回 `{"answer": list[str], "confidence": float, "rationale": str}`。
  - 请求 `POST {baseUrl}/chat/completions`，模型取 `settings["model"]`，要求 JSON 输出；非法 JSON 抛 `SolveError`。

- [ ] **Step 1: 写失败的测试**

```python
import httpx, pytest
from app.solver import solve, SolveError

SETTINGS = {"baseUrl": "http://llm", "apiKey": "k", "model": "m"}

@pytest.mark.asyncio
async def test_solve_parses_json_answer():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":["B"],"confidence":0.9,"rationale":"x"}'}}]})
    q = {"stem": "题目", "type": 1, "options": [{"key": "A", "text": "甲"}, {"key": "B", "text": "乙"}]}
    out = await solve(SETTINGS, q, transport=httpx.MockTransport(handler))
    assert out == {"answer": ["B"], "confidence": 0.9, "rationale": "x"}

@pytest.mark.asyncio
async def test_solve_rejects_invalid_json():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})
    with pytest.raises(SolveError):
        await solve(SETTINGS, {"stem": "q", "type": 1, "options": []}, transport=httpx.MockTransport(handler))
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_solver.py -v`
Expected: FAIL（`app.solver` 不存在）

- [ ] **Step 3: 实现 solver.py**

拼 system/user prompt（题型、选项、要求只输出 JSON）；`httpx.AsyncClient`，60 秒超时；校验 `answer` 为 list、`confidence` 在 0..1。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_solver.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/solver.py backend/tests/test_solver.py
git commit -m "feat: add openai-compatible solver with strict json parsing"
```

---

### Task 4: 限时预算

**Files:**
- Create: `backend/app/deadline.py`
- Test: `backend/tests/test_deadline.py`

**Interfaces:**
- Produces:
  - `parse_remaining(text: str) -> int | None`（支持 `01:23:45`、`09小时50分钟23秒`、`177小时...`，返回秒）
  - `budget(remaining_seconds: int | None, reserve: int = 90) -> dict` → `{"remaining": int, "must_submit": bool, "expired": bool}`

- [ ] **Step 1: 写失败的测试**

```python
from app.deadline import parse_remaining, budget

def test_parse_remaining_formats():
    assert parse_remaining("01:02:03") == 3723
    assert parse_remaining("09小时50分钟23秒") == 9*3600 + 50*60 + 23
    assert parse_remaining("无") is None

def test_budget_reserves_submit_window():
    assert budget(1000)["must_submit"] is False
    assert budget(60)["must_submit"] is True
    assert budget(0)["expired"] is True
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_deadline.py -v`
Expected: FAIL（`app.deadline` 不存在）

- [ ] **Step 3: 实现 deadline.py**

正则匹配 `\d+:\d{2}:\d{2}` 与 `(\d+)小时(\d+)分钟(\d+)秒`；`budget` 在 `remaining <= reserve` 时 `must_submit=True`，`<=0` 时 `expired=True`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_deadline.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/deadline.py backend/tests/test_deadline.py
git commit -m "feat: add exam deadline budget and forced submit decision"
```

---

### Task 5: 适配器协议与 fixture 适配器

**Files:**
- Create: `backend/app/adapters/__init__.py`、`backend/app/adapters/base.py`、`backend/app/adapters/fixture.py`
- Create: `backend/fixtures/exam.html`
- Test: `backend/tests/test_adapter_fixture.py`

**Interfaces:**
- Produces:
  - `class PageDriver(Protocol)`: `async navigate(url)`, `async evaluate(expr)`, `async click(x, y)`, `async type_text(text)`, `async press(key)`, `async screenshot() -> bytes`
  - `class Adapter(Protocol)`: `platform: str`; `async identify(driver) -> bool`; `async enter(driver)`; `async questions(driver) -> list[dict]`（`{"external_id","stem","type","options"}`）；`async answer(driver, ref, values: list[str])`; `async verify(driver, ref, values) -> bool`; `async submit(driver)`
  - `FixtureAdapter`：读取 `#q-stem`、`input[value]`、`#submit`，写答案后 `#status` 变为 `saved`，交卷后为 `submitted`。

- [ ] **Step 1: 写失败的测试**

```python
import pytest
from app.adapters.fixture import FixtureAdapter

class StubDriver:
    def __init__(self): self.ops = []
    async def navigate(self, url): self.ops.append(("nav", url))
    async def evaluate(self, expr): self.ops.append(("eval", expr)); return "ok"
    async def click(self, x, y): self.ops.append(("click", x, y))
    async def type_text(self, text): self.ops.append(("type", text))
    async def press(self, key): self.ops.append(("press", key))
    async def screenshot(self): return b""

@pytest.mark.asyncio
async def test_fixture_adapter_reads_and_answers():
    d = StubDriver(); a = FixtureAdapter()
    await a.enter(d)
    assert any(op[0] == "nav" for op in d.ops)
    await a.answer(d, {"external_id": "q1"}, ["B"])
    assert any(op[0] in ("click", "type") for op in d.ops)
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_adapter_fixture.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现协议与适配器**

`fixture.py` 里所有读写都通过 `driver.evaluate` 取 DOM 信息、`driver.click/type_text` 操作；`exam.html` 包含单选、填空与交卷按钮，状态写入 `#status`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_adapter_fixture.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/adapters backend/fixtures backend/tests/test_adapter_fixture.py
git commit -m "feat: add adapter protocol and fixture exam adapter"
```

---

### Task 6: 任务引擎与提交闸门

**Files:**
- Create: `backend/app/engine.py`
- Test: `backend/tests/test_engine.py`

**Interfaces:**
- Produces:
  - `async run_task(conn, task_id, *, adapter, driver, solve_fn, settings, should_stop, confirm) -> dict`
  - `should_stop` 回调返回 `True` 时在题目边界退出并保持 `paused`。
  - `settings = {"submitMode": "auto"|"confirm"|"hybrid", "dryRun": bool, "confidenceThreshold": float}`
  - 返回 `{"status": "...", "answered": int, "submitted": bool}`。

- [ ] **Step 1: 写失败的测试**

```python
import pytest
from app import db, store
from app.engine import run_task

class FakeAdapter:
    platform = "fixture"
    def __init__(self): self.writes = []; self.submitted = False
    async def identify(self, d): return True
    async def enter(self, d): pass
    async def questions(self, d): return [{"external_id": "q1", "stem": "1+1", "type": 1, "options": [{"key": "A", "text": "2"}]}]
    async def answer(self, d, ref, values): self.writes.append(values)
    async def verify(self, d, ref, values): return True
    async def submit(self, d): self.submitted = True

@pytest.mark.asyncio
async def test_dry_run_never_writes(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture"); tid = store.create_task(conn, aid, "u", "auto", None)
    a = FakeAdapter()
    async def solve(q, s): return {"answer": ["A"], "confidence": 0.9, "rationale": ""}
    out = await run_task(conn, tid, adapter=a, driver=None, solve_fn=solve,
                         settings={"submitMode": "auto", "dryRun": True, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: True)
    assert a.writes == [] and a.submitted is False
    assert out["submitted"] is False

@pytest.mark.asyncio
async def test_confirm_mode_submits_only_after_confirmation(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture"); tid = store.create_task(conn, aid, "u", "confirm", None)
    a = FakeAdapter()
    async def solve(q, s): return {"answer": ["A"], "confidence": 0.9, "rationale": ""}
    out = await run_task(conn, tid, adapter=a, driver=None, solve_fn=solve,
                         settings={"submitMode": "confirm", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: False)
    assert a.submitted is False and out["status"] == "awaiting_confirm"
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_engine.py -v`
Expected: FAIL（`app.engine` 不存在）

- [ ] **Step 3: 实现 engine.py**

循环：识别 → 逐题读 → 记忆决策 → 求解 → `dryRun` 跳过写入 → verify → 记库；`should_stop` 在每个题边界检查；结束后按模式决定 `submit` 或停在 `awaiting_confirm`；`hybrid` 仅在全部置信度达标且无主观题时自动交。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_engine.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/engine.py backend/tests/test_engine.py
git commit -m "feat: add task engine with submit gates and dry-run"
```

---

### Task 7: 任务 API

**Files:**
- Create: `backend/app/api_tasks.py`
- Modify: `backend/app/main.py`（挂载路由）
- Test: `backend/tests/test_tasks_api.py`

**Interfaces:**
- Produces（均需 token；`/health` 除外）:
  - `POST /tasks` body `{account_id, url, mode}` → `{id}`
  - `GET /tasks` → `[{id, status, progress, url}]`
  - `POST /tasks/{id}/pause`、`POST /tasks/{id}/resume`、`POST /tasks/{id}/confirm`
  - `GET /tasks/{id}/events` → 最近 100 条日志

- [ ] **Step 1: 写失败的测试**

```python
from fastapi.testclient import TestClient
from app.main import create_app

H = {"X-Sidecar-Token": "t"}

def test_create_and_list_tasks(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    aid = client.post("/accounts", json={"name": "A", "platform": "fixture"}, headers=H).json()["id"]
    tid = client.post("/tasks", json={"account_id": aid, "url": "https://x", "mode": "confirm"}, headers=H).json()["id"]
    tasks = client.get("/tasks", headers=H).json()
    assert tasks[0]["id"] == tid

def test_task_requires_token(tmp_path):
    client = TestClient(create_app(db_path=str(tmp_path / "a.db"), token="t"))
    assert client.get("/tasks").status_code == 401
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_tasks_api.py -v`
Expected: FAIL（`/tasks` 404）

- [ ] **Step 3: 实现 api_tasks.py 与账号落库**

`POST /accounts` 改为写 `store.create_account` 并返回 `{id}`；任务接口用 `store` 读写，暂停/恢复只改状态，确认后把任务标记为 `queued` 供后续执行器接。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_tasks_api.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/api_tasks.py backend/app/main.py backend/tests/test_tasks_api.py
git commit -m "feat: add task api with accounts persisted"
```

---

### Task 8: 任务页

**Files:**
- Create: `src/pages/TasksPage.vue`
- Modify: `src/api.ts`、`src/App.vue`
- Test: `src/__tests__/tasks.test.ts`

**Interfaces:**
- Produces:
  - `createApi(...)` 增加 `listTasks()`, `createTask(input)`, `pauseTask(id)`, `resumeTask(id)`。
  - 任务页表格列：链接、状态、进度；操作：暂停/恢复/确认。

- [ ] **Step 1: 写失败的测试**

```ts
import { describe, it, expect, vi } from "vitest";
import { createApi } from "../api";

describe("tasks api", () => {
  it("posts a new task with the token", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ id: 1 }) });
    vi.stubGlobal("fetch", fetchMock);
    await createApi("http://127.0.0.1:1", "tok").createTask({ account_id: "a", url: "u", mode: "confirm" });
    expect(fetchMock.mock.calls[0][0]).toContain("/tasks");
    expect(fetchMock.mock.calls[0][1].headers["X-Sidecar-Token"]).toBe("tok");
  });
});
```

- [ ] **Step 2: 运行确认失败**

Run: `npm run test:unit -- src/__tests__/tasks.test.ts`
Expected: FAIL（`createTask` 不存在）

- [ ] **Step 3: 实现 API 方法与任务页**

`api.ts` 增加四个方法；`TasksPage.vue` 用 `el-table` + 按钮；`App.vue` 增加第三个 tab「任务」。

- [ ] **Step 4: 运行确认通过**

Run: `npm run test:unit -- src/__tests__/tasks.test.ts`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/api.ts src/pages/TasksPage.vue src/App.vue src/__tests__/tasks.test.ts
git commit -m "feat: add tasks page and task api client"
```

---

### Task 9: fixture 页面端到端执行

**Files:**
- Create: `scripts/fixture_exam.html`、`scripts/e2e_fixture.py`
- Modify: `package.json`（`e2e:fixture`）

**Interfaces:**
- Produces: `.venv/bin/python scripts/e2e_fixture.py`：启动或连接 Electron，打开 fixture 页面，跑 `FixtureAdapter` + 规则求解器（不调用真实模型）→ 作答 → 自动交卷 → 打印 `E2E FIXTURE OK`。

- [ ] **Step 1: 运行确认失败**

Run: `.venv/bin/python scripts/e2e_fixture.py`
Expected: FAIL（文件不存在）

- [ ] **Step 2: 实现 fixture 与脚本**

fixture 页面含 2 道单选 + 1 道填空 + 交卷；脚本用 `PageDriver` 包装 `CdpSession`，规则求解器按题干返回固定答案，`dryRun=False`、`submitMode=auto`，最后断言 `#status` 为 `submitted`。

- [ ] **Step 3: 运行确认通过**

Run: `.venv/bin/python scripts/e2e_fixture.py`
Expected: 输出 `E2E FIXTURE OK`

- [ ] **Step 4: 更新 npm 脚本并跑全量测试**

`e2e:fixture` 指向该脚本；`npm test` 保持单元测试。

Run: `npm test`
Expected: 全绿

- [ ] **Step 5: 提交**

```bash
git add scripts package.json
git commit -m "test: add fixture end-to-end answering and submit"
```

---

## Self-Review

- **Spec coverage**：计划 2 覆盖设计 5.2 的 `tasks/solver/memory/adapters/engine`、5.4 的提交模式与记忆设置、6.2/6.5/6.6（部分，限时判定）、6.3 的记忆写入。真实平台适配与字体混淆留给计划 3。
- **Step scan**：每个任务都有可观察的失败测试、实现、通过、提交；没有“处理边界”式空话。
- **Type consistency**：`PageDriver`、`Adapter`、`run_task`、`decide` 在各任务中签名一致；记忆唯一键 `(account_id, platform, stem_hash)` 全篇统一。
- **Review Focus**：dry-run 不写（Task 6 测试）、confirm 不自动提交（Task 6 测试）、暂停边界（Task 6 `should_stop`）、截止强制交卷（Task 4 + 6）、非法 JSON 降级（Task 3）。
- **Proportion**：只给签名、断言和关键值，正文留给实现者。

**后续**：计划 3（清览/雨课堂适配器、字体混淆截图链路、真实平台 dry-run、打包）。
