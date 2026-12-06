import httpx
from app.cdp import list_targets


def test_list_targets_filters_pages():
    def handler(request):
        return httpx.Response(200, json=[
            {"id": "1", "type": "page", "url": "https://a", "title": "A", "webSocketDebuggerUrl": "ws://x/1"},
            {"id": "2", "type": "service_worker", "url": "https://b", "title": "B", "webSocketDebuggerUrl": "ws://x/2"},
        ])

    transport = httpx.MockTransport(handler)
    targets = list_targets("http://test", transport=transport)
    assert [t["id"] for t in targets] == ["1"]
