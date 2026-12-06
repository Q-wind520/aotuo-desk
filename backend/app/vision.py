import base64

import httpx

from .solver import SYSTEM_PROMPT, SolveError, parse_answer

SYSTEM_FONTS = (
    "system-ui", "-apple-system", "sans-serif", "serif", "monospace",
    "arial", "segoe ui", "microsoft yahei", "pingfang sc", "noto sans",
    "source han", "simsun", "simhei", "宋体", "微软雅黑",
)


class VisionError(Exception):
    pass


def looks_obfuscated(text: str) -> bool:
    for ch in text or "":
        code = ord(ch)
        if 0xE000 <= code <= 0xF8FF or 0xF0000 <= code <= 0xFFFFD:
            return True
    return False


async def page_uses_custom_font(driver, selector: str) -> bool:
    raw = await driver.evaluate(
        f"getComputedStyle(document.querySelector({selector!r})).fontFamily"
    )
    family = str(raw or "").lower()
    first = family.split(",")[0].strip().strip('"').strip("'")
    return bool(first) and first not in SYSTEM_FONTS


async def solve_vision(settings: dict, question: dict, image_png: bytes, transport=None) -> dict:
    data_uri = "data:image/png;base64," + base64.b64encode(image_png).decode()
    payload = {
        "model": settings.get("visionModel") or settings.get("model"),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"题目在图片里，请作答：{question.get('stem', '')}"},
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ],
            },
        ],
        "temperature": 0,
    }
    headers = {"Authorization": f"Bearer {settings.get('apiKey', '')}"}
    url = settings["baseUrl"].rstrip("/") + "/chat/completions"
    async with httpx.AsyncClient(transport=transport, timeout=90) as client:
        try:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001
            raise VisionError(str(exc)) from exc
    try:
        return parse_answer(content)
    except SolveError as exc:
        raise VisionError(str(exc)) from exc


async def read_stem(driver, selector: str, settings: dict) -> str:
    text = str(await driver.evaluate(f"(document.querySelector({selector!r}) || {{}}).innerText || ''") or "")
    if not looks_obfuscated(text) and not await page_uses_custom_font(driver, selector):
        return text
    try:
        png = await driver.screenshot()
        result = await solve_vision(settings, {"stem": text}, png)
    except VisionError:
        raise
    return result.get("rationale") or text
