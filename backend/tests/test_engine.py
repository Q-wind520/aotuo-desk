import pytest
from app import db, store
from app.engine import run_task


class FakeAdapter:
    platform = "fixture"

    def __init__(self, count: int = 1):
        self.writes = []
        self.submitted = False
        self.count = count

    async def identify(self, driver): return True
    async def enter(self, driver): pass
    async def questions(self, driver):
        return [
            {"external_id": f"q{i}", "stem": f"1+{i}", "type": 1, "options": [{"key": "A", "text": "2"}]}
            for i in range(1, self.count + 1)
        ]
    async def answer(self, driver, ref, values): self.writes.append(values)
    async def verify(self, driver, ref, values): return True
    async def submit(self, driver): self.submitted = True


@pytest.mark.asyncio
async def test_dry_run_never_writes(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)
    adapter = FakeAdapter()

    async def solve(q, s):
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "auto", "dryRun": True, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: True)
    assert adapter.writes == [] and adapter.submitted is False
    assert out["submitted"] is False


@pytest.mark.asyncio
async def test_confirm_mode_submits_only_after_confirmation(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "confirm", None)
    adapter = FakeAdapter()

    async def solve(q, s):
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "confirm", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: False)
    assert adapter.submitted is False and out["status"] == "awaiting_confirm"


@pytest.mark.asyncio
async def test_pause_stops_before_next_question(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)
    adapter = FakeAdapter(count=2)
    calls = {"n": 0}

    def stop():
        calls["n"] += 1
        return calls["n"] > 1

    async def solve(q, s):
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "auto", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=stop, confirm=lambda: True)
    assert out["status"] == "paused"
    assert adapter.submitted is False
