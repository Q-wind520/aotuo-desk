import pytest
from app.adapters.qingline import QinglineAdapter


class Stub:
    def __init__(self, answers=None):
        self.answers = answers or {}
        self.ops = []

    async def navigate(self, url):
        self.ops.append(("nav", url))

    async def evaluate(self, expr):
        self.ops.append(("eval", expr))
        for key, value in self.answers.items():
            if key in expr:
                return value
        if "getBoundingClientRect" in expr:
            return '{"x":10,"y":20,"width":4,"height":4}'
        return ""

    async def click(self, x, y):
        self.ops.append(("click", x, y))

    async def type_text(self, text):
        self.ops.append(("type", text))

    async def press(self, key):
        self.ops.append(("press", key))

    async def screenshot(self):
        return b""


@pytest.mark.asyncio
async def test_answers_single_by_clicking_option():
    driver = Stub()
    await QinglineAdapter().answer(driver, {"external_id": "1", "type": 1}, ["681"])
    assert any(op[0] == "click" for op in driver.ops)


@pytest.mark.asyncio
async def test_submit_clicks_button_then_confirm():
    driver = Stub()
    await QinglineAdapter().submit(driver)
    clicks = [op for op in driver.ops if op[0] == "click"]
    assert len(clicks) == 2


@pytest.mark.asyncio
async def test_reads_countdown():
    class D:
        async def evaluate(self, expr):
            return "09小时50分钟23秒"

    assert await QinglineAdapter().remaining_seconds(D()) == 9 * 3600 + 50 * 60 + 23
