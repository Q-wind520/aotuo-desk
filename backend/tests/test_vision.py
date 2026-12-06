import httpx
import pytest
from app.vision import looks_obfuscated, page_uses_custom_font, solve_vision


def test_detects_private_use_glyphs():
    assert looks_obfuscated("\ue000\ue001\ue002") is True
    assert looks_obfuscated("学业评价有什么作用？") is False


@pytest.mark.asyncio
async def test_custom_font_is_flagged():
    class D:
        async def evaluate(self, expr):
            return '"SecretFont", sans-serif'

    assert await page_uses_custom_font(D(), ".stem") is True


@pytest.mark.asyncio
async def test_common_cjk_font_is_not_flagged():
    class D:
        async def evaluate(self, expr):
            return '"Noto Sans CJK SC", sans-serif'

    assert await page_uses_custom_font(D(), ".stem") is False


@pytest.mark.asyncio
async def test_vision_sends_image_url():
    seen = {}

    def handler(request):
        seen["body"] = request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":["A"],"confidence":0.8,"rationale":""}'}}]})

    out = await solve_vision(
        {"baseUrl": "http://llm", "apiKey": "k", "visionModel": "v"},
        {"stem": "图"},
        b"png",
        transport=httpx.MockTransport(handler),
    )
    assert out["answer"] == ["A"]
    assert "image_url" in seen["body"]
    assert '"v"' in seen["body"]
