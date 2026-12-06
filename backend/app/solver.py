import json

import httpx


class SolveError(Exception):
    pass


SYSTEM_PROMPT = (
    "你是作业求解器。只输出一个 JSON 对象："
    '{"answer": ["选项或答案"], "confidence": 0 到 1 的小数, "rationale": "简短依据"}。'
    "不要输出解释性文字或代码块。"
)


def build_messages(question: dict) -> list[dict]:
    options = question.get("options") or []
    lines = [f"题目：{question.get('stem', '')}"]
    if options:
        lines.append("选项：" + "；".join(f"{o.get('key')}. {o.get('text')}" for o in options))
    lines.append(f"题型：{question.get('type')}")
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]


def parse_answer(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SolveError(f"invalid json: {text[:80]}") from exc
    answer = data.get("answer")
    confidence = data.get("confidence")
    if not isinstance(answer, list) or not all(isinstance(v, str) for v in answer):
        raise SolveError("answer must be a list of strings")
    if not isinstance(confidence, (int, float)) or not 0 <= float(confidence) <= 1:
        raise SolveError("confidence must be 0..1")
    return {
        "answer": answer,
        "confidence": float(confidence),
        "rationale": str(data.get("rationale", "")),
    }


async def solve(settings: dict, question: dict, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    url = settings["baseUrl"].rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.get("model", "deepseek-flash"),
        "messages": build_messages(question),
        "temperature": 0,
    }
    headers = {"Authorization": f"Bearer {settings.get('apiKey', '')}"}
    async with httpx.AsyncClient(transport=transport, timeout=60) as client:
        try:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SolveError(f"request failed: {exc}") from exc
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise SolveError("unexpected response shape") from exc
    return parse_answer(content)
