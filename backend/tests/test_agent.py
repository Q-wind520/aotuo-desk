import json

from app import db, store
from app.agent import run_agent


class FakeDriver:
    def __init__(self):
        self.clicks = []
        self.scripts = []
        self.navigations = []
        self.values = {}
        self.shot = b"img-1"

    async def screenshot(self, scale=1.0, viewport=None, origin=(0, 0)):
        return self.shot

    async def evaluate(self, expression, await_promise=False):
        self.scripts.append((expression, await_promise))
        if "innerWidth" in expression:
            return json.dumps({"w": 1280, "h": 720, "url": "https://example.test", "title": "T"})
        if "innerText" in expression:
            return "页面内容"
        if expression == "document.readyState":
            return "complete"
        return self.values.get(expression, 1)

    async def click(self, x, y):
        self.clicks.append((x, y))

    async def type_text(self, text):
        pass

    async def press(self, key):
        pass

    async def scroll(self, dy):
        pass

    async def navigate(self, url):
        self.navigations.append(url)

    async def back(self):
        pass

    async def forward(self):
        pass


def setup(tmp_path):
    conn = db.connect(str(tmp_path / "a.db"))
    db.init_schema(conn)
    store.init_schema(conn)
    account_id = store.create_account(conn, "A", "qingline")
    task_id = store.create_task(conn, account_id, "goal", "auto", None)
    return conn, task_id


async def test_completes_after_submit(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"js","code":"return document.title"}',
            '{"action":"submit","next":{"action":"click","x":10,"y":20}}',
            '{"action":"done","submitted":true,"summary":"done"}',
        ]
    )
    driver = FakeDriver()

    async def llm(messages):
        return next(scripts)

    out = await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "完成作业", llm=llm)
    assert out["status"] == "completed"
    assert driver.clicks == [(10, 20)]
    assert store.get_task(conn, task_id)["status"] == "completed"


async def test_done_without_submit_fails(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"done","submitted":false,"summary":"没找到"}'

    out = await run_agent(conn, task_id, FakeDriver(), {"submitMode": "auto"}, "找作业", llm=llm)
    assert out["status"] == "failed"


async def test_invalid_action_three_times_fails(tmp_path):
    conn, task_id = setup(tmp_path)
    calls = {"n": 0}

    async def llm(messages):
        calls["n"] += 1
        return "not json"

    out = await run_agent(conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm)
    assert out["status"] == "failed"
    assert calls["n"] == 3


async def test_max_steps_fails(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"wait","ms":1}'

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm, max_steps=2
    )
    assert out["status"] == "failed"
    assert out["steps"] == 2


async def test_confirm_accept_executes_next(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"submit","next":{"action":"click","x":5,"y":6}}',
            '{"action":"done","submitted":true,"summary":"ok"}',
        ]
    )

    async def llm(messages):
        return next(scripts)

    approved = False

    async def approve():
        nonlocal approved
        approved = True
        assert store.get_task(conn, task_id)["status"] == "awaiting_confirm"
        return True

    driver = FakeDriver()
    out = await run_agent(
        conn, task_id, driver, {"submitMode": "confirm"}, "g", llm=llm, on_submit=approve
    )
    assert approved
    assert out["status"] == "completed"
    assert driver.clicks == [(5, 6)]


async def test_confirm_cancel_marks_cancelled(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(['{"action":"submit","next":{"action":"click","x":5,"y":6}}'])

    async def llm(messages):
        return next(scripts)

    async def deny():
        return False

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "confirm"}, "g", llm=llm, on_submit=deny
    )
    assert out["status"] == "cancelled"
    assert store.get_task(conn, task_id)["status"] == "cancelled"


async def test_no_progress_stops_after_five_steps(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"wait","ms":1}'

    driver = FakeDriver()  # screenshot always b"img-1"
    out = await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm, max_steps=20)
    assert out["status"] == "failed"
    assert "no progress" in out["summary"].lower()


async def test_paused_stops(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"wait","ms":1}'

    def stop():
        store.set_task_status(conn, task_id, "paused")
        return True

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm, should_stop=stop
    )
    assert out["status"] == "paused"


class SlowReadyDriver(FakeDriver):
    def __init__(self):
        super().__init__()
        self.ready = ["loading", "loading", "complete"]
        self.ready_polls = 0

    async def evaluate(self, expression, await_promise=False):
        if expression == "document.readyState":
            self.ready_polls += 1
            return self.ready.pop(0) if self.ready else "complete"
        return await super().evaluate(expression, await_promise)


async def test_settle_waits_for_ready_state(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"click","x":1,"y":1}',
            '{"action":"done","submitted":false,"summary":"x"}',
        ]
    )

    async def llm(messages):
        return next(scripts)

    driver = SlowReadyDriver()
    await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm, max_steps=3)
    assert driver.ready_polls >= 3


async def test_pause_during_model_call_does_not_execute(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        store.set_task_status(conn, task_id, "paused")
        return '{"action":"click","x":1,"y":1}'

    def stop():
        return store.get_task(conn, task_id)["status"] == "paused"

    driver = FakeDriver()
    out = await run_agent(
        conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm,
        should_stop=stop, max_steps=3,
    )
    assert out["status"] == "paused"
    assert driver.clicks == []


async def test_abort_status_preserved(tmp_path):
    conn, task_id = setup(tmp_path)
    called = {"llm": 0}

    async def llm(messages):
        called["llm"] += 1
        return '{"action":"click","x":1,"y":1}'

    def stop():
        store.set_task_status(conn, task_id, "failed", "aborted")
        return True

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm, should_stop=stop
    )
    assert out["status"] == "failed"
    assert called["llm"] == 0
    assert store.get_task(conn, task_id)["status"] == "failed"


async def test_confirm_returns_to_running(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"submit","next":{"action":"click","x":5,"y":6}}',
            '{"action":"done","submitted":true,"summary":"ok"}',
        ]
    )
    seen = {"calls": 0}

    async def llm(messages):
        seen["calls"] += 1
        if seen["calls"] == 2:
            assert store.get_task(conn, task_id)["status"] == "running"
        return next(scripts)

    async def approve():
        return True

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "confirm"}, "g", llm=llm, on_submit=approve
    )
    assert out["status"] == "completed"


async def test_hybrid_requires_confirmation(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"submit","next":{"action":"click","x":5,"y":6}}',
            '{"action":"done","submitted":true,"summary":"ok"}',
        ]
    )
    approved = {"value": False}

    async def llm(messages):
        return next(scripts)

    async def approve():
        approved["value"] = True
        return True

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "hybrid"}, "g", llm=llm, on_submit=approve
    )
    assert approved["value"] is True
    assert out["status"] == "completed"


async def test_settle_after_submit_next(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"submit","next":{"action":"click","x":5,"y":6}}',
            '{"action":"done","submitted":true,"summary":"ok"}',
        ]
    )

    async def llm(messages):
        return next(scripts)

    driver = SlowReadyDriver()
    await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm, max_steps=4)
    assert driver.ready_polls >= 3


class FlakyReadyDriver(FakeDriver):
    def __init__(self):
        super().__init__()
        self.failed = False
        self.polls = 0

    async def evaluate(self, expression, await_promise=False):
        if expression == "document.readyState":
            self.polls += 1
            if not self.failed:
                self.failed = True
                raise RuntimeError("Execution context was destroyed")
            return "complete"
        return await super().evaluate(expression, await_promise)


async def test_transient_ready_state_error_is_retried(tmp_path):
    conn, task_id = setup(tmp_path)
    scripts = iter(
        [
            '{"action":"click","x":1,"y":1}',
            '{"action":"done","submitted":false,"summary":"x"}',
        ]
    )

    async def llm(messages):
        return next(scripts)

    driver = FlakyReadyDriver()
    out = await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm, max_steps=3)
    assert driver.polls >= 2
    assert out["status"] == "failed"  # done submitted=false, but not an exception


async def test_no_progress_with_different_clicks(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"click","x":1,"y":5}'

    driver = FakeDriver()
    out = await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm, max_steps=10)
    assert out["status"] == "failed"
    assert "no progress" in out["summary"].lower()


async def test_resume_accepts_prior_submit(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"done","submitted":true,"summary":"ok"}'

    out = await run_agent(
        conn,
        task_id,
        FakeDriver(),
        {"submitMode": "auto"},
        "g",
        llm=llm,
        initial_history=[{"step": 1, "thought": "", "action": "submit", "result": "clicked"}],
        initial_submitted=True,
    )
    assert out["status"] == "completed"


class FailingDriver(FakeDriver):
    def __init__(self):
        super().__init__()
        self.failed = False

    async def evaluate(self, expression, await_promise=False):
        if "innerText" in expression:
            raise RuntimeError("boom")
        return await super().evaluate(expression, await_promise)


async def test_failure_saves_screenshot(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"done","submitted":false,"summary":"x"}'

    out = await run_agent(
        conn,
        task_id,
        FailingDriver(),
        {"submitMode": "auto"},
        "g",
        llm=llm,
        max_steps=2,
        shot_dir=tmp_path,
    )
    assert out["status"] == "failed"
    assert (tmp_path / f"task-{task_id}.png").exists()


async def test_page_unchanged_is_logged(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"wait","ms":1}'

    await run_agent(conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm, max_steps=3)
    details = " ".join(line["detail"] for line in store.list_logs(conn, task_id))
    assert "page unchanged" in details


class ScaleDriver(FakeDriver):
    def __init__(self):
        super().__init__()
        self.scale = None
        self.origin = None

    async def evaluate(self, expression, await_promise=False):
        if "innerWidth" in expression:
            return json.dumps(
                {"w": 1280, "h": 720, "dpr": 2, "sx": 0, "sy": 0,
                 "url": "https://example.test", "title": "T"}
            )
        return await super().evaluate(expression, await_promise)

    async def screenshot(self, scale=1.0, viewport=None, origin=(0, 0)):
        self.scale = scale
        self.origin = origin
        return self.shot


async def test_screenshot_scale_accounts_for_device_pixel_ratio(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"done","submitted":false,"summary":"x"}'

    driver = ScaleDriver()
    await run_agent(conn, task_id, driver, {"submitMode": "auto"}, "g", llm=llm, max_steps=1)
    assert driver.scale == 0.5
