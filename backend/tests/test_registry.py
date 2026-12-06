from app.adapters.registry import pick_adapter


class A:
    url_patterns = ("app.qingline.net",)


class B:
    url_patterns = ("changjiang.yuketang.cn",)


def test_pick_by_host():
    got = pick_adapter("https://app.qingline.net/student/wait?exam_id=1", [A(), B()])
    assert isinstance(got, A)
    assert pick_adapter("https://example.com", [A(), B()]) is None
    assert pick_adapter("https://notapp.qingline.net/x", [A(), B()]) is None
