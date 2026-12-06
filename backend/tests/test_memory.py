from app.memory import fingerprint, decide


def test_fingerprint_ignores_whitespace_and_punctuation():
    assert fingerprint(" 内存空间是（）。 ") == fingerprint("内存空间是()")


def test_reuse_only_when_confident():
    assert decide({"answer_json": '["A"]', "times_correct": 3}, 0.9, 0.6) == "reuse"
    assert decide({"answer_json": '["A"]', "times_correct": 3}, 0.3, 0.6) == "verify"
    assert decide(None, 0.9, 0.6) == "solve"
