import pytest
from app import db, store
from app.engine import run_task


class CountdownAdapter:
    platform = "fixture"

    def __init__(self): self.submitted = False

    async def identify(self, driver): return True
    async def enter(self, driver): return None
    async def questions(self, driver):
        return [{"external_id": "q1", "stem": "1+1", "type": 1, "options": []}]
    async def answer(self, driver, ref, values): return None
    async def verify(self, driver, ref, values): return True
    async def submit(self, driver): self.submitted = True
    async def remaining_seconds(self, driver): return 10


@pytest.mark.asyncio
async def test_adapter_countdown_forces_submit(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "confirm", None)
    adapter = CountdownAdapter()
    called = {"n": 0}

    async def solve(q, s):
        called["n"] += 1
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "confirm", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: False)
    assert out["submitted"] is True
    assert called["n"] == 0
