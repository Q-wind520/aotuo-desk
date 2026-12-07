import asyncio

from fastapi import APIRouter, Body, HTTPException, Request

from . import db as database
from . import store
from .runner import Runner

router = APIRouter()


def _conn(request: Request):
    return request.app.state.db


@router.post("/accounts")
def create_account(request: Request, payload: dict = Body(...)) -> dict:
    settings = database.get_setting(_conn(request), "app_settings", {}) or {}
    platform = payload.get("platform", "")
    if not settings.get("supporter") and store.count_accounts(_conn(request), platform) >= 1:
        raise HTTPException(
            status_code=403,
            detail="免费版每个平台仅支持 1 个账号；在设置中打开「我已捐款」即可解锁多账号",
        )
    try:
        account_id = store.create_account(_conn(request), payload.get("name", ""), payload.get("platform", ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"id": account_id}


@router.get("/accounts")
def list_accounts(request: Request) -> list:
    return store.list_accounts(_conn(request))


@router.patch("/accounts/{account_id}")
def update_account(request: Request, account_id: str, payload: dict = Body(...)) -> dict:
    try:
        store.update_account(_conn(request), account_id, payload.get("name", ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


@router.delete("/accounts/{account_id}")
def delete_account(request: Request, account_id: str) -> dict:
    store.delete_account(_conn(request), account_id)
    return {"ok": True}


@router.post("/tasks")
def create_task(request: Request, payload: dict = Body(...)) -> dict:
    task_id = store.create_task(
        _conn(request), payload["account_id"], payload["url"], payload.get("mode", "confirm"), None
    )
    return {"id": task_id}


@router.get("/tasks")
def list_tasks(request: Request) -> list:
    return store.list_tasks(_conn(request))


def _status(request: Request, task_id: int, status: str) -> dict:
    task = store.get_task(_conn(request), task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    store.set_task_status(_conn(request), task_id, status)
    return {"ok": True, "status": status}


@router.post("/tasks/{task_id}/start")
async def start_task(request: Request, task_id: int, payload: dict = Body(...)) -> dict:
    task = store.get_task(_conn(request), task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    ws_url = payload.get("target_ws_url")
    if not ws_url:
        raise HTTPException(status_code=400, detail="target_ws_url required")
    start_url = payload.get("start_url") or task["url"]
    goal = payload.get("goal") or task["url"]
    runners = request.app.state.runners
    running = runners.get(task_id)
    if running is not None and not running.done():
        return {"ok": True, "running": True}
    runner = Runner(_conn(request), task_id, ws_url, start_url, goal)
    runners[task_id] = asyncio.create_task(runner.run())
    return {"ok": True, "running": True}


@router.post("/tasks/{task_id}/abort")
def abort_task(request: Request, task_id: int, payload: dict = Body(default={})) -> dict:
    task = store.get_task(_conn(request), task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    reason = payload.get("error") or "aborted"
    store.set_task_status(_conn(request), task_id, "failed", str(reason))
    store.add_log(_conn(request), task_id, "abort", "warning", str(reason))
    running = request.app.state.runners.get(task_id)
    if running is not None and not running.done():
        running.cancel()
    return {"ok": True}


@router.post("/tasks/{task_id}/pause")
def pause_task(request: Request, task_id: int) -> dict:
    return _status(request, task_id, "paused")


@router.post("/tasks/{task_id}/resume")
def resume_task(request: Request, task_id: int) -> dict:
    return _status(request, task_id, "queued")


@router.post("/tasks/{task_id}/confirm")
def confirm_task(request: Request, task_id: int) -> dict:
    return _status(request, task_id, "confirmed")


@router.post("/tasks/{task_id}/cancel")
def cancel_task(request: Request, task_id: int) -> dict:
    out = _status(request, task_id, "cancelled")
    store.add_log(_conn(request), task_id, "cancel", "info", "cancelled by user")
    return out


@router.get("/tasks/{task_id}/events")
def task_events(request: Request, task_id: int) -> list:
    return store.list_logs(_conn(request), task_id)
