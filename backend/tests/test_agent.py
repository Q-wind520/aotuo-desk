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

    async def screenshot(self, scale=1.0, viewport=None):
        return self.shot

    async def evaluate(self, expression, await_promise=False):
        self.scripts.append((expression, await_promise))
        if "innerWidth" in expression:
            return json.dumps({"w": 1280, "h": 720, "url": "https://example.test", "title": "T"})
        if "innerText" in expression:
            return "页面内容"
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


async def test_invalid_action_twice_fails(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return "not json"

    out = await run_agent(conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm)
    assert out["status"] == "failed"


async def test_max_steps_fails(tmp_path):
    conn, task_id = setup(tmp_path)

    async def llm(messages):
        return '{"action":"wait","ms":1}'

    out = await run_agent(
        conn, task_id, FakeDriver(), {"submitMode": "auto"}, "g", llm=llm, max_steps=2
    )
    assert out["status"] == "failed"
    assert out["steps"] == 2
