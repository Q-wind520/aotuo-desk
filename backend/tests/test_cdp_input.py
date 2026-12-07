import asyncio
import json
import pytest
from app.cdp import CdpSession


class FakeWS:
    def __init__(self):
        self.sent = []
        self.incoming = asyncio.Queue()

    async def send(self, msg):
        payload = json.loads(msg)
        self.sent.append(payload)
        self.incoming.put_nowait(json.dumps({"id": payload["id"], "result": {}}))

    def __aiter__(self):
        return self

    async def __anext__(self):
        item = await self.incoming.get()
        if item is None:
            raise StopAsyncIteration
        return item

    async def close(self):
        await self.incoming.put(None)


@pytest.mark.asyncio
async def test_click_uses_input_domain():
    ws = FakeWS()
    session = CdpSession.from_socket(ws)
    await session.click(10, 20)
    methods = [m["method"] for m in ws.sent]
    assert methods == ["Input.dispatchMouseEvent", "Input.dispatchMouseEvent"]
    assert ws.sent[0]["params"]["type"] == "mousePressed"
    assert ws.sent[1]["params"]["type"] == "mouseReleased"
    await session.close()


@pytest.mark.asyncio
async def test_insert_text_uses_input_insert_text():
    ws = FakeWS()
    session = CdpSession.from_socket(ws)
    await session.insert_text("你好")
    assert ws.sent[0]["method"] == "Input.insertText"
    assert ws.sent[0]["params"]["text"] == "你好"
    await session.close()


@pytest.mark.asyncio
async def test_navigate_uses_page_navigate():
    ws = FakeWS()
    session = CdpSession.from_socket(ws)
    await session.navigate("https://example.com")
    assert ws.sent[0]["method"] == "Page.navigate"
    assert ws.sent[0]["params"]["url"] == "https://example.com"
    await session.close()
