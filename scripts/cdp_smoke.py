#!/usr/bin/env python3
"""End-to-end CDP smoke: optional account view, navigate fixture, trusted click, verify."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.cdp import CdpSession, list_targets  # noqa: E402

USER_DATA = Path.home() / ".config" / "exam-console"
CONSOLE_MARK = "out/renderer/index.html"


def discover_port() -> int:
    text = (USER_DATA / "DevToolsActivePort").read_text()
    return int(text.split("\n")[0])


def console_target(targets):
    return next((t for t in targets if CONSOLE_MARK in t["url"]), None)


async def wait_for(session: CdpSession, expression: str, predicate, timeout: float = 10.0):
    deadline = asyncio.get_event_loop().time() + timeout
    last = None
    while asyncio.get_event_loop().time() < deadline:
        last = await session.evaluate(expression)
        if predicate(last):
            return last
        await asyncio.sleep(0.2)
    return last


async def setup_account(base_url: str) -> None:
    targets = list_targets(base_url)
    console = console_target(targets)
    if console is None:
        raise RuntimeError("console target not found")
    session = await CdpSession.connect(console["webSocketDebuggerUrl"])
    try:
        await session.evaluate(
            "window.examConsole.addAccount({name:'smoke',platform:'qingline',url:'about:blank'})"
        )
        await asyncio.sleep(1.0)
    finally:
        await session.close()


async def run(base_url: str, url: str, setup: bool) -> int:
    if setup:
        await setup_account(base_url)

    targets = list_targets(base_url)
    pages = [t for t in targets if CONSOLE_MARK not in t["url"]]
    if not pages:
        print("SMOKE FAIL: no account page target", file=sys.stderr)
        return 1
    target = pages[0]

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
            Path("/tmp/exam-console-smoke.png").write_bytes(await session.screenshot())
        except Exception:
            pass
        return 1
    finally:
        await session.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--url", required=True)
    parser.add_argument("--setup-account", action="store_true")
    args = parser.parse_args()
    port = discover_port() if args.base_url is None else None
    base_url = args.base_url or f"http://127.0.0.1:{port}"
    raise SystemExit(asyncio.run(run(base_url, args.url, args.setup_account)))


if __name__ == "__main__":
    main()
