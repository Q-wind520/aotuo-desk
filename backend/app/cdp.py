from __future__ import annotations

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

    @classmethod
    def from_socket(cls, ws) -> "CdpSession":
        return cls(ws)

    @classmethod
    async def connect(cls, ws_url: str) -> "CdpSession":
        import websockets

        ws = await websockets.connect(ws_url, max_size=None)
        return cls(ws)

    async def _send(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        message_id = self._next_id
        await self._ws.send(json.dumps({"id": message_id, "method": method, "params": params or {}}))
        while True:
            raw = await self._ws.recv()
            payload = json.loads(raw)
            if payload.get("id") != message_id:
                continue
            if "error" in payload:
                raise RuntimeError(f"{method}: {payload['error']}")
            return payload.get("result", {})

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

    async def evaluate(self, expression: str):
        result = await self._send(
            "Runtime.evaluate", {"expression": expression, "returnByValue": True}
        )
        return result.get("result", {}).get("value")

    async def screenshot(self) -> bytes:
        import base64

        result = await self._send("Page.captureScreenshot", {"format": "png"})
        return base64.b64decode(result["data"])

    async def close(self) -> None:
        await self._ws.close()
