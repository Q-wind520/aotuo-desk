import asyncio
import json

from ..deadline import parse_remaining

JS_QUESTIONS = """
JSON.stringify([...document.querySelectorAll('.exercise-item')].map((el, i) => {
  const vm = el.__vue__;
  const item = vm ? vm.item : {};
  return {
    external_id: String(item.problem_id || i + 1),
    stem: (item.Body || '').replace(/<[^>]+>/g, ''),
    type: item.ProblemType,
    options: (item.Options || []).map((o) => ({ key: o.key, text: o.value })),
  };
}))
"""


class YuketangAdapter:
    platform = "yuketang"
    url_patterns = ("changjiang.yuketang.cn", "changjiang-exam.yuketang.cn")

    async def identify(self, driver) -> bool:
        return True

    async def enter(self, driver) -> None:
        return None

    async def questions(self, driver) -> list[dict]:
        raw = await driver.evaluate(JS_QUESTIONS)
        try:
            return json.loads(raw or "[]")
        except json.JSONDecodeError:
            return []

    async def _rect(self, driver, expression: str) -> dict | None:
        raw = await driver.evaluate(expression)
        try:
            return json.loads(raw or "null")
        except json.JSONDecodeError:
            return None

    async def _click(self, driver, expression: str) -> None:
        box = await self._rect(driver, expression)
        if box:
            await driver.click(int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2))

    async def answer(self, driver, ref: dict, values: list[str]) -> None:
        ptype = ref.get("type")
        if ptype in (1, 6):
            await self._click(
                driver,
                f"""
                (() => {{
                  const el = [...document.querySelectorAll('.exercise-item input[type=radio]')]
                    .find((i) => i.value === {json.dumps(values[0])});
                  if (!el) return 'null';
                  const r = el.getBoundingClientRect();
                  return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                }})()
                """,
            )
            return
        if ptype == 2:
            await driver.evaluate(
                "[...document.querySelectorAll('.exercise-item input[type=checkbox]')].forEach((i) => { if (i.checked) i.click(); })"
            )
            await asyncio.sleep(0.3)
            for value in values:
                expr = f"""
                (() => {{
                  const el = [...document.querySelectorAll('.exercise-item input[type=checkbox]')]
                    .find((i) => i.value === {json.dumps(value)});
                  if (!el) return 'null';
                  el.click();
                  const r = el.getBoundingClientRect();
                  return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                }})()
                """
                box = await self._rect(driver, expr)
                await asyncio.sleep(0.35)
            return
        if ptype == 4:
            await driver.evaluate(
                f"""
                (() => {{
                  const vals = {json.dumps(values, ensure_ascii=False)};
                  const ins = [...document.querySelectorAll('.exercise-item input.blank-item-dynamic')];
                  ins.forEach((inp, i) => {{
                    if (i >= vals.length) return;
                    inp.focus();
                    inp.value = vals[i];
                    inp.dispatchEvent(new Event('input', {{bubbles:true}}));
                    inp.dispatchEvent(new Event('change', {{bubbles:true}}));
                  }});
                  if (ins.length) ins[Math.min(vals.length, ins.length) - 1].blur();
                  return 'ok';
                }})()
                """
            )
            return
        if ptype == 5:
            html = "".join(f"<p>{v}</p>" for v in values)
            await driver.evaluate(
                f"""
                (() => {{
                  const vm = document.querySelector('.exercise-item').__vue__;
                  if (!vm) return 'no-vm';
                  const fr = vm.$el.querySelector('iframe[src*="ueditor"]');
                  if (fr) {{
                    const uid = /uid=(\\d+)/.exec(fr.src)[1];
                    const ed = (window.UE.instants || {{}})['ueditorInstant' + uid];
                    if (ed) ed.setContent({json.dumps(html, ensure_ascii=False)});
                  }}
                  vm.item.result = {json.dumps(html, ensure_ascii=False)};
                  vm.editorBlur(vm.item, {json.dumps(html, ensure_ascii=False)});
                  return 'ok';
                }})()
                """
            )

    async def verify(self, driver, ref: dict, values: list[str]) -> bool:
        raw = await driver.evaluate(
            "JSON.stringify((document.querySelector('.exercise-item').__vue__ || {}).item?.result ?? null)"
        )
        try:
            result = json.loads(raw or "null")
        except json.JSONDecodeError:
            return False
        return bool(result)

    async def submit(self, driver) -> None:
        await self._click(
            driver,
            """
            (() => {
              const el = document.querySelector('button.tosubmit');
              if (!el) return 'null';
              const r = el.getBoundingClientRect();
              return JSON.stringify({x:r.x,y:r.y,width:r.width,height:r.height});
            })()
            """,
        )
        await asyncio.sleep(0.5)
        await self._click(
            driver,
            """
            (() => {
              const el = [...document.querySelectorAll('.el-message-box button')]
                .find((b) => b.innerText.trim() === '交卷');
              if (!el) return 'null';
              const r = el.getBoundingClientRect();
              return JSON.stringify({x:r.x,y:r.y,width:r.width,height:r.height});
            })()
            """,
        )

    async def remaining_seconds(self, driver) -> int | None:
        text = await driver.evaluate("((document.querySelector('.time') || {}).innerText || '')")
        return parse_remaining(str(text))
