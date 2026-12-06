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
async def test_multi_choice_clicks_each_option(monkeypatch):
    driver = Stub()
    adapter = YuketangAdapter()
    calls = {"n": 0}

    async def fake_rect(driver, expr):
        calls["n"] += 1
        return {"x": 1, "y": 1, "width": 2, "height": 2}

    monkeypatch.setattr(adapter, "_rect", fake_rect)
    await adapter.answer(driver, {"type": 2}, ["A", "B"])
    assert calls["n"] == 2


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
