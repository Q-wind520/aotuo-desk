#!/usr/bin/env python3
"""Read-only dry run: open a platform page, list questions, never write or submit."""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.adapters.registry import load_adapters, pick_adapter  # noqa: E402
from app.cdp import CdpSession, list_targets  # noqa: E402
from e2e_fixture import CdpPageDriver  # noqa: E402

CONSOLE_MARK = "out/renderer/index.html"
USER_DATA = Path.home() / ".config" / "exam-console"


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--adapter", default=None, help="local verification override")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    port = int((USER_DATA / "DevToolsActivePort").read_text().split("\n")[0])
    targets = list_targets(f"http://127.0.0.1:{port}")
    if not targets:
        print("DRY RUN FAIL: no page target; start Electron first", file=sys.stderr)
        return 1
    target = next((t for t in targets if CONSOLE_MARK not in t["url"]), targets[0])

    adapters = load_adapters()
    adapter = next((a for a in adapters if a.platform == args.adapter), None) if args.adapter else pick_adapter(args.url, adapters)
    if adapter is None:
        print(f"DRY RUN FAIL: no adapter for {args.url}", file=sys.stderr)
        return 1

    session = await CdpSession.connect(target["webSocketDebuggerUrl"])
    try:
        driver = CdpPageDriver(session)
        await driver.navigate(args.url)
        await asyncio.sleep(2)
        questions = await adapter.questions(driver)
        for question in questions[: args.limit]:
            print(f"[{question.get('external_id')}] {question.get('stem', '')[:120]}")
            for option in question.get("options", [])[:6]:
                print(f"    {option.get('key')}. {option.get('text', '')[:80]}")
        print("DRY RUN OK")
        return 0
    finally:
        await session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
