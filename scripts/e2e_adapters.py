#!/usr/bin/env python3
"""Run both platform adapters against their local fixture pages through CDP."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.adapters.qingline import QinglineAdapter  # noqa: E402
from app.adapters.yuketang import YuketangAdapter  # noqa: E402
from app.cdp import CdpSession, list_targets  # noqa: E402
from e2e_fixture import CdpPageDriver  # noqa: E402

CONSOLE_MARK = "out/renderer/index.html"
USER_DATA = Path.home() / ".config" / "exam-console"


async def exercise(driver, adapter, url: str, answers: dict[str, list[str]], check: str) -> None:
    await driver.navigate(url)
    await asyncio.sleep(1.5)
    questions = await adapter.questions(driver)
    if not questions:
        raise RuntimeError(f"no questions from {adapter.platform}")
    for question in questions:
        values = answers.get(question["external_id"]) or answers.get(question["stem"])
        if not values:
            continue
        await adapter.answer(driver, question, values)
        if not await adapter.verify(driver, question, values):
            raise RuntimeError(f"{adapter.platform}: verify failed for {question['external_id']}")
    await adapter.submit(driver)
    await asyncio.sleep(0.6)
    status = await driver.evaluate(check)
    if "submitted" not in str(status):
        raise RuntimeError(f"{adapter.platform}: not submitted ({status})")


async def main() -> int:
    port = int((USER_DATA / "DevToolsActivePort").read_text().split("\n")[0])
    targets = list_targets(f"http://127.0.0.1:{port}")
    target = next((t for t in targets if CONSOLE_MARK not in t["url"]), targets[0])

    session = await CdpSession.connect(target["webSocketDebuggerUrl"])
    try:
        driver = CdpPageDriver(session)
        await exercise(
            driver,
            QinglineAdapter(),
            (ROOT / "backend" / "fixtures" / "qingline_exam.html").as_uri(),
            {"1": ["681"], "2": ["北京"]},
            "document.querySelector('#result').textContent",
        )
        await exercise(
            driver,
            YuketangAdapter(),
            (ROOT / "backend" / "fixtures" / "yuketang_exam.html").as_uri(),
            {"q1": ["A"], "q2": ["A", "B"]},
            "document.querySelector('#status').textContent",
        )
        print("E2E ADAPTERS OK")
        return 0
    finally:
        await session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
