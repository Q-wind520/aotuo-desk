import json
import pytest
from app.adapters.yuketang import YuketangAdapter


class Stub:
    def __init__(self):
        self.ops = []

    async def evaluate(self, expr):
        self.ops.append(("eval", expr))
        if "getBoundingClientRect" in expr:
            return json.dumps({"x": 1, "y": 1, "width": 2, "height": 2})
        if "checked" in expr and "JSON.stringify" in expr:
            return "[]"
        return "ok"

    async def click(self, x, y): self.ops.append(("click", x, y))
    async def type_text(self, text): self.ops.append(("type", text))
    async def press(self, key): self.ops.append(("press", key))
    async def navigate(self, url): pass
    async def screenshot(self): return b""


@pytest.mark.asyncio
async def test_multi_uses_cdp_clicks_and_no_synthetic_click():
    driver = Stub()
    adapter = YuketangAdapter()
    await adapter.answer(driver, {"type": 2, "external_id": "q2"}, ["A", "B"])
    clicks = [op for op in driver.ops if op[0] == "click"]
    assert len(clicks) == 2
    evals = [op[1] for op in driver.ops if op[0] == "eval"]
    assert not any(".click()" in expr for expr in evals)


@pytest.mark.asyncio
async def test_fill_clicks_then_types():
    driver = Stub()
    adapter = YuketangAdapter()
    await adapter.answer(driver, {"type": 4, "external_id": "q3"}, ["北京"])
    assert any(op[0] == "click" for op in driver.ops)
    assert ("type", "北京") in driver.ops
    evals = [op[1] for op in driver.ops if op[0] == "eval"]
    assert not any(".value =" in expr for expr in evals)


@pytest.mark.asyncio
async def test_verify_compares_selected_keys():
    class V:
        async def evaluate(self, expr):
            return json.dumps({"checked": ["A", "B"], "blanks": [], "result": None})

    assert await YuketangAdapter().verify(V(), {"type": 2, "external_id": "q2"}, ["A", "B"]) is True
