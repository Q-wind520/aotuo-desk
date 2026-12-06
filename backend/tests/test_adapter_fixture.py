import json
import pytest
from app.adapters.fixture import FixtureAdapter


class StubDriver:
    def __init__(self):
        self.ops = []

    async def navigate(self, url):
        self.ops.append(("nav", url))

    async def evaluate(self, expr):
        self.ops.append(("eval", expr))
        if "getBoundingClientRect" in expr:
            return json.dumps({"x": 10, "y": 20, "width": 5, "height": 5})
        if "data-q" in expr:
            return json.dumps([{"external_id": "q1", "stem": "1+1", "type": 1,
                                "options": [{"key": "A", "text": "2"}]}])
        return "saved"

    async def click(self, x, y):
        self.ops.append(("click", x, y))

    async def type_text(self, text):
        self.ops.append(("type", text))

    async def press(self, key):
        self.ops.append(("press", key))

    async def screenshot(self):
        return b""


@pytest.mark.asyncio
async def test_fixture_adapter_reads_and_answers():
    driver = StubDriver()
    adapter = FixtureAdapter()
    await adapter.enter(driver)
    assert any(op[0] == "nav" for op in driver.ops)
    await adapter.answer(driver, {"external_id": "q1", "type": 1}, ["B"])
    assert any(op[0] in ("click", "type") for op in driver.ops)
    assert await adapter.verify(driver, {"external_id": "q1"}, ["B"]) is True
