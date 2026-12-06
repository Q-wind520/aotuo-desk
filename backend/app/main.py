import argparse
import json
import secrets
import socket
import sys

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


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

    @app.get("/accounts")
    def accounts() -> list:
        return []

    return app


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="exam-console-sidecar")
    parser.add_argument("--db", default=None)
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
