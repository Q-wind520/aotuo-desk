from __future__ import annotations

import asyncio
import base64
import json

import httpx

CDP_PORT = 9222


class CdpUnavailableError(RuntimeError):
    pass


def list_targets(
    base_url: str = f"http://127.0.0.1:{CDP_PORT}",
    transport: httpx.BaseTransport | None = None,
) -> list[dict]:
    try:
        with httpx.Client(transport=transport, timeout=5.0) as client:
            response = client.get(f"{base_url}/json/list")
            response.raise_for_status()
            data = response.json()
    except Exception as exc:  # noqa: BLE001 - surface as a domain error
        raise CdpUnavailableError(str(exc)) from exc

    targets = []
    for target in data:
        if target.get("type") != "page":
            continue
        targets.append(
            {
                "id": target["id"],
                "url": target.get("url", ""),
                "title": target.get("title", ""),
                "webSocketDebuggerUrl": target["webSocketDebuggerUrl"],
            }
        )
    return targets


class CdpSession:
    def __init__(self, ws):
        self._ws = ws
        self._next_id = 0
        self._pending: dict[int, asyncio.Future] = {}
        self._events: asyncio.Queue[dict] = asyncio.Queue()
        self._reader = asyncio.create_task(self._read_loop())
        self._dialogs: asyncio.Task | None = None
        self._closed = False

    @classmethod
    def from_socket(cls, ws) -> "CdpSession":
        return cls(ws)

    @classmethod
    async def connect(cls, ws_url: str) -> "CdpSession":
        import websockets

        ws = await websockets.connect(ws_url, max_size=None)
        return cls(ws)

    async def _read_loop(self) -> None:
        try:
            async for raw in self._ws:
                if raw is None:
                    break
                payload = json.loads(raw)
                if "id" in payload:
                    future = self._pending.pop(payload["id"], None)
                    if future is not None and not future.done():
                        future.set_result(payload)
                elif "method" in payload:
                    await self._events.put(payload)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - a closed socket ends the loop
            pass
        finally:
            self._closed = True
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(CdpUnavailableError("cdp connection closed"))
            self._pending.clear()

    async def _send(self, method: str, params: dict | None = None) -> dict:
        if self._closed:
            raise CdpUnavailableError("cdp connection closed")
        self._next_id += 1
        message_id = self._next_id
        future = asyncio.get_running_loop().create_future()
        self._pending[message_id] = future
        await self._ws.send(
            json.dumps({"id": message_id, "method": method, "params": params or {}})
        )
        try:
            payload = await asyncio.wait_for(future, timeout=30)
        except asyncio.TimeoutError as exc:
            self._pending.pop(message_id, None)
            raise CdpUnavailableError(f"{method}: timed out") from exc
        if "error" in payload:
            raise RuntimeError(f"{method}: {payload['error']}")
        return payload.get("result", {})

    async def next_event(self, timeout: float | None = None) -> dict:
        if timeout is None:
            return await self._events.get()
        return await asyncio.wait_for(self._events.get(), timeout)

    def handle_dialogs(self) -> asyncio.Task:
        async def run() -> None:
            try:
                await self._send("Page.enable")
                while True:
                    event = await self._events.get()
                    if event.get("method") == "Page.javascriptDialogOpening":
                        try:
                            await self._send("Page.handleJavaScriptDialog", {"accept": True})
                        except Exception:  # noqa: BLE001 - dialog may already be gone
                            pass
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass

        self._dialogs = asyncio.create_task(run())
        return self._dialogs

    async def navigate(self, url: str) -> None:
        await self._send("Page.navigate", {"url": url})

    async def click(self, x: int, y: int) -> None:
        base = {"x": x, "y": y, "button": "left", "clickCount": 1}
        await self._send("Input.dispatchMouseEvent", {**base, "type": "mousePressed"})
        await self._send("Input.dispatchMouseEvent", {**base, "type": "mouseReleased"})

    async def insert_text(self, text: str) -> None:
        await self._send("Input.insertText", {"text": text})

    async def press(self, key: str) -> None:
        await self._send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key})
        await self._send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key})

    async def evaluate(self, expression: str, await_promise: bool = False):
        params = {"expression": expression, "returnByValue": True}
        if await_promise:
            params["awaitPromise"] = True
        result = await self._send("Runtime.evaluate", params)
        return result.get("result", {}).get("value")

    async def scroll(self, dy: int) -> None:
        await self.evaluate(f"window.scrollBy(0, {int(dy)})")

    async def history(self, direction: str) -> None:
        data = await self._send("Page.getNavigationHistory")
        entries = data.get("entries", [])
        current = int(data.get("currentIndex", 0))
        target = current - 1 if direction == "back" else current + 1
        if 0 <= target < len(entries):
            await self._send("Page.navigateToHistoryEntry", {"entryId": entries[target]["id"]})

    async def screenshot(
        self,
        scale: float = 1.0,
        viewport: tuple[int, int] | None = None,
        origin: tuple[int, int] = (0, 0),
    ) -> bytes:
        params: dict = {"format": "png"}
        if scale < 1 and viewport is not None:
            width, height = viewport
            params["clip"] = {
                "x": int(origin[0]),
                "y": int(origin[1]),
                "width": width,
                "height": height,
                "scale": scale,
            }
        result = await self._send("Page.captureScreenshot", params)
        return base64.b64decode(result["data"])

    async def close(self) -> None:
        self._closed = True
        if self._dialogs is not None:
            self._dialogs.cancel()
        self._reader.cancel()
        try:
            await self._reader
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass
        await self._ws.close()
