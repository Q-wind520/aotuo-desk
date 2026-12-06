import json

JS_QUESTIONS = """
JSON.stringify([...document.querySelectorAll('[data-q]')].map((el) => ({
  external_id: el.getAttribute('data-q'),
  stem: el.querySelector('.stem').textContent,
  type: Number(el.getAttribute('data-type')),
  options: [...el.querySelectorAll('input[type=radio]')].map((i) => ({key: i.value, text: i.value})),
})))
"""


class FixtureAdapter:
    platform = "fixture"

    def __init__(self, url: str = "about:blank") -> None:
        self.url = url

    async def identify(self, driver) -> bool:
        return True

    async def enter(self, driver) -> None:
        await driver.navigate(self.url)

    async def questions(self, driver) -> list[dict]:
        raw = await driver.evaluate(JS_QUESTIONS)
        return json.loads(raw)

    async def _rect(self, driver, selector: str) -> dict:
        raw = await driver.evaluate(
            f"JSON.stringify(document.querySelector({json.dumps(selector)}).getBoundingClientRect())"
        )
        return json.loads(raw)

    async def answer(self, driver, ref: dict, values: list[str]) -> None:
        if ref.get("type") == 1:
            box = await self._rect(driver, f"input[value={json.dumps(values[0])}]")
            await driver.click(int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2))
        else:
            box = await self._rect(driver, f"[data-q={json.dumps(ref.get('external_id'))}] input[type=text]")
            await driver.click(int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2))
            await driver.type_text(values[0])

    async def verify(self, driver, ref: dict, values: list[str]) -> bool:
        raw = await driver.evaluate("document.querySelector('#status').textContent")
        return "saved" in str(raw) or "submitted" in str(raw)

    async def submit(self, driver) -> None:
        box = await self._rect(driver, "#submit")
        await driver.click(int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2))
