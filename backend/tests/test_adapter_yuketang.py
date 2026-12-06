import pytest
from app.adapters.yuketang import YuketangAdapter


class Stub:
    def __init__(self):
        self.ops = []

    async def navigate(self, url): self.ops.append(("nav", url))
    async def evaluate(self, expr): self.ops.append(("eval", expr)); return "true"
    async def click(self, x, y): self.ops.append(("click", x, y))
    async def type_text(self, text): self.ops.append(("type", text))
    async def press(self, key): self.ops.append(("press", key))
    async def screenshot(self): return b""


@pytest.mark.asyncio
async def test_multi_choice_clears_and_clicks_each_option():
    driver = Stub()
    adapter = YuketangAdapter()
    await adapter.answer(driver, {"type": 2, "external_id": "q2"}, ["A", "B"])
    checkbox_calls = [op[1] for op in driver.ops if op[0] == "eval" and "checkbox" in op[1]]
    assert len(checkbox_calls) == 3
    assert any('"A"' in expr for expr in checkbox_calls)
    assert any('"B"' in expr for expr in checkbox_calls)


@pytest.mark.asyncio
async def test_fill_dispatches_events(monkeypatch):
    driver = Stub()
    adapter = YuketangAdapter()
    seen = {}

    async def fake_eval(expr):
        seen["expr"] = expr
        return "true"

    monkeypatch.setattr(driver, "evaluate", fake_eval)
    await adapter.answer(driver, {"type": 4}, ["北京"])
    assert "dispatchEvent" in seen["expr"]
