import asyncio
import json

from ..deadline import parse_remaining

JS_QUESTION = """
(() => {
  const num = (document.querySelector('.question_type_left .number') || {}).textContent || '';
  const stem = ((document.querySelector('.stem') || {}).innerText || '').trim();
  const options = [...document.querySelectorAll('.ques_options input')].map((i) => ({
    key: i.value,
    text: ((i.closest('label') || {}).innerText || '').trim(),
  }));
  const type = /判断/.test(num) ? 3 : (/填空/.test(num) ? 4 : 1);
  return JSON.stringify({ type, stem, options });
})()
"""


class QinglineAdapter:
    platform = "qingline"
    url_patterns = ("app.qingline.net",)

    async def identify(self, driver) -> bool:
        return True

    async def enter(self, driver) -> None:
        return None

    async def _rect(self, driver, expression: str) -> dict | None:
        raw = await driver.evaluate(expression)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            return None

    async def _click(self, driver, expression: str) -> None:
        box = await self._rect(driver, expression)
        if box:
            await driver.click(int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2))

    async def _click_text(self, driver, selector: str, text: str) -> None:
        expr = f"""
        (() => {{
          const el = [...document.querySelectorAll({json.dumps(selector)})]
            .find((e) => e.innerText && e.innerText.includes({json.dumps(text)}));
          if (!el) return '';
          const r = el.getBoundingClientRect();
          return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
        }})()
        """
        await self._click(driver, expr)

    async def questions(self, driver) -> list[dict]:
        raw = await driver.evaluate("document.querySelectorAll('.ques_num_list li').length")
        try:
            count = int(raw)
        except (TypeError, ValueError):
            count = 0
        out = []
        for index in range(count):
            await self._click(
                driver,
                f"""
                (() => {{
                  const el = document.querySelectorAll('.ques_num_list li')[{index}];
                  if (!el) return '';
                  const r = el.getBoundingClientRect();
                  return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                }})()
                """,
            )
            await asyncio.sleep(0.4)
            info = await self._rect(driver, JS_QUESTION)
            if info:
                info["external_id"] = str(index + 1)
                out.append(info)
        return out

    async def _goto(self, driver, ref: dict) -> None:
        try:
            index = int(ref.get("external_id", "0")) - 1
        except (TypeError, ValueError):
            return
        await self._click(
            driver,
            f"""
            (() => {{
              const el = document.querySelectorAll('.ques_num_list li')[{index}];
              if (!el) return '';
              const r = el.getBoundingClientRect();
              return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
            }})()
            """,
        )
        await asyncio.sleep(0.4)

    async def answer(self, driver, ref: dict, values: list[str]) -> None:
        await self._goto(driver, ref)
        if ref.get("type") in (1, 3):
            await self._click(
                driver,
                f"""
                (() => {{
                  const el = [...document.querySelectorAll('.ques_options input')]
                    .find((i) => i.value === {json.dumps(values[0])});
                  if (!el) return '';
                  const r = el.getBoundingClientRect();
                  return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                }})()
                """,
            )
            return
        for index, value in enumerate(values):
            await self._click(
                driver,
                f"""
                (() => {{
                  const el = document.querySelectorAll('.blank-item-dynamic')[{index}];
                  if (!el) return '';
                  const r = el.getBoundingClientRect();
                  return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                }})()
                """,
            )
            await driver.type_text(value)

    async def verify(self, driver, ref: dict, values: list[str]) -> bool:
        await self._goto(driver, ref)
        raw = await driver.evaluate(
            """
            (() => {
              const inputs = [...document.querySelectorAll('.ques_options input')];
              const checked = inputs.filter((i) => i.checked).map((i) => i.value);
              const blanks = [...document.querySelectorAll('.blank-item-dynamic')].map((i) => i.value);
              return JSON.stringify({ checked, blanks });
            })()
            """
        )
        try:
            state = json.loads(raw or "{}")
        except json.JSONDecodeError:
            return False
        if ref.get("type") in (1, 3):
            return state.get("checked") == [values[0]]
        return state.get("blanks") == values

    async def submit(self, driver) -> None:
        await self._click_text(driver, "button", "我要交卷")
        await asyncio.sleep(0.5)
        await self._click_text(driver, ".ant-modal-wrap button", "确认")

    async def sync_card(self, driver, answered: list[str]) -> None:
        await driver.evaluate(
            """
            (() => {
              const vm = document.querySelector('.examing_container').__vue__;
              if (!vm) return false;
              const done = new Set(%s);
              vm.numberList.forEach((n, i) => { n.hasAnswer = done.has(String(i + 1)); });
              vm.getCompleteNum();
              return true;
            })()
            """ % json.dumps([str(v) for v in answered])
        )

    async def remaining_seconds(self, driver) -> int | None:
        text = await driver.evaluate(
            "((document.querySelector('.sheng_time') || {}).innerText || '')"
        )
        return parse_remaining(str(text))
