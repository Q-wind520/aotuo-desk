import asyncio
import os

from . import db as database
from . import secrets, store
from .adapters.registry import load_adapters, pick_adapter
from .cdp import CdpSession
from .driver import CdpPageDriver
from .engine import run_task
from .results import apply_correctness, read_result
from .solver import solve

CONFIRM_TIMEOUT = 3600


def build_settings(conn, task: dict) -> dict:
    saved = dict(database.get_setting(conn, "app_settings", {}) or {})
    return {
        **saved,
        "apiKey": secrets.get_api_key() or saved.get("apiKey", ""),
        "submitMode": task.get("mode", "confirm"),
        "dryRun": bool(saved.get("dryRun", False)),
        "confidenceThreshold": float(saved.get("confidenceThreshold", 0.6)),
    }


def answered_ids(conn, task_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT external_id FROM questions WHERE task_id = ? AND source != 'failed'",
        (task_id,),
    ).fetchall()
    return [str(row[0]) for row in rows if row[0]]


class Runner:
    def __init__(self, conn, task_id: int, target_ws_url: str) -> None:
        self.conn = conn
        self.task_id = task_id
        self.target_ws_url = target_ws_url

    def _status(self) -> str:
        task = store.get_task(self.conn, self.task_id)
        return (task or {}).get("status", "")

    async def _wait_for_confirm(self) -> bool:
        loop = asyncio.get_event_loop()
        deadline = loop.time() + CONFIRM_TIMEOUT
        store.add_log(self.conn, self.task_id, "confirm", "info", "waiting for user confirmation")
        while loop.time() < deadline:
            status = self._status()
            if status == "confirmed":
                return True
            if status == "cancelled":
                return False
            await asyncio.sleep(1)
        return False

    async def run(self) -> None:
        task = store.get_task(self.conn, self.task_id)
        if task is None:
            return
        override = os.environ.get("EXAM_CONSOLE_ADAPTER")
        if override:
            adapter = next((a for a in load_adapters() if a.platform == override), None)
        else:
            adapter = pick_adapter(task["url"], load_adapters())
        if adapter is None:
            store.set_task_status(self.conn, self.task_id, "failed", "no adapter for url")
            store.add_log(self.conn, self.task_id, "error", "error", "no adapter for url")
            return

        session = await CdpSession.connect(self.target_ws_url)
        driver = CdpPageDriver(session)
        try:
            out = await run_task(
                self.conn,
                self.task_id,
                adapter=adapter,
                driver=driver,
                solve_fn=lambda question, settings: solve(settings, question),
                settings=build_settings(self.conn, task),
                should_stop=lambda: self._status() == "paused",
                confirm=lambda: False,
            )
            if out.get("status") == "awaiting_confirm":
                verified = answered_ids(self.conn, self.task_id)
                if not verified:
                    store.set_task_status(
                        self.conn, self.task_id, "failed",
                        "没有识别到可作答的题目：可能未登录，或链接不是作业页",
                    )
                    store.add_log(
                        self.conn, self.task_id, "error", "error",
                        "没有识别到可作答的题目：可能未登录，或链接不是作业页",
                    )
                    return
                if await self._wait_for_confirm():
                    if hasattr(adapter, "sync_card"):
                        await adapter.sync_card(driver, verified)
                    await adapter.submit(driver)
                    store.set_task_status(self.conn, self.task_id, "completed")
                    store.add_log(self.conn, self.task_id, "submit", "info", "confirmed submit")
                    try:
                        result = await read_result(driver, adapter.platform)
                        store.add_log(self.conn, self.task_id, "result", "info", str(result))
                        if result.get("per_question"):
                            apply_correctness(self.conn, self.task_id, adapter.platform, result["per_question"])
                    except Exception as exc:  # noqa: BLE001
                        store.add_log(self.conn, self.task_id, "result", "warning", str(exc))
            store.add_log(self.conn, self.task_id, "done", "info", str(out))
        except Exception as exc:  # noqa: BLE001
            store.set_task_status(self.conn, self.task_id, "failed", str(exc))
            store.add_log(self.conn, self.task_id, "error", "error", str(exc))
        finally:
            await session.close()
