import pytest
from app import db, store
from app.memory import fingerprint
from app.results import apply_correctness, read_result


class D:
    def __init__(self, text): self.text = text
    async def evaluate(self, expr): return self.text


@pytest.mark.asyncio
async def test_result_unavailable_does_not_raise():
    out = await read_result(D("--/100"), "yuketang")
    assert out["available"] is False


@pytest.mark.asyncio
async def test_result_parses_score():
    out = await read_result(D("83/100"), "qingline")
    assert out["score"] == 83.0


def test_apply_correctness_only_with_per_question(tmp_path):
    conn = db.connect(str(tmp_path / "a.db")); store.init_schema(conn)
    aid = store.create_account(conn, "A", "qingline")
    tid = store.create_task(conn, aid, "u", "auto", None)
    store.upsert_memory(conn, "qingline", fingerprint("1+1"), "1+1", '["A"]', None, aid)
    store.add_question(conn, tid, aid, "qingline", "q1", 1, "1+1", "[]", '["A"]', 0.9, "llm")

    apply_correctness(conn, tid, "qingline", [])
    mem = store.find_memory(conn, "qingline", fingerprint("1+1"), aid)
    assert mem["times_correct"] == 0

    apply_correctness(conn, tid, "qingline", [{"external_id": "q1", "correct": True}])
    mem = store.find_memory(conn, "qingline", fingerprint("1+1"), aid)
    assert mem["times_correct"] == 1
