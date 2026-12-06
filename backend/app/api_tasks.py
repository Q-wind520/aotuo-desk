from fastapi import APIRouter, Body, HTTPException, Request

from . import store

router = APIRouter()


def _conn(request: Request):
    return request.app.state.db


@router.post("/accounts")
def create_account(request: Request, payload: dict = Body(...)) -> dict:
    account_id = store.create_account(_conn(request), payload["name"], payload["platform"])
    return {"id": account_id}


@router.get("/accounts")
def list_accounts(request: Request) -> list:
    return store.list_accounts(_conn(request))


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


@router.post("/tasks/{task_id}/pause")
def pause_task(request: Request, task_id: int) -> dict:
    return _status(request, task_id, "paused")


@router.post("/tasks/{task_id}/resume")
def resume_task(request: Request, task_id: int) -> dict:
    return _status(request, task_id, "queued")


@router.post("/tasks/{task_id}/confirm")
def confirm_task(request: Request, task_id: int) -> dict:
    return _status(request, task_id, "queued")


@router.get("/tasks/{task_id}/events")
def task_events(request: Request, task_id: int) -> list:
    return store.list_logs(_conn(request), task_id)
