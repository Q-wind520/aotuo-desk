#!/usr/bin/env python3
"""Real-model smoke: drive the running app's account view through the agent loop."""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import db, secrets, store  # noqa: E402
from app.agent import run_agent  # noqa: E402
from app.cdp import CdpSession, list_targets  # noqa: E402
from app.driver import CdpPageDriver  # noqa: E402

USER_DATA = Path.home() / ".config" / "exam-console"
CONSOLE_MARK = "out/renderer/index.html"
FIXTURE = (ROOT / "scripts" / "agent_fixture.html").as_uri()


def is_app_surface(url: str) -> bool:
    return (
        CONSOLE_MARK in url
        or url.startswith("http://localhost")
        or url.startswith("http://127.0.0.1")
    )


def discover_port() -> int:
    return int((USER_DATA / "DevToolsActivePort").read_text().split("\n")[0])


async def wait_ready(session: CdpSession, timeout: float = 20.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if await session.evaluate("document.readyState") == "complete":
            return
        await asyncio.sleep(0.2)
    raise RuntimeError("page did not become ready")


async def main() -> int:
    port = discover_port()
    targets = list_targets(f"http://127.0.0.1:{port}")
    page = next((t for t in targets if not is_app_surface(t["url"])), None)
    if page is None:
        print("SMOKE FAIL: open an account page first", file=sys.stderr)
        return 1

    original = page["url"]
    session = await CdpSession.connect(page["webSocketDebuggerUrl"])
    driver = CdpPageDriver(session)
    try:
        await session.navigate(FIXTURE)
        await wait_ready(session)

        workdir = Path(tempfile.mkdtemp(prefix="agent-smoke-"))
        conn = db.connect(str(workdir / "smoke.db"))
        db.init_schema(conn)
        store.init_schema(conn)
        account_id = store.create_account(conn, "smoke", "qingline")
        task_id = store.create_task(conn, account_id, "点击确认领取", "auto", None)

        real = db.connect(str(USER_DATA / "exam.db"))
        saved = dict(db.get_setting(real, "app_settings", {}) or {})
        settings = {
            **saved,
            "apiKey": secrets.get_api_key() or saved.get("apiKey", ""),
            "submitMode": "auto",
            "maxAgentSteps": 20,
        }

        goal = (
            "这是一次点击测试：用 submit 动作提交，next 放点击文字为「确认领取」按钮的 js"
            "（例如 document.getElementById('target').click()）。"
            "页面显示点击成功后返回 done，submitted=true。"
        )
        out = await run_agent(conn, task_id, driver, settings, goal, max_steps=20)
        text = str(await driver.evaluate("document.body.innerText") or "")
        ok = out.get("status") == "completed" and "点击成功" in text
        print(f"RESULT {out.get('status')} steps={out.get('steps')} summary={out.get('summary')}")
        if not ok:
            print(f"SMOKE FAIL: page text={text[:200]!r}", file=sys.stderr)
            return 1
        print("SMOKE OK")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"SMOKE FAIL: {exc}", file=sys.stderr)
        return 1
    finally:
        try:
            if original:
                await session.navigate(original)
                await asyncio.sleep(1)
        except Exception:  # noqa: BLE001
            pass
        await session.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
