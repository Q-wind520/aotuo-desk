from urllib.parse import urlparse


def pick_adapter(url: str, adapters: list):
    host = urlparse(url).hostname or ""
    for adapter in adapters:
        if any(host == pattern or host.endswith("." + pattern) for pattern in adapter.url_patterns):
            return adapter
    return None


def load_adapters() -> list:
    from .qingline import QinglineAdapter
    from .yuketang import YuketangAdapter

    return [QinglineAdapter(), YuketangAdapter()]
