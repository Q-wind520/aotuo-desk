import json
import pytest
from app.adapters.yuketang import YuketangAdapter


class Stub:
    def __init__(self, questions=None):
        self.ops = []
        self.questions = questions or []

    async def evaluate(self, expr):
        self.ops.append(("eval", expr))
        if "getBoundingClientRect" in expr:
            return json.dumps({"x": 1, "y": 1, "width": 2, "height": 2})
        if "exercise-item')].map" in expr:
            return json.dumps(self.questions)
        return "ok"

    async def click(self, x, y): self.ops.append(("click", x, y))
    async def type_text(self, text): self.ops.append(("type", text))
    async def press(self, key): self.ops.append(("press", key))
    async def navigate(self, url): self.ops.append(("nav", url))
    async def screenshot(self): return b""


@pytest.mark.asyncio
async def test_single_choice_uses_cdp_click():
    driver = Stub()
    await YuketangAdapter().answer(driver, {"type": 1, "external_id": "q1"}, ["A"])
    assert len([op for op in driver.ops if op[0] == "click"]) == 1


@pytest.mark.asyncio
async def test_questions_parse_problem_items():
    payload = [{"external_id": "q1", "stem": "1+1", "type": 1, "options": [{"key": "A", "text": "2"}]}]
    driver = Stub(questions=payload)
    assert await YuketangAdapter().questions(driver) == payload
