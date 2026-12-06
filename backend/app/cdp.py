from __future__ import annotations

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
