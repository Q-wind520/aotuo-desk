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


class CountingAdapter(FakeAdapter):
    def __init__(self, count=1, verify_ok=True):
        super().__init__(count)
        self.verify_ok = verify_ok

    async def verify(self, driver, ref, values):
        return self.verify_ok


@pytest.mark.asyncio
async def test_solver_error_degrades_question_and_continues(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)
    adapter = CountingAdapter(count=2)
    calls = {"n": 0}

    async def solve(q, s):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("bad json")
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "auto", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: True)
    assert out["answered"] == 1
    assert store.get_task(conn, tid)["status"] != "running"


@pytest.mark.asyncio
async def test_low_confidence_memory_triggers_model(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)
    adapter = FakeAdapter()
    store.upsert_memory(conn, "fixture", __import__("app.memory", fromlist=["fingerprint"]).fingerprint("1+1"),
                        "1+1", '["B"]', False, aid)
    called = {"n": 0}

    async def solve(q, s):
        called["n"] += 1
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                   settings={"submitMode": "auto", "dryRun": False, "confidenceThreshold": 0.6},
                   should_stop=lambda: False, confirm=lambda: True)
    assert called["n"] == 1


@pytest.mark.asyncio
async def test_expired_deadline_forces_submit(tmp_path):
    from datetime import datetime, timedelta, timezone

    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "confirm", None)
    adapter = FakeAdapter()
    called = {"n": 0}

    async def solve(q, s):
        called["n"] += 1
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "confirm", "dryRun": False, "confidenceThreshold": 0.6,
                                   "deadlineAt": past},
                         should_stop=lambda: False, confirm=lambda: False)
    assert out["submitted"] is True
    assert called["n"] == 0


@pytest.mark.asyncio
async def test_verify_failure_marks_question_failed(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)
    adapter = CountingAdapter(count=1, verify_ok=False)

    async def solve(q, s):
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "auto", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: True)
    rows = conn.execute("SELECT source FROM questions WHERE task_id = ?", (tid,)).fetchall()
    assert out["answered"] == 0
    assert [r[0] for r in rows] == ["failed"]


@pytest.mark.asyncio
async def test_dry_run_writes_no_questions(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)
    adapter = FakeAdapter()

    async def solve(q, s):
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                   settings={"submitMode": "auto", "dryRun": True, "confidenceThreshold": 0.6},
                   should_stop=lambda: False, confirm=lambda: True)
    assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0


@pytest.mark.asyncio
async def test_sync_card_gets_only_answered_ids(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "fixture")
    tid = store.create_task(conn, aid, "u", "auto", None)

    class Adapter(FakeAdapter):
        def __init__(self):
            super().__init__(count=2)
            self.sync = None

        async def verify(self, driver, ref, values):
            return ref["external_id"] != "q1"

        async def sync_card(self, driver, answered):
            self.sync = answered

    adapter = Adapter()

    async def solve(q, s):
        return {"answer": ["A"], "confidence": 0.9, "rationale": ""}

    out = await run_task(conn, tid, adapter=adapter, driver=None, solve_fn=solve,
                         settings={"submitMode": "auto", "dryRun": False, "confidenceThreshold": 0.6},
                         should_stop=lambda: False, confirm=lambda: True)
    assert out["submitted"] is True
    assert adapter.sync == ["q2"]
