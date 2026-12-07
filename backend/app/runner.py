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
        "dryRun": False,
        "maxAgentSteps": int(saved.get("maxAgentSteps", 120)),
        "confidenceThreshold": float(saved.get("confidenceThreshold", 0.6)),
    }


def history_from_logs(logs: list[dict]) -> tuple[list[dict], bool]:
    """Rebuild the last agent actions from task logs for a resume."""
    history: list[dict] = []
    submitted = False
    for log in logs:
        step = str(log.get("step") or "")
        if not step.startswith("step "):
            continue
        try:
            number = int(step.split()[1])
        except (IndexError, ValueError):
            continue
        parts = str(log.get("detail") or "").split(" | ", 2)
        if len(parts) < 2:
            continue
        try:
            action = json.loads(parts[1])
        except json.JSONDecodeError:
            continue
        name = str(action.get("action") or "")
        if name == "submit":
            submitted = True
        history.append(
            {
                "step": number,
                "thought": parts[0],
                "action": name,
                "result": parts[2] if len(parts) > 2 else "",
            }
        )
    return history[-8:], submitted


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
            if status in {"cancelled", "failed"}:
                return False
            await asyncio.sleep(1)
        return False

    async def run(self) -> None:
        task = store.get_task(self.conn, self.task_id)
        if task is None:
            return
        logs = store.list_logs(self.conn, self.task_id, limit=200)
        resumed = any(str(log.get("step", "")).startswith("step ") for log in logs)
        history, initial_submitted = history_from_logs(logs)
        store.add_log(
            self.conn,
            self.task_id,
            "agent",
            "info",
            f"start_url: {self.start_url} | goal: {self.goal}",
        )
        saved = database.get_setting(self.conn, "app_settings", {}) or {}
        if saved.get("dryRun"):
            store.add_log(
                self.conn, self.task_id, "agent", "warning",
                "演练模式不适用于自由模式，已忽略",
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
                should_stop=lambda: self._status() in {"paused", "failed", "cancelled"},
                initial_history=history if resumed else None,
                initial_submitted=initial_submitted,
            )
            store.add_log(
                self.conn, self.task_id, "agent", "info", json.dumps(out, ensure_ascii=False)
            )
        except Exception as exc:  # noqa: BLE001 - one failed task must not kill the sidecar
            store.set_task_status(self.conn, self.task_id, "failed", str(exc))
            store.add_log(self.conn, self.task_id, "error", "error", str(exc))
        finally:
            await session.close()
