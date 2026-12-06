from fastapi import FastAPI


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="exam-console-sidecar")

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    return app
