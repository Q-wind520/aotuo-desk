import httpx


async def check_api(base_url: str, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    if not api_key:
        return {"ok": False, "error": "缺少 API Key"}
    base = (base_url or "").rstrip("/")
    if not base:
        return {"ok": False, "error": "缺少 API 地址"}
    headers = {"Authorization": f"Bearer {api_key}"}
    async with httpx.AsyncClient(transport=transport, timeout=20) as client:
        try:
            response = await client.get(f"{base}/models", headers=headers)
            if response.status_code == 200:
                return {"ok": True}
        except httpx.HTTPError:
            pass
        try:
            response = await client.post(
                f"{base}/chat/completions",
                headers=headers,
                json={
                    "model": "deepseek-flash",
                    "messages": [{"role": "user", "content": "ping"}],
                    "max_tokens": 1,
                },
            )
            if response.status_code == 200:
                return {"ok": True}
            return {"ok": False, "error": f"连接失败（HTTP {response.status_code}）"}
        except httpx.HTTPError as exc:
            return {"ok": False, "error": f"无法连接：{exc}"}
