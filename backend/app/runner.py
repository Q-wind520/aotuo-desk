import asyncio
import json

from . import db as database
from . import secrets, store
from .agent import run_agent
from .cdp import CdpSession
from .driver import CdpPageDriver

CONFIRM_TIMEOUT = 3600


def build_settings(conn, task: dict) -> dict:
    saved = dict(database.get_setting(conn, "app_settings", {}) or {})
    return {
        **saved,
        "apiKey": secrets.get_api_key() or saved.get("apiKey", ""),
        "submitMode": task.get("mode", "confirm"),
        "dryRun": bool(saved.get("dryRun", False)),
        "maxAgentSteps": int(saved.get("maxAgentSteps", 120)),
        "confidenceThreshold": float(saved.get("confidenceThreshold", 0.6)),
    }


class Runner:
    def __init__(
        self,
        conn,
        task_id: int,
        target_ws_url: str,
        start_url: str,
        goal: str,
    ) -> None:
        self.conn = conn
        self.task_id = task_id
        self.target_ws_url = target_ws_url
        self.start_url = start_url
        self.goal = goal

    def _status(self) -> str:
        task = store.get_task(self.conn, self.task_id)
        return (task or {}).get("status", "")

    async def _wait_for_confirm(self) -> bool:
        loop = asyncio.get_running_loop()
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
        resumed = any(
            str(log.get("step", "")).startswith("step ")
            for log in store.list_logs(self.conn, self.task_id)
        )
        store.add_log(
            self.conn,
            self.task_id,
            "agent",
            "info",
            f"start_url: {self.start_url} | goal: {self.goal}",
        )
        session = await CdpSession.connect(self.target_ws_url)
        driver = CdpPageDriver(session)
        try:
            if not resumed and self.start_url:
                await driver.navigate(self.start_url)
                for _ in range(50):
                    state = await driver.evaluate("document.readyState")
                    if state == "complete":
                        break
                    await asyncio.sleep(0.2)
            out = await run_agent(
                self.conn,
                self.task_id,
                driver,
                build_settings(self.conn, task),
                self.goal,
                on_submit=self._wait_for_confirm,
                should_stop=lambda: self._status() == "paused",
            )
            store.add_log(
                self.conn, self.task_id, "agent", "info", json.dumps(out, ensure_ascii=False)
            )
        except Exception as exc:  # noqa: BLE001 - one failed task must not kill the sidecar
            store.set_task_status(self.conn, self.task_id, "failed", str(exc))
            store.add_log(self.conn, self.task_id, "error", "error", str(exc))
        finally:
            await session.close()
