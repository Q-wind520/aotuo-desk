import httpx
import pytest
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


@pytest.mark.asyncio
async def test_default_model_is_deepseek_flash():
    seen = {}

    def handler(request):
        seen["body"] = request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":["A"],"confidence":0.9,"rationale":""}'}}]})

    await solve({"baseUrl": "http://llm", "apiKey": "k"}, {"stem": "q", "type": 1, "options": []},
                transport=httpx.MockTransport(handler))
    assert "deepseek-flash" in seen["body"]
