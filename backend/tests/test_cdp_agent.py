import asyncio
import base64
import json

import pytest

from app.cdp import CdpSession, CdpUnavailableError


class FakeWs:
    def __init__(self):
        self.incoming = asyncio.Queue()
        self.sent = []

    async def send(self, raw):
        self.sent.append(json.loads(raw))

    def __aiter__(self):
        return self

    async def __anext__(self):
        item = await self.incoming.get()
        if item is None:
            raise StopAsyncIteration
        return item

    async def close(self):
        await self.incoming.put(None)


async def test_send_routes_response_and_queues_events():
    ws = FakeWs()
    session = CdpSession.from_socket(ws)
    ws.incoming.put_nowait(
        json.dumps({"method": "Page.javascriptDialogOpening", "params": {"message": "ok?"}})
    )
    ws.incoming.put_nowait(json.dumps({"id": 1, "result": {"result": {"value": 42}}}))
    value = await session.evaluate("6*7")
    assert value == 42
    event = await session.next_event(timeout=1)
    assert event["method"] == "Page.javascriptDialogOpening"
    await session.close()


async def test_evaluate_sends_await_promise():
    ws = FakeWs()
    session = CdpSession.from_socket(ws)
    ws.incoming.put_nowait(json.dumps({"id": 1, "result": {"result": {"value": True}}}))
    await session.evaluate("Promise.resolve(true)", await_promise=True)
    assert ws.sent[0]["params"]["awaitPromise"] is True
    await session.close()


async def test_screenshot_scales_with_clip():
    ws = FakeWs()
    session = CdpSession.from_socket(ws)
    ws.incoming.put_nowait(
        json.dumps({"id": 1, "result": {"data": base64.b64encode(b"png").decode()}})
    )
    png = await session.screenshot(scale=0.5, viewport=(1280, 720))
    assert png == b"png"
    assert ws.sent[0]["params"]["clip"] == {
        "x": 0,
        "y": 0,
        "width": 1280,
        "height": 720,
        "scale": 0.5,
    }
    await session.close()


async def test_handle_dialogs_accepts_confirm():
    ws = FakeWs()
    session = CdpSession.from_socket(ws)
    task = session.handle_dialogs()
    await asyncio.sleep(0)
    ws.incoming.put_nowait(json.dumps({"id": 1, "result": {}}))
    ws.incoming.put_nowait(
        json.dumps({"method": "Page.javascriptDialogOpening", "params": {"type": "confirm"}})
    )
    for _ in range(30):
        await asyncio.sleep(0.02)
        if any(m.get("method") == "Page.handleJavaScriptDialog" for m in ws.sent):
            break
    assert any(m.get("method") == "Page.handleJavaScriptDialog" for m in ws.sent)
    task.cancel()
    await session.close()


async def test_screenshot_clip_uses_scroll_origin():
    ws = FakeWs()
    session = CdpSession.from_socket(ws)
    ws.incoming.put_nowait(
        json.dumps({"id": 1, "result": {"data": base64.b64encode(b"png").decode()}})
    )
    await session.screenshot(scale=0.5, viewport=(1280, 720), origin=(0, 900))
    assert ws.sent[0]["params"]["clip"]["y"] == 900
    await session.close()


async def test_closed_socket_fails_pending_command():
    ws = FakeWs()
    session = CdpSession.from_socket(ws)
    task = asyncio.create_task(session.evaluate("1"))
    await asyncio.sleep(0.05)
    await ws.close()
    with pytest.raises(CdpUnavailableError):
        await asyncio.wait_for(task, 2)
    await session.close()
