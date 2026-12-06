import argparse
import json
import os
import secrets
import socket
import sys

import uvicorn
from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse

from . import db as database


def handshake_line(port: int, token: str) -> str:
    return json.dumps({"port": port, "token": token})


def create_app(db_path: str | None = None, token: str | None = None) -> FastAPI:
    app = FastAPI(title="exam-console-sidecar")

    @app.middleware("http")
    async def require_token(request: Request, call_next):
        if token and request.url.path != "/health":
            if request.headers.get("X-Sidecar-Token") != token:
                return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    conn = database.connect(db_path or ":memory:")
    database.init_schema(conn)
    app.state.db = conn

    @app.get("/accounts")
    def accounts() -> list:
        return []

    @app.get("/settings")
    def get_settings() -> dict:
        return database.get_setting(conn, "app_settings", {})

    @app.put("/settings")
    def put_settings(payload: dict = Body(...)) -> dict:
        database.set_setting(conn, "app_settings", payload)
        return {"ok": True}

    return app


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="exam-console-sidecar")
    parser.add_argument(
        "--db",
        default=os.path.expanduser("~/.local/share/exam-console/exam.db"),
    )
    args = parser.parse_args(argv)

    token = secrets.token_urlsafe(32)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    print(handshake_line(port, token), flush=True)
    uvicorn.run(create_app(db_path=args.db, token=token), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main(sys.argv[1:])
