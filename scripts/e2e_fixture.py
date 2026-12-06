#!/usr/bin/env python3
"""Run the full engine against the local fixture exam page through CDP."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import db, store  # noqa: E402
from app.adapters.fixture import FixtureAdapter  # noqa: E402
from app.cdp import CdpSession, list_targets  # noqa: E402
from app.engine import run_task  # noqa: E402

CONSOLE_MARK = "out/renderer/index.html"
USER_DATA = Path.home() / ".config" / "exam-console"


class CdpPageDriver:
    def __init__(self, session: CdpSession) -> None:
        self.session = session

    async def navigate(self, url: str) -> None:
        await self.session.navigate(url)

    async def evaluate(self, expression: str):
        return await self.session.evaluate(expression)

    async def click(self, x: int, y: int) -> None:
        await self.session.click(x, y)

    async def type_text(self, text: str) -> None:
        await self.session.insert_text(text)

    async def press(self, key: str) -> None:
        await self.session.press(key)

    async def screenshot(self) -> bytes:
        return await self.session.screenshot()


async def rule_solver(question: dict, settings: dict) -> dict:
    if "1 + 1" in question.get("stem", ""):
        return {"answer": ["A"], "confidence": 0.99, "rationale": "fixture"}
    return {"answer": ["北京"], "confidence": 0.99, "rationale": "fixture"}


async def main() -> int:
    port = int((USER_DATA / "DevToolsActivePort").read_text().split("\n")[0])
    targets = list_targets(f"http://127.0.0.1:{port}")
    if not targets:
        print("E2E FAIL: no page target; start Electron first", file=sys.stderr)
        return 1
    target = next((t for t in targets if CONSOLE_MARK not in t["url"]), targets[0])

    session = await CdpSession.connect(target["webSocketDebuggerUrl"])
    try:
        driver = CdpPageDriver(session)
        with tempfile.TemporaryDirectory() as tmp:
            conn = db.connect(str(Path(tmp) / "e2e.db"))
            store.init_schema(conn)
            account_id = store.create_account(conn, "fixture", "fixture")
            task_id = store.create_task(conn, account_id, "fixture", "auto", None)
            adapter = FixtureAdapter(url=(ROOT / "scripts" / "fixture_exam.html").as_uri())
            out = await run_task(
                conn, task_id,
                adapter=adapter, driver=driver, solve_fn=rule_solver,
                settings={"submitMode": "auto", "dryRun": False, "confidenceThreshold": 0.6},
                should_stop=lambda: False, confirm=lambda: True,
            )
            status = await driver.evaluate("document.querySelector('#status').textContent")
            if not out["submitted"] or status != "submitted":
                print(f"E2E FAIL: out={out} status={status!r}", file=sys.stderr)
                return 1
            print("E2E FIXTURE OK")
            return 0
    finally:
        await session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
