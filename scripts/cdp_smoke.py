#!/usr/bin/env python3
"""End-to-end CDP smoke test: navigate a page, click a button, verify the result."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.cdp import CdpSession, list_targets  # noqa: E402


async def wait_for(session: CdpSession, expression: str, predicate, timeout: float = 10.0):
    deadline = asyncio.get_event_loop().time() + timeout
    last = None
    while asyncio.get_event_loop().time() < deadline:
        last = await session.evaluate(expression)
        if predicate(last):
            return last
        await asyncio.sleep(0.2)
    return last


async def run(base_url: str, url: str) -> int:
    targets = list_targets(base_url)
    if not targets:
        print("SMOKE FAIL: no page targets", file=sys.stderr)
        return 1

    target = next((t for t in targets if "Exam Console" in t.get("title", "")), targets[0])
    session = await CdpSession.connect(target["webSocketDebuggerUrl"])
    try:
        await session.navigate(url)
        state = await wait_for(session, "document.readyState", lambda v: v == "complete")
        if state != "complete":
            raise RuntimeError(f"page not loaded: {state}")

        rect = await session.evaluate(
            "JSON.stringify(document.querySelector('#btn').getBoundingClientRect())"
        )
        box = json.loads(rect)
        await session.click(int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2))

        out = await wait_for(session, "document.querySelector('#out').textContent", lambda v: v == "clicked")
        if out != "clicked":
            raise RuntimeError(f"button click did not register: {out!r}")

        print("SMOKE OK")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"SMOKE FAIL: {exc}", file=sys.stderr)
        try:
            png = await session.screenshot()
            Path("/tmp/exam-console-smoke.png").write_bytes(png)
            print("screenshot: /tmp/exam-console-smoke.png", file=sys.stderr)
        except Exception:
            pass
        return 1
    finally:
        await session.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:9222")
    parser.add_argument("--url", required=True)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args.base_url, args.url)))


if __name__ == "__main__":
    main()
