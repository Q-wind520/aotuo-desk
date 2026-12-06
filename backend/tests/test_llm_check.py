import httpx
import pytest
from app.llm_check import check_api


@pytest.mark.asyncio
async def test_models_ok():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"data": []}))
    assert await check_api("http://llm", "k", transport=transport) == {"ok": True}


@pytest.mark.asyncio
async def test_falls_back_to_chat_completion():
    def handler(request):
        if request.url.path == "/models":
            return httpx.Response(404)
        return httpx.Response(200, json={"choices": []})

    transport = httpx.MockTransport(handler)
    assert await check_api("http://llm", "k", transport=transport) == {"ok": True}


@pytest.mark.asyncio
async def test_reports_http_error_and_missing_key():
    transport = httpx.MockTransport(lambda request: httpx.Response(401))
    out = await check_api("http://llm", "k", transport=transport)
    assert out["ok"] is False and "401" in out["error"]
    assert (await check_api("http://llm", ""))["ok"] is False
