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


def _item(ref: dict) -> str:
    want = json.dumps(str(ref.get("external_id", "")))
    return f"""
    const item = [...document.querySelectorAll('.exercise-item')]
      .find((el) => String(((el.__vue__ || {{}}).item || {{}}).problem_id) === {want});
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
                  {_item(ref)}
                  if (!item) return 'null';
                  const el = [...item.querySelectorAll('input[type=radio]')]
                    .find((i) => i.value === {json.dumps(values[0])});
                  if (!el) return 'null';
                  const r = el.getBoundingClientRect();
                  return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                }})()
                """,
            )
            return
        if ptype == 2:
            checked = json.loads(
                await driver.evaluate(
                    f"""
                    (() => {{
                      {_item(ref)}
                      if (!item) return '[]';
                      return JSON.stringify([...item.querySelectorAll('input[type=checkbox]')]
                        .filter((i) => i.checked).map((i) => i.value));
                    }})()
                    """
                )
                or "[]"
            )
            for value in checked:
                await self._click(
                    driver,
                    f"""
                    (() => {{
                      {_item(ref)}
                      if (!item) return 'null';
                      const el = [...item.querySelectorAll('input[type=checkbox]')]
                        .find((i) => i.value === {json.dumps(value)});
                      if (!el) return 'null';
                      const r = el.getBoundingClientRect();
                      return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                    }})()
                    """,
                )
                await asyncio.sleep(0.3)
            for value in values:
                await self._click(
                    driver,
                    f"""
                    (() => {{
                      {_item(ref)}
                      if (!item) return 'null';
                      const el = [...item.querySelectorAll('input[type=checkbox]')]
                        .find((i) => i.value === {json.dumps(value)});
                      if (!el) return 'null';
                      const r = el.getBoundingClientRect();
                      return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                    }})()
                    """,
                )
                await asyncio.sleep(0.35)
            return
        if ptype == 4:
            for index, value in enumerate(values):
                await self._click(
                    driver,
                    f"""
                    (() => {{
                      {_item(ref)}
                      if (!item) return 'null';
                      const el = item.querySelectorAll('input.blank-item-dynamic')[{index}];
                      if (!el) return 'null';
                      const r = el.getBoundingClientRect();
                      return JSON.stringify({{x:r.x,y:r.y,width:r.width,height:r.height}});
                    }})()
                    """,
                )
                await driver.type_text(value)
                await asyncio.sleep(0.2)
            return
        if ptype == 5:
            html = "".join(f"<p>{v}</p>" for v in values)
            await driver.evaluate(
                f"""
                (() => {{
                  {_item(ref)}
                  if (!item) return 'no-item';
                  const vm = item.__vue__;
                  if (!vm) return 'no-vm';
                  const fr = item.querySelector('iframe[src*="ueditor"]');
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
        ptype = ref.get("type")
        raw = await driver.evaluate(
            f"""
            (() => {{
              {_item(ref)}
              if (!item) return 'null';
              const vm = item.__vue__;
              const inputs = [...item.querySelectorAll('input')];
              return JSON.stringify({{
                checked: inputs.filter((i) => i.checked).map((i) => i.value),
                blanks: [...item.querySelectorAll('input.blank-item-dynamic')].map((i) => i.value),
                result: vm ? vm.item.result ?? null : null,
              }});
            }})()
            """
        )
        try:
            state = json.loads(raw or "null")
        except json.JSONDecodeError:
            return False
        if not state:
            return False
        if ptype in (1, 2, 6):
            return sorted(state.get("checked") or []) == sorted(values)
        if ptype == 4:
            return (state.get("blanks") or []) == list(values)
        return bool(state.get("result"))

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
