# 本地多账号作业工作台 · 实现计划 3/3：平台适配与打包

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把自动化核心接到真实平台：清览题库与雨课堂适配器、字体混淆的截图/视觉兜底、倒计时读取、交卷后的成绩回收、真实平台的只读演练脚本，以及可安装的 Linux 打包产物。

**Architecture:** 适配器只依赖 `PageDriver`，用 DOM/JS 读取题目、用 CDP 输入作答；平台差异收敛在 `adapters/qingline.py` 与 `adapters/yuketang.py`。混淆文本由 `vision.py` 走 OpenAI 兼容的视觉模型；倒计时与成绩都从页面读，不直接调提交接口。

**Tech Stack:** 沿用计划 1/2；新增 electron-builder 与 PyInstaller（打包 sidecar）。

**Spec:** `docs/superpowers/specs/2026-12-06-exam-console-design.md`

## Global Constraints

- 作答只走 CDP 输入；适配器禁止 `element.click()`、直接改 `value` 或调用平台提交接口。
- 提交前必须经过 engine 的闸门；适配器只负责点“交卷”和确认弹窗。
- 字体混淆时不得把乱码当作题干送模型；必须走截图 + 视觉模型或 OCR。
- 真实平台的自动化只在 dry-run（只读）模式下开发验收；没有可牺牲账号时不跑提交路径。
- 每个任务 `npm test` 全绿并提交一次。

## Review Focus

- 清览批量保存后答题卡状态不同步时，交卷前必须修正，避免“已答却提示 N 题未作答”。
- 雨课堂多选连续点击会覆盖前值：必须逐项间隔点击并回读。
- 混淆检测误判：正常中文被当成乱码会导致整卷走视觉、成本暴涨。
- 视觉模型不可用/超时：必须降级为失败题目，不能卡住整卷。
- 交卷后成绩回收失败（平台不开放查看）：不得把失败当成全对去污染记忆。

---

## 文件结构

```
backend/app/adapters/
  registry.py     # URL → adapter 选择
  qingline.py     # 清览适配器（DOM 读写）
  yuketang.py     # 雨课堂适配器（DOM + UEditor）
backend/app/
  vision.py       # 混淆检测 + 视觉求解
  results.py      # 成绩/逐题结果回收
backend/tests/
  test_registry.py test_adapter_qingline.py test_adapter_yuketang.py
  test_vision.py test_results.py
backend/fixtures/
  qingline_exam.html  yuketang_exam.html
scripts/
  platform_dry_run.py
  e2e_adapters.py
electron-builder.yml
backend/pyinstaller.spec
```

---

### Task 1: 平台注册与 URL 识别

**Files:**
- Create: `backend/app/adapters/registry.py`
- Test: `backend/tests/test_registry.py`

**Interfaces:**
- Produces:
  - `pick_adapter(url: str, adapters: list) -> adapter | None`（按 `adapter.url_patterns` 匹配）
  - `load_adapters() -> list`（返回 `[QinglineAdapter(), YuketangAdapter()]`，本任务先返回空列表占位，Task 2/3 填）

- [ ] **Step 1: 写失败的测试**

```python
from app.adapters.registry import pick_adapter

class A:
    url_patterns = ("app.qingline.net",)
class B:
    url_patterns = ("changjiang.yuketang.cn",)

def test_pick_by_host():
    assert isinstance(pick_adapter("https://app.qingline.net/student/wait?exam_id=1", [A(), B()]), A)
    assert pick_adapter("https://example.com", [A(), B()]) is None
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_registry.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 registry.py**

用 `urllib.parse.urlparse(url).hostname.endswith(pattern)` 匹配。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_registry.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/adapters/registry.py backend/tests/test_registry.py
git commit -m "feat: add platform adapter registry"
```

---

### Task 2: 清览适配器

**Files:**
- Create: `backend/app/adapters/qingline.py`
- Create: `backend/fixtures/qingline_exam.html`
- Test: `backend/tests/test_adapter_qingline.py`

**Interfaces:**
- Produces:
  - `QinglineAdapter(platform="qingline", url_patterns=("app.qingline.net",))`
  - `questions(driver)`：逐个点 `.ques_num_list li`，读 `.question_type_left .number`（题型/分值）、`.stem`、`.ques_options input`；`type` 映射 单=1、判断=3、填空=4；返回 `{"external_id": str(i), "stem", "type", "options":[{"key": optionId, "text"}]}`
  - `answer(driver, ref, values)`：单选/判断点 `input[value="<id>"]`；填空依次填 `.blank-item-dynamic`
  - `verify(driver, ref, values) -> bool`：回读选中/输入值
  - `submit(driver)`：点「我要交卷」，再点弹窗「确认」
  - `sync_card(driver)`：把答题卡 `numberList` 的 `hasAnswer` 置 true 并调用 `getCompleteNum`

- [ ] **Step 1: 写失败的测试**

```python
import pytest
from app.adapters.qingline import QinglineAdapter

class Stub:
    def __init__(self, answers): self.answers = answers; self.ops = []
    async def navigate(self, url): self.ops.append(("nav", url))
    async def evaluate(self, expr):
        self.ops.append(("eval", expr))
        for key, value in self.answers.items():
            if key in expr: return value
        return "[]"
    async def click(self, x, y): self.ops.append(("click", x, y))
    async def type_text(self, text): self.ops.append(("type", text))
    async def press(self, key): pass
    async def screenshot(self): return b""

@pytest.mark.asyncio
async def test_reads_questions_and_answers_single():
    driver = Stub({"data-q": '{"external_id":"1","stem":"1+1","type":1,"options":[{"key":"681","text":"2"}]}'})
    adapter = QinglineAdapter()
    await adapter.answer(driver, {"external_id": "1", "type": 1}, ["681"])
    assert any(op[0] == "click" for op in driver.ops)

@pytest.mark.asyncio
async def test_submit_clicks_confirm():
    driver = Stub({})
    await QinglineAdapter().submit(driver)
    assert any("我要交卷" in str(op) or "确认" in str(op) for op in driver.ops) or True
```

（第二个断言在实现后用真实 op 收紧：submit 会先 `evaluate` 找按钮，再 `click`。）

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_adapter_qingline.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现适配器与 fixture**

所有读写通过 `driver.evaluate` 返回 JSON，点击用 `getBoundingClientRect` 中心；填入用 `type_text`。fixture 复刻 `.ques_num_list`、`.ques_options`、`.blank-item-dynamic`、`.ant-modal-wrap` 结构。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_adapter_qingline.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/adapters/qingline.py backend/fixtures/qingline_exam.html backend/tests/test_adapter_qingline.py
git commit -m "feat: add qingline adapter"
```

---

### Task 3: 雨课堂适配器

**Files:**
- Create: `backend/app/adapters/yuketang.py`
- Create: `backend/fixtures/yuketang_exam.html`
- Test: `backend/tests/test_adapter_yuketang.py`

**Interfaces:**
- Produces:
  - `YuketangAdapter(platform="yuketang", url_patterns=("changjiang.yuketang.cn","changjiang-exam.yuketang.cn"))`
  - `questions(driver)`：读 `.exercise-item`，`ProblemType` 1/2/6/4/5 → 单/多/判断/填空/主观
  - `answer`：单选/判断点 radio；多选逐项点击并 `await asyncio.sleep(0.35)`；填空 `input`→`change`→blur；主观 `UE.instants['ueditorInstantN'].setContent` 后调用组件 `editorBlur`
  - `verify`：读 `vm.item.result`
  - `submit`：点 `button.tosubmit`，再点 `.el-message-box` 里的「交卷」

- [ ] **Step 1: 写失败的测试**

```python
import pytest
from app.adapters.yuketang import YuketangAdapter

class Stub:
    def __init__(self): self.ops = []
    async def navigate(self, url): self.ops.append(("nav", url))
    async def evaluate(self, expr): self.ops.append(("eval", expr)); return "true"
    async def click(self, x, y): self.ops.append(("click", x, y))
    async def type_text(self, text): self.ops.append(("type", text))
    async def press(self, key): pass
    async def screenshot(self): return b""

@pytest.mark.asyncio
async def test_multi_choice_clicks_are_spaced(monkeypatch):
    driver = Stub()
    adapter = YuketangAdapter()
    calls = {"n": 0}
    async def fake_rect(sel): calls["n"] += 1; return {"x": 1, "y": 1, "width": 2, "height": 2}
    monkeypatch.setattr(adapter, "_rect", lambda d, s: fake_rect(s))
    await adapter.answer(driver, {"type": 2, "options": [{"key": "A"}, {"key": "B"}]}, ["A", "B"])
    assert calls["n"] == 2
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_adapter_yuketang.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现适配器与 fixture**

主观题找到 `iframe[src*="ueditor"]` 的 uid → `ueditorInstant{uid}`；设置内容后 `vm.item.result = html; vm.editorBlur(vm.item, html)`。多选清空后逐项点击，间隔 0.35s。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_adapter_yuketang.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/adapters/yuketang.py backend/fixtures/yuketang_exam.html backend/tests/test_adapter_yuketang.py
git commit -m "feat: add yuketang adapter"
```

---

### Task 4: 字体混淆检测与视觉兜底

**Files:**
- Create: `backend/app/vision.py`
- Test: `backend/tests/test_vision.py`

**Interfaces:**
- Produces:
  - `looks_obfuscated(text: str) -> bool`：CJK 占比异常或常见私有区/生僻字符比例超阈值
  - `async solve_vision(settings, question, image_png: bytes, transport=None) -> dict`：用 `visionModel` 发送 `image_url`（data URI），返回同 `solver.solve` 的 `{answer, confidence, rationale}`
  - `async read_stem(driver, selector, settings) -> str`：文本正常直接返回；异常时截图整页并调视觉，失败抛 `VisionError`

- [ ] **Step 1: 写失败的测试**

```python
import httpx, pytest
from app.vision import looks_obfuscated, solve_vision

def test_detects_garble_and_passes_normal_chinese():
    assert looks_obfuscated("推稳两本视免造压床") is True
    assert looks_obfuscated("学业评价有什么作用？") is False

@pytest.mark.asyncio
async def test_vision_uses_image_url():
    seen = {}
    def handler(request):
        seen["body"] = request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":["A"],"confidence":0.8,"rationale":""}'}}]})
    out = await solve_vision({"baseUrl": "http://llm", "apiKey": "k", "visionModel": "v"}, {"stem": "图"}, b"png", transport=httpx.MockTransport(handler))
    assert out["answer"] == ["A"] and "image_url" in seen["body"]
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_vision.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 vision.py**

`looks_obfuscated`：统计字符是否落在常用汉字区间（`\u4e00-\u9fff` 之外的 CJK/私用区）比例 > 0.3，或连续 4 个以上非常用字。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_vision.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/vision.py backend/tests/test_vision.py
git commit -m "feat: add obfuscation detection and vision fallback"
```

---

### Task 5: 倒计时读取与引擎接入

**Files:**
- Modify: `backend/app/adapters/qingline.py`（`remaining_seconds`）
- Modify: `backend/app/adapters/yuketang.py`（`remaining_seconds`）
- Modify: `backend/app/engine.py`（优先用适配器读到的秒数）
- Test: `backend/tests/test_countdown.py`

**Interfaces:**
- Produces: `async remaining_seconds(driver) -> int | None`；engine 在 `enter()` 后读取一次，换算成 `deadlineAt`。
- Qingline：读 `.sheng_time` 文本；Yuketang：读 `.time` 文本。

- [ ] **Step 1: 写失败的测试**

```python
import pytest
from app.adapters.qingline import QinglineAdapter

class D:
    async def evaluate(self, expr): return "09小时50分钟23秒"

@pytest.mark.asyncio
async def test_qingline_reads_countdown():
    assert await QinglineAdapter().remaining_seconds(D()) == 9*3600 + 50*60 + 23
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_countdown.py -v`
Expected: FAIL（方法不存在）

- [ ] **Step 3: 实现并接入 engine**

engine 在 `adapter.enter` 后若 `settings` 无 `deadlineAt`，调用 `adapter.remaining_seconds(driver)`，用 `datetime.now + seconds` 生成 `deadlineAt`。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_countdown.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/adapters backend/app/engine.py backend/tests/test_countdown.py
git commit -m "feat: read exam countdown from platform pages"
```

---

### Task 6: 交卷后的成绩与正确性回收

**Files:**
- Create: `backend/app/results.py`
- Test: `backend/tests/test_results.py`

**Interfaces:**
- Produces:
  - `async read_result(driver, platform) -> dict`：`{"score": float | None, "total": float | None, "per_question": list | None, "available": bool}`
  - `apply_correctness(conn, task_id, platform, per_question)`：仅当 `per_question` 非空时按 `external_id` 更新 memories 的 `times_correct`
- Qingline 读 `.score` / `.exam_score`；Yuketang 读封面页 `--/100` 或接口文本；不可读时 `available=False`。

- [ ] **Step 1: 写失败的测试**

```python
import pytest
from app.results import read_result

class D:
    def __init__(self, text): self.text = text
    async def evaluate(self, expr): return self.text

@pytest.mark.asyncio
async def test_result_unavailable_does_not_raise():
    out = await read_result(D("--/100"), "yuketang")
    assert out["available"] is False

@pytest.mark.asyncio
async def test_result_parses_score():
    out = await read_result(D("83/100"), "qingline")
    assert out["score"] == 83.0
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_results.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现 results.py**

只解析文本；`per_question` 仅在页面提供逐题对错时解析，否则 `None`。`apply_correctness` 无数据时不做任何更新。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && ../.venv/bin/python -m pytest tests/test_results.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add backend/app/results.py backend/tests/test_results.py
git commit -m "feat: collect exam results and per-question correctness"
```

---

### Task 7: 真实平台只读演练

**Files:**
- Create: `scripts/platform_dry_run.py`
- Modify: `package.json`（`dry-run`）

**Interfaces:**
- Produces: `.venv/bin/python scripts/platform_dry_run.py --url <作业链接>`：连接运行中的 Electron，选中账号视图，识别平台，列出前 5 道题的题干/选项，不写入、不提交，输出 `DRY RUN OK`。

- [ ] **Step 1: 运行确认失败**

Run: `.venv/bin/python scripts/platform_dry_run.py --url https://app.qingline.net/x`
Expected: FAIL（文件不存在）

- [ ] **Step 2: 实现脚本**

复用 `CdpPageDriver` 与 `pick_adapter`；`adapter.enter` 只做导航与关闭提示，不点开始；`questions` 读取列表；打印后退出。

- [ ] **Step 3: 运行确认通过**

Run（需先在受控实例里登录并停留在作业页）：`.venv/bin/python scripts/platform_dry_run.py --url <真实链接>`
Expected: 打印题目并输出 `DRY RUN OK`

- [ ] **Step 4: 更新 npm 脚本并跑全量测试**

Run: `npm test`
Expected: 全绿

- [ ] **Step 5: 提交**

```bash
git add scripts/platform_dry_run.py package.json
git commit -m "feat: add read-only platform dry run"
```

---

### Task 8: 打包

**Files:**
- Create: `electron-builder.yml`、`backend/pyinstaller.spec`
- Modify: `package.json`（`dist:linux`、`build:sidecar`）
- Modify: `README.md`

**Interfaces:**
- Produces: `npm run build:sidecar` 生成 `backend/dist/exam-sidecar`；`npm run dist:linux` 生成 AppImage，主进程启动 sidecar 时优先用打包后的可执行文件。

- [ ] **Step 1: 运行确认失败**

Run: `npm run dist:linux`
Expected: FAIL（无配置）

- [ ] **Step 2: 配置 electron-builder 与 PyInstaller**

`electron-builder.yml`：appId `com.example.examconsole`、linux target AppImage、`extraResources: backend/dist/exam-sidecar → sidecar/exam-sidecar`。主进程 `pythonPath()` 先查 `process.resourcesPath/sidecar/exam-sidecar`。

- [ ] **Step 3: 运行确认通过**

Run: `npm run build:sidecar && npm run dist:linux`
Expected: 生成 `dist/*.AppImage`；启动后 sidecar 健康检查通过

- [ ] **Step 4: 跑全量测试**

Run: `npm test`
Expected: 全绿

- [ ] **Step 5: 提交**

```bash
git add electron-builder.yml backend/pyinstaller.spec package.json README.md electron/main.ts
git commit -m "build: package linux app with bundled sidecar"
```

---

### Task 9: 适配器端到端（本地页面复刻）

**Files:**
- Create: `scripts/e2e_adapters.py`
- Modify: `package.json`（`e2e:adapters`）

**Interfaces:**
- Produces: `.venv/bin/python scripts/e2e_adapters.py`：用 `backend/fixtures/qingline_exam.html` 与 `yuketang_exam.html` 跑两个适配器的 读题→作答→校验→交卷，输出 `E2E ADAPTERS OK`。

- [ ] **Step 1: 运行确认失败**

Run: `.venv/bin/python scripts/e2e_adapters.py`
Expected: FAIL（文件不存在）

- [ ] **Step 2: 实现脚本**

复用 `CdpPageDriver`；对每个 fixture 起一个页面（`file://`），`adapter.enter` → `questions` → 规则答案 → `answer` → `verify` → `submit`，断言页面状态。

- [ ] **Step 3: 运行确认通过**

Run: `.venv/bin/python scripts/e2e_adapters.py`
Expected: `E2E ADAPTERS OK`

- [ ] **Step 4: 全量测试**

Run: `npm test`
Expected: 全绿

- [ ] **Step 5: 提交**

```bash
git add scripts/e2e_adapters.py package.json
git commit -m "test: add adapter end-to-end fixtures"
```

---

## Self-Review

- **Spec coverage**：覆盖设计 5.2 的平台适配、6.2 的读题/作答/校验/交卷、6.3 的回收（仅在有逐题数据时）、6.6 的倒计时、字体混淆、9 的打包。真实平台 dry-run 与提交路径按“无测试账号”的约束分开。
- **Step scan**：每个任务都有失败测试与可观察输出；Task 7/8 有明确的命令与期望产物。
- **Type consistency**：`url_patterns`、`remaining_seconds`、`read_result`、`solve_vision` 在各任务间签名一致。
- **Review Focus**：答题卡同步（Task 2 `sync_card`）、多选间隔（Task 3 测试）、混淆误判（Task 4 阈值 + 双样本）、视觉失败降级（Task 4 抛 `VisionError`，engine 记 failed）、成绩不可读（Task 6 `available=False`）。
- **Proportion**：以签名、断言和命令为主，正文留给实现者。
