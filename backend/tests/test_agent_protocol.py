import pytest

from app.agent_protocol import ActionError, map_image_point, parse_action


def test_parse_js_action_with_code_fence():
    raw = '```json\n{"thought": "read", "action": "js", "code": "return document.title"}\n```'
    action = parse_action(raw)
    assert action["action"] == "js"
    assert action["code"] == "return document.title"


def test_parse_click_requires_coordinates():
    assert parse_action('{"action":"click","x":1,"y":2}')["x"] == 1
    with pytest.raises(ActionError):
        parse_action('{"action":"click","x":1}')


def test_parse_rejects_unknown_action_and_bad_json():
    with pytest.raises(ActionError):
        parse_action('{"action":"explode"}')
    with pytest.raises(ActionError):
        parse_action("not json")


def test_submit_next_must_be_executable_action():
    ok = parse_action('{"action":"submit","next":{"action":"js","code":"return 1"}}')
    assert ok["next"]["action"] == "js"
    with pytest.raises(ActionError):
        parse_action('{"action":"submit"}')


def test_map_image_point_scales_to_layout_viewport():
    assert map_image_point(640, 360, (1280, 720), (656, 369)) == (328, 184)
    assert map_image_point(10, 20, (100, 100), (200, 200)) == (20, 40)


def test_submit_next_rejects_done():
    with pytest.raises(ActionError):
        parse_action('{"action":"submit","next":{"action":"done","submitted":true,"summary":"x"}}')
