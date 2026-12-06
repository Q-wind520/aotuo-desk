from app.deadline import parse_remaining, budget


def test_parse_remaining_formats():
    assert parse_remaining("01:02:03") == 3723
    assert parse_remaining("09小时50分钟23秒") == 9 * 3600 + 50 * 60 + 23
    assert parse_remaining("无") is None


def test_budget_reserves_submit_window():
    assert budget(1000)["must_submit"] is False
    assert budget(60)["must_submit"] is True
    assert budget(0)["expired"] is True
